"""translate(): segment, translate the units in parallel, check, retry, assemble, report (RFC-0018 §2).

A unit goes with its context first. When its lines do not come back aligned, or a sentence fails a check, it is
re-sent without context, then sentence by sentence. A sentence that still fails keeps its last non-empty output (or
its source) and is listed in the report: never dropped.

Terms with one fixed translation (the caller's glossary, and for a longer document the names and recurring terms the
editor fixes) go to the engine as terminology lines in the units that use them. A sentence that misses one, or still
fails a check after the retries, goes to the editor with the findings; its repair is kept when it passes.
"""

import asyncio
import time
from collections import Counter
from dataclasses import dataclass, field

import httpx

from . import checks
from . import glossary as gl
from .detect import detect
from .editor import Editor
from .engine import Engine, numbered, parse_numbered
from .languages import DENSE, name
from .segment import parse
from .units import Unit, make_units


@dataclass
class Report:
    units: int = 0
    sentences: int = 0
    calls: int = 0
    retries: int = 0
    units_done: int = 0
    failed: list[dict] = field(default_factory=list)
    engines: Counter = field(default_factory=Counter)
    fallbacks: int = 0
    seconds: float = 0.0
    source: str = ""
    source_detected: bool = False
    source_confidence: float = 1.0
    glossary: list[gl.Entry] = field(default_factory=list)
    term_uses: int = 0
    term_misses: int = 0
    repairs: int = 0
    repaired: int = 0

    def as_dict(self) -> dict:
        return {
            "glossary": [e.as_dict() for e in self.glossary],
            "term_uses": self.term_uses,
            "term_misses": self.term_misses,
            "repairs": self.repairs,
            "repaired": self.repaired,
            "source": self.source,
            "source_detected": self.source_detected,
            "source_confidence": round(self.source_confidence, 2),
            "units": self.units,
            "sentences": self.sentences,
            "calls": self.calls,
            "retries": self.retries,
            "units_done": self.units_done,
            "failed": self.failed,
            "engines": dict(self.engines),
            "fallbacks": self.fallbacks,
            "seconds": round(self.seconds, 2),
        }


# A document with fewer sentences than this is translated without asking the editor for its names and terms: a
# short ad-hoc text rarely repeats one, and the editor's call would cost more than it saves.
CONSISTENCY_MIN_SENTENCES = 8


class Translator:
    def __init__(self, engine: Engine, concurrency: int = 4, editor: Editor | None = None):
        self.engine = engine
        self.concurrency = concurrency
        self.editor = editor

    async def _call(
        self, text: str, source: str, target: str, report: Report, terms: list[gl.Entry] | None = None
    ) -> str | None:
        report.calls += 1
        pairs = [(e.term, e.translation) for e in terms or []]
        try:
            answer = (
                await self.engine.translate(text, source, target, pairs)
                if pairs
                else await self.engine.translate(text, source, target)
            )
        except httpx.HTTPError:
            return None
        report.engines[answer.api_base or "unknown"] += 1
        report.fallbacks += answer.fallbacks
        return answer.text

    async def _attempt(
        self,
        unit: Unit,
        context: list[str],
        source: str,
        target: str,
        report: Report,
        terms: list[gl.Entry] | None = None,
    ) -> list[str] | None:
        lines = [*context, *unit.sentences]
        if len(lines) == 1:
            out = await self._call(lines[0], source, target, report, terms)
            return None if out is None else [out]
        out = await self._call(numbered(lines), source, target, report, terms)
        if out is None:
            return None
        items = parse_numbered(out)
        return items[len(context) :] if len(items) == len(lines) else None

    async def _unit(
        self, unit: Unit, source: str, target: str, report: Report, entries: list[gl.Entry] | None = None
    ) -> list[str]:
        terms = gl.in_unit(entries or [], unit.sentences)
        result: list[str | None] = [None] * len(unit.sentences)
        best: list[str | None] = [None] * len(unit.sentences)
        reasons: list[str] = ["no answer"] * len(unit.sentences)

        def take(outputs: list[str] | None, idx: list[int]) -> None:
            if outputs is None:
                return
            for i, raw in zip(idx, outputs, strict=True):
                if result[i] is not None:
                    continue
                out = checks.tidy(unit.sentences[i], raw)
                if out:
                    best[i] = out
                why = checks.problem(unit.sentences[i], out, target)
                if why is None:
                    result[i] = out
                else:
                    reasons[i] = why

        all_idx = list(range(len(unit.sentences)))
        take(await self._attempt(unit, unit.context, source, target, report, terms), all_idx)
        if unit.context and any(r is None for r in result):
            report.retries += 1
            take(await self._attempt(unit, [], source, target, report, terms), all_idx)
        for i in [i for i, r in enumerate(result) if r is None]:
            report.retries += 1
            single = Unit([unit.blocks[i]], [unit.sentences[i]], [])
            take(await self._attempt(single, [], source, target, report, gl.in_unit(terms, single.sentences)), [i])
        for i, sentence in enumerate(unit.sentences):
            out = result[i] if result[i] is not None else (best[i] or "")
            uses = [e for e in terms if gl.mentions(e, sentence)]
            report.term_uses += len(uses)
            misses = gl.missing(uses, sentence, out)
            problems = ([reasons[i]] if result[i] is None else []) + [
                f'the term "{e.term}" must be translated as "{e.translation}"' for e in misses
            ]
            if problems and self.editor and out:
                report.repairs += 1
                try:
                    fixed = checks.tidy(sentence, await self.editor.repair(sentence, out, problems, source, target))
                except httpx.HTTPError:
                    fixed = ""
                if fixed and checks.problem(sentence, fixed, target) is None and not gl.missing(uses, sentence, fixed):
                    report.repaired += 1
                    result[i], misses = fixed, []
            if result[i] is None:
                report.failed.append({"block": unit.blocks[i], "sentence": sentence[:200], "reason": reasons[i]})
                result[i] = best[i] or sentence
            elif misses:
                report.term_misses += len(misses)
                report.failed.append(
                    {
                        "block": unit.blocks[i],
                        "sentence": sentence[:200],
                        "reason": "term missing: " + ", ".join(f"{e.term} -> {e.translation}" for e in misses),
                    }
                )
        return [r for r in result if r is not None]

    async def translate(
        self,
        document: str,
        target: str,
        source: str | None = None,
        fmt: str = "markdown",
        report: "Report | None" = None,
        glossary: list[gl.Entry] | None = None,
        consistency: bool = False,
    ) -> tuple[str, Report]:
        name(target)
        started = time.monotonic()
        report = report or Report()
        if not source:
            source, report.source_confidence = await asyncio.to_thread(detect, document, fmt)
            if source is None:
                raise ValueError("could not tell the source language; pass source")
            report.source_detected = True
        name(source)
        report.source = source
        doc = parse(document, fmt)
        blocks = doc.blocks()
        units = make_units(blocks)
        report.units, report.sentences = len(units), sum(len(u.sentences) for u in units)
        entries = list(glossary or [])
        if consistency and self.editor and source != target and report.sentences >= CONSISTENCY_MIN_SENTENCES:
            prose = "\n".join(b.text for b in blocks)
            try:
                entries = gl.merge(entries, await self.editor.find_terms(prose, source, target))
            except httpx.HTTPError:
                pass
        report.glossary = entries
        if source != target and units:
            gate = asyncio.Semaphore(self.concurrency)

            async def run(unit: Unit) -> list[str]:
                async with gate:
                    out = await self._unit(unit, source, target, report, entries)
                report.units_done += 1
                return out

            outputs = await asyncio.gather(*(run(u) for u in units))
            joiner = "" if target in DENSE else " "
            per_block: dict[int, list[str]] = {}
            for unit, out in zip(units, outputs, strict=True):
                for b, sentence in zip(unit.blocks, out, strict=True):
                    per_block.setdefault(b, []).append(sentence)
            for b, piece in enumerate(blocks):
                piece.text = joiner.join(per_block.get(b, [piece.text]))
        report.seconds = time.monotonic() - started
        return doc.assemble(), report
