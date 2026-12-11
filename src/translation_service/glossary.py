"""Terms with one fixed translation: the caller's glossary, and the names and terms the editor fixes for a document.

Matching is Unicode-aware and tolerant of inflection, because the target form often carries a case ending or a
plural the glossary does not list (the lesson of Orrery's term pilot: too-strict matching makes correct Serbian
and Dutch look wrong). A word of five or more letters matches by its stem (the word less its last two letters) plus
up to four letters; `variants` lists other accepted forms.
"""

import re
from dataclasses import dataclass, field


@dataclass
class Entry:
    term: str
    translation: str
    variants: list[str] = field(default_factory=list)
    origin: str = "caller"

    def as_dict(self) -> dict:
        return {"term": self.term, "translation": self.translation, "variants": self.variants, "origin": self.origin}


def _bounded(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<![\w]){pattern}(?![\w])", re.IGNORECASE)


def _form(text: str) -> str:
    words = text.split()
    parts = [re.escape(w[:-2]) + r"\w{0,4}" if len(w) >= 5 and w[-1].isalpha() else re.escape(w) for w in words]
    return r"\s+".join(parts)


def mentions(entry: Entry, source: str) -> bool:
    return bool(_bounded(_form(entry.term)).search(source))


def rendered(entry: Entry, output: str) -> bool:
    forms = [entry.translation, *entry.variants]
    return any(_bounded(_form(f)).search(output) for f in forms if f.strip())


def in_unit(entries: list[Entry], sentences: list[str]) -> list[Entry]:
    text = " ".join(sentences)
    return [e for e in entries if mentions(e, text)]


def missing(entries: list[Entry], source: str, output: str) -> list[Entry]:
    """The entries the source sentence uses whose translation the output does not carry."""
    return [e for e in entries if mentions(e, source) and not rendered(e, output)]


def merge(caller: list[Entry], found: list[Entry]) -> list[Entry]:
    """The caller's entries win over the editor's for the same term."""
    taken = {e.term.casefold() for e in caller}
    return caller + [e for e in found if e.term.casefold() not in taken]


def parse(items: list[dict] | None) -> list[Entry]:
    out = []
    for item in items or []:
        term, translation = str(item.get("term", "")).strip(), str(item.get("translation", "")).strip()
        if not term or not translation:
            raise ValueError("each glossary entry needs a term and a translation")
        out.append(Entry(term, translation, [str(v) for v in item.get("variants") or []]))
    return out
