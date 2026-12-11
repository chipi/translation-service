"""The source language when the caller does not name it: lingua over the document's prose (code, URLs and markup
left out), limited to the languages the service translates. Low-accuracy mode: a document is long enough for it, and
it keeps memory small."""

import re
from functools import cache

from lingua import IsoCode639_1, LanguageDetectorBuilder

from .languages import LANGUAGES
from .segment import parse

_ALIASES = {"nb": "no", "nn": "no"}
_URL = re.compile(r"\]\([^)]*\)|https?://\S+|`[^`]*`")
SAMPLE_CHARS = 4000
MIN_CONFIDENCE = 0.5


@cache
def _detector():
    codes = [getattr(IsoCode639_1, c.upper()) for c in LANGUAGES if hasattr(IsoCode639_1, c.upper())]
    codes += [IsoCode639_1.NB, IsoCode639_1.NN]
    return LanguageDetectorBuilder.from_iso_codes_639_1(*codes).with_low_accuracy_mode().build()


def detect(text: str, fmt: str = "markdown") -> tuple[str | None, float]:
    """The ISO 639-1 code of the document's language and lingua's confidence, or (None, 0.0) if unsure."""
    prose = " ".join(p.text for p in parse(text, fmt).blocks())
    prose = _URL.sub(" ", prose)[:SAMPLE_CHARS]
    if not prose.strip():
        return None, 0.0
    ranked = _detector().compute_language_confidence_values(prose)
    if not ranked or ranked[0].value < MIN_CONFIDENCE:
        return None, ranked[0].value if ranked else 0.0
    code = ranked[0].language.iso_code_639_1.name.lower()
    return _ALIASES.get(code, code), ranked[0].value
