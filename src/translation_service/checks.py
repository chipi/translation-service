"""What a translated sentence must keep: not empty, not cut short, every link target and inline code span unchanged
(Markdown is sent as it is: TranslateGemma kept them in 17 of 18 test sentences; placeholders fared worse)."""

import re

from .languages import DENSE

_LINK = re.compile(r"\]\(([^)\s]+)[^)]*\)")
_CODE = re.compile(r"`([^`]+)`")
_URL = re.compile(r"https?://[^\s)>\]]+")


_STOP = ".!?…。！？:;"


def tidy(source: str, output: str) -> str:
    """A heading or table cell without a full stop comes back with one (the engine ends sentences): drop it."""
    out = output.strip()
    if out and source.rstrip()[-1:] not in _STOP and out[-1] in ".。":
        return out[:-1].rstrip()
    return out


def problem(source: str, output: str, target: str) -> str | None:
    """Why this output is not acceptable for this source sentence, or None."""
    out = output.strip()
    if not out:
        return "empty output"
    ratio = 0.1 if target in DENSE else 0.25
    if len(out) < len(source) * ratio:
        return "truncated"
    if sorted(_LINK.findall(source)) != sorted(_LINK.findall(out)):
        return "link changed"
    if any(c not in _CODE.findall(out) for c in _CODE.findall(source)):
        return "inline code changed"
    if any(u not in out for u in _URL.findall(source)):
        return "URL changed"
    return None
