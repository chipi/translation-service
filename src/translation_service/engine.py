"""The engine behind the gateway's `translate` alias: one chat request per unit, TranslateGemma's own instruction as
the message (the DGX serves it through a plain-chat template; the cloud fallback reads it as an instruction)."""

import re
from dataclasses import dataclass

import httpx

from .languages import name

PROMPT = (
    "You are a professional {sn} ({sc}) to {tn} ({tc}) translator. Your goal is to accurately convey the meaning and "
    "nuances of the original {sn} text while adhering to {tn} grammar, vocabulary, and cultural sensitivities.\n"
    "Produce only the {tn} translation, without any additional explanations or commentary. Please translate the "
    "following {sn} text into {tn}:\n\n\n{text}"
)
_NUMBERED = re.compile(r"^\s*(\d+)[.)]\s*(.*)$")


def numbered(lines: list[str]) -> str:
    return "\n".join(f"{i}. {t}" for i, t in enumerate(lines, 1))


def parse_numbered(text: str) -> list[str]:
    """Numbered lines back to a list; a continuation line joins the item above it."""
    items: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _NUMBERED.match(line)
        if m:
            items.append(m.group(2).strip())
        elif items:
            items[-1] = (items[-1] + " " + line).strip()
    return items


@dataclass
class Answer:
    text: str
    api_base: str
    fallbacks: int


class Engine:
    def __init__(self, base: str, key: str, model: str = "translate", timeout: float = 300):
        self.model = model
        self.client = httpx.AsyncClient(
            base_url=base.rstrip("/"), timeout=timeout, headers={"Authorization": f"Bearer {key}"}
        )

    async def aclose(self) -> None:
        await self.client.aclose()

    async def translate(
        self, text: str, source: str, target: str, terms: list[tuple[str, str]] | None = None
    ) -> Answer:
        prompt = PROMPT.format(sn=name(source), sc=source, tn=name(target), tc=target, text=text)
        if terms:
            # TranslateGemma follows a terminology line placed before its request (7 of 8 terms in a 2026-12-11 test,
            # against 3 of 8 without it and 5 of 8 with the target term written into the source).
            lines = "\n".join(f'Terminology: translate "{t}" as "{r}".' for t, r in terms)
            prompt = prompt.replace("Please translate the following", lines + "\nPlease translate the following", 1)
        resp = await self.client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "temperature": 0,
                "max_tokens": min(4096, 256 + 2 * len(text)),
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"].get("content") or ""
        return Answer(
            content.strip(),
            resp.headers.get("x-litellm-model-api-base", ""),
            int(resp.headers.get("x-litellm-attempted-fallbacks", "0") or 0),
        )
