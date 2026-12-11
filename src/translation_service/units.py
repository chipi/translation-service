"""Blocks to units: the document's sentences in order, packed up to a size the engine handles, each unit with the
source sentences before it as context (RFC-0018 §2 step 3). A unit may span blocks, so headings, list items and table
cells go with their neighbours instead of one call each. The engine translates context lines too; the service drops
them."""

import re
from dataclasses import dataclass

from .segment import Piece

MAX_CHARS = 1500
MAX_SENTENCES = 8
CONTEXT_SENTENCES = 2

_END = re.compile(r"[.!?…][\"'”’»)\]]*(?=\s+[\"'“‘«(\[]*[A-ZÀ-ÖØ-ÞĀ-ſА-ЯΑ-Ω0-9¿¡])|[。！？][」』）]*")


def sentences(text: str) -> list[str]:
    out, start = [], 0
    for m in _END.finditer(text):
        out.append(text[start : m.end()])
        start = m.end()
    out.append(text[start:])
    return [s.strip() for s in out if s.strip()]


@dataclass
class Unit:
    blocks: list[int]
    sentences: list[str]
    context: list[str]


def make_units(blocks: list[Piece]) -> list[Unit]:
    units: list[Unit] = []
    before: list[str] = []
    owners: list[int] = []
    group: list[str] = []

    def close() -> None:
        nonlocal owners, group
        if group:
            units.append(Unit(owners, group, before[-CONTEXT_SENTENCES:]))
            before.extend(group)
            owners, group = [], []

    for b, piece in enumerate(blocks):
        for s in sentences(piece.text):
            if group and (len(group) >= MAX_SENTENCES or sum(map(len, group)) + len(s) > MAX_CHARS):
                close()
            owners.append(b)
            group.append(s)
    close()
    return units
