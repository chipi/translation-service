"""A document as a sequence of pieces: text kept as it is (code, markup, blank lines) and blocks to translate.

Assembly is the concatenation of every piece's prefix, (translated) text and suffix, so a document whose blocks come
back unchanged is reproduced byte for byte. Markdown is read line by line, as the blocks agents write it in:
fenced code and front matter verbatim; headings, list items and quotes keep their markers; table cells are
translated one by one; consecutive plain lines are one paragraph.
"""

import re
from dataclasses import dataclass, field

_FENCE = re.compile(r"^\s*(```|~~~)")
_HEADING = re.compile(r"^(\s*#{1,6}\s+)(.*?)(\s*#*\s*)$")
_LIST = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?)(.*)$")
_QUOTE = re.compile(r"^(\s*(?:>\s?)+)(.*)$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
_HR = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_HTML = re.compile(r"^\s*<[^>]+>\s*$")


@dataclass
class Piece:
    prefix: str
    text: str = ""
    suffix: str = ""
    translate: bool = False


@dataclass
class Document:
    pieces: list[Piece] = field(default_factory=list)

    def blocks(self) -> list[Piece]:
        return [p for p in self.pieces if p.translate]

    def assemble(self) -> str:
        return "".join(p.prefix + p.text + p.suffix for p in self.pieces)


def _has_words(text: str) -> bool:
    return any(ch.isalpha() for ch in text)


def _block(doc: Document, prefix: str, text: str, suffix: str) -> None:
    if _has_words(text):
        doc.pieces.append(Piece(prefix, text, suffix, translate=True))
    else:
        doc.pieces.append(Piece(prefix + text + suffix))


def _table_row(doc: Document, line: str, eol: str) -> None:
    cells = line.split("|")
    for i, cell in enumerate(cells):
        lead = cell[: len(cell) - len(cell.lstrip())]
        trail = cell[len(cell.rstrip()) :]
        sep = "|" if i < len(cells) - 1 else eol
        _block(doc, lead, cell.strip(), trail + sep)


def parse_text(text: str) -> Document:
    """Plain text: paragraphs separated by blank lines; a paragraph's line breaks are joined, as in Markdown."""
    doc = Document()
    for part in re.split(r"(\n\s*\n)", text):
        if not part:
            continue
        if part.strip() == "" or not _has_words(part):
            doc.pieces.append(Piece(part))
            continue
        lead = part[: len(part) - len(part.lstrip())]
        trail = part[len(part.rstrip()) :]
        _block(doc, lead, " ".join(line.strip() for line in part.strip().splitlines()), trail)
    return doc


def parse_markdown(text: str) -> Document:
    doc = Document()
    lines = text.splitlines(keepends=True)
    # The open block: a paragraph, a list item or a quote, whose next lines may continue it. Its lines are joined, so a
    # sentence hard-wrapped across lines is one sentence to translate; the block comes back on one line.
    open_kind: str | None = None
    open_prefix = ""
    open_texts: list[str] = []
    open_eol = ""
    fence: str | None = None

    def flush() -> None:
        nonlocal open_kind
        if open_kind:
            _block(doc, open_prefix, " ".join(open_texts), open_eol)
            open_texts.clear()
            open_kind = None

    def start(kind: str, prefix: str, content: str, eol: str) -> None:
        nonlocal open_kind, open_prefix, open_eol
        flush()
        open_kind, open_prefix, open_eol = kind, prefix, eol
        open_texts.append(content.strip())

    i = 0
    if lines and lines[0].strip() == "---":
        end = next((j for j in range(1, len(lines)) if lines[j].strip() == "---"), None)
        if end is not None:
            doc.pieces.append(Piece("".join(lines[: end + 1])))
            i = end + 1
    for line in lines[i:]:
        body = line.rstrip("\n")
        eol = line[len(body) :]
        if fence:
            doc.pieces.append(Piece(line))
            if body.strip().startswith(fence):
                fence = None
            continue
        m = _FENCE.match(body)
        if m:
            flush()
            fence = m.group(1)
            doc.pieces.append(Piece(line))
            continue
        if not body.strip() or _HR.match(body) or _HTML.match(body) or _TABLE_SEP.match(body):
            flush()
            doc.pieces.append(Piece(line))
            continue
        if body.lstrip().startswith("|"):
            flush()
            _table_row(doc, body, eol)
            continue
        m = _HEADING.match(body)
        if m:
            flush()
            _block(doc, m.group(1), m.group(2), m.group(3) + eol)
            continue
        m = _QUOTE.match(body)
        if m:
            if open_kind == "quote" and open_prefix.strip() == m.group(1).strip():
                open_texts.append(m.group(2).strip())
                open_eol = eol
            else:
                start("quote", m.group(1), m.group(2), eol)
            continue
        m = _LIST.match(body)
        if m:
            start("list", m.group(1), m.group(2), eol)
            continue
        if open_kind == "para" or (open_kind == "list" and body[:1].isspace()):
            open_texts.append(body.strip())
            open_eol = eol
        else:
            start("para", body[: len(body) - len(body.lstrip())], body, eol)
    flush()
    return doc


def parse(text: str, fmt: str) -> Document:
    if fmt == "markdown":
        return parse_markdown(text)
    if fmt == "text":
        return parse_text(text)
    raise ValueError(f"unsupported format {fmt!r}: text or markdown")
