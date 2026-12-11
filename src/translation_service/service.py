"""translate(): segment, translate the units in parallel, check, retry, assemble, report (RFC-0018 §2).

A unit goes with its context first. When its lines do not come back aligned, or a sentence fails a check, it is
re-sent without context, then sentence by sentence. A sentence that still fails keeps its last non-empty output (or
its source) and is listed in the report: never dropped.
"""

import asyncio
import time
from collections import Counter
from dataclasses import dataclass, field

import httpx

from . import checks
from .detect import detect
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

    def as_dict(self) -> dict:
        return {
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


class Translator:
    def __init__(self, engine: Engine, concurrency: int = 4):
        self.engine = engine
        self.concurrency = concurrency

    async def _call(self, text: str, source: str, target: str, report: Report) -> str | None:
        report.calls += 1
        try:
            answer = await self.engine.translate(text, source, target)
        except httpx.HTTPError:
            return None
        report.engines[answer.api_base or "unknown"] += 1
        report.fallbacks += answer.fallbacks
        return answer.text

    async def _attempt(
        self, unit: Unit, context: list[str], source: str, target: str, report: Report
    ) -> list[str] | None:
        lines = [*context, *unit.sentences]
        if len(lines) == 1:
            out = await self._call(lines[0], source, target, report)
            return None if out is None else [out]
        out = await self._call(numbered(lines), source, target, report)
        if out is None:
            return None
        items = parse_numbered(out)
        return items[len(context) :] if len(items) == len(lines) else None

    async def _unit(self, unit: Unit, source: str, target: str, report: Report) -> list[str]:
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
        take(await self._attempt(unit, unit.context, source, target, report), all_idx)
        if unit.context and any(r is None for r in result):
            report.retries += 1
            take(await self._attempt(unit, [], source, target, report), all_idx)
        for i in [i for i, r in enumerate(result) if r is None]:
            report.retries += 1
            single = Unit([unit.blocks[i]], [unit.sentences[i]], [])
            take(await self._attempt(single, [], source, target, report), [i])
        for i, r in enumerate(result):
            if r is None:
                report.failed.append(
                    {"block": unit.blocks[i], "sentence": unit.sentences[i][:200], "reason": reasons[i]}
                )
                result[i] = best[i] or unit.sentences[i]
        return [r for r in result if r is not None]

    async def translate(
        self,
        document: str,
        target: str,
        source: str | None = None,
        fmt: str = "markdown",
        report: "Report | None" = None,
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
        if source != target and units:
            gate = asyncio.Semaphore(self.concurrency)

            async def run(unit: Unit) -> list[str]:
                async with gate:
                    out = await self._unit(unit, source, target, report)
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
