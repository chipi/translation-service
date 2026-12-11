"""The editor: an instruction-following model behind the gateway's `translate-editor` alias (RFC-0018 §2). MT engines
such as TranslateGemma translate well but do not take instructions, so the editor does the two jobs that need them:
fixing a document's names and recurring terms once, and repairing a sentence that misses one or fails a check."""

import json
import re

import httpx

from .glossary import Entry
from .languages import name

FIND = """Below is a {sn} document that will be translated into {tn}, piece by piece.
List the proper names and recurring technical terms in it that must be translated the same way every time: people,
places, organisations, products, titles, and domain terms used more than once. For each, give its {tn} form:
a person's name usually stays as it is; use the established {tn} form of places, institutions and terms.
Leave out ordinary words, and anything that appears only once and is not a name.
Answer with JSON only: {{"terms": [{{"term": "<as written in the document>", "translation": "<{tn} form>"}}]}}
At most {limit} entries.

Document:
{text}"""

REPAIR = """A sentence was machine-translated from {sn} into {tn}, and a check found problems with the translation.
Fix only those problems, changing as little as possible; keep everything else, including Markdown, links and code.

{sn} source:
{source}

{tn} translation:
{output}

Problems:
{problems}

Answer with the corrected {tn} sentence only."""

MAX_DOC_CHARS = 12000
MAX_TERMS = 40


class Editor:
    def __init__(self, base: str, key: str, model: str = "translate-editor", timeout: float = 120):
        self.model = model
        self.client = httpx.AsyncClient(
            base_url=base.rstrip("/"), timeout=timeout, headers={"Authorization": f"Bearer {key}"}
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def _ask(self, prompt: str, max_tokens: int) -> str:
        resp = await self.client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "temperature": 0,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        return (resp.json()["choices"][0]["message"].get("content") or "").strip()

    async def find_terms(self, prose: str, source: str, target: str) -> list[Entry]:
        prompt = FIND.format(sn=name(source), tn=name(target), text=prose[:MAX_DOC_CHARS], limit=MAX_TERMS)
        raw = await self._ask(prompt, 2048)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return []
        try:
            items = json.loads(m.group(0)).get("terms") or []
        except json.JSONDecodeError:
            return []
        out, seen = [], set()
        for item in items[:MAX_TERMS]:
            term = str(item.get("term", "")).strip()
            translation = str(item.get("translation", "")).strip()
            if term and translation and term.casefold() not in seen and term in prose:
                seen.add(term.casefold())
                out.append(Entry(term, translation, origin="editor"))
        return out

    async def repair(self, source_sentence: str, output: str, problems: list[str], src: str, tgt: str) -> str:
        prompt = REPAIR.format(
            sn=name(src),
            tn=name(tgt),
            source=source_sentence,
            output=output,
            problems="\n".join(f"- {p}" for p in problems),
        )
        return await self._ask(prompt, min(2048, 256 + 3 * len(source_sentence)))
