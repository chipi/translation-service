"""The pipeline's own unit format and output guards, copied so every arm is held to what production holds
TranslateGemma to (RFC-0016 §3, the hard rules).

Source: chipi/podcast_scraper 66fab515 (2026-11-21), src/podcast_scraper/providers/vllm/translate_provider.py
(_NUMBERED, _parse_numbered, reject_translation_output and its marker tables, lines 713-850) and
src/podcast_scraper/translation/units.py (TranslationUnit.numbered_source, lines 125-132). Copied, not imported: the
provider module needs the whole podcast_scraper package and its config.
"""

from __future__ import annotations

import re

_NUMBERED = re.compile(r"^\s*(\d+)[.)]\s*(.*)$")

_COMMENTARY_MARKERS = (
    "here are a few options",
    "here are several options",
    "here's a translation",
    "here is a translation",
    "here's the translation",
    "i'm ready to translate",
    "i am ready to translate",
    "please provide the text",
    "please provide the spanish",
    "i cannot translate",
    "note that this translation",
    "translation note",
)
_TRANSLATOR_NARRATION = re.compile(r"\btranslat|\boptions?\b", re.IGNORECASE)
_SPEECH_LIKE_MARKERS = (
    "depending on the specific context",
    "depending on the context",
    "okay, i understand",
    "as an ai",
)
_OPTION_LIST = re.compile(r"^\s*option\s*\d+\s*[:.\)]", re.IGNORECASE | re.MULTILINE)
_MIN_OUTPUT_RATIO = 0.25


def numbered_source(sentences: list[str], context: list[str] | None = None) -> str:
    """The unit as the pipeline sends it: context lines then sentences, numbered "N. text" from 1."""
    lines = [*(context or []), *sentences]
    return "\n".join(f"{i}. {t}" for i, t in enumerate(lines, 1))


def is_plain(sentences: list[str], context: list[str] | None = None) -> bool:
    """A single sentence with no context goes unnumbered, as the pipeline sends it."""
    return len(sentences) == 1 and not context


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
    return [i for i in items if i]


def reject_translation_output(source: str, translated: str | None) -> str | None:
    """Why this output must not be accepted as speech, or None to accept it."""
    if translated is None:
        return None
    body = translated.strip()
    if not body:
        return "empty output"
    low = body.lower()
    for marker in _COMMENTARY_MARKERS:
        if marker in low:
            return f"commentary ({marker!r})"
    if _TRANSLATOR_NARRATION.search(body):
        for marker in _SPEECH_LIKE_MARKERS:
            if marker in low:
                return f"commentary ({marker!r})"
    if _OPTION_LIST.search(body):
        return "numbered options instead of a translation"
    src = (source or "").strip()
    if src and len(body) < len(src) * _MIN_OUTPUT_RATIO:
        return f"truncated ({len(body)} chars for {len(src)}, below {_MIN_OUTPUT_RATIO:.0%})"
    return None


def check_unit(sentences: list[str], context: list[str] | None, output: str) -> dict:
    """The hard rules over one unit's output: aligned lines (numbered units), and the pipeline's rejection per line
    or for the whole plain output. Returns the English sentences (context lines dropped) and the failure, if any."""
    context = context or []
    if is_plain(sentences, context):
        reason = reject_translation_output(sentences[0], output)
        return {"english": [output.strip()], "failure": reason, "aligned": True}
    parsed = parse_numbered(output)
    want = len(context) + len(sentences)
    if len(parsed) != want:
        return {"english": parsed[len(context):], "failure": f"line count {len(parsed)}, expected {want}",
                "aligned": False}
    for src, out in zip([*context, *sentences], parsed):
        reason = reject_translation_output(src, out)
        if reason:
            return {"english": parsed[len(context):], "failure": reason, "aligned": True}
    return {"english": parsed[len(context):], "failure": None, "aligned": True}
