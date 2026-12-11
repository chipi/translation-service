"""Term consistency per document (RFC-0017 §8.1, D32): scripts/term_consistency.py RUN_ID [...]

For a run on a whole-document set (tr_episodes_whole_v1), per document: the source names are capitalised spans that
do not open a sentence, and a name counts when it occurs in two or more sentences. Each occurrence's rendering is the
capitalised span of the aligned English line (sentence opener and possessive stripped) most like the name (difflib
ratio >= 0.5), or `<missing>`. A name is consistent when its renderings agree, `<missing>` aside (a pronoun or a
rephrase is not a second rendering): inflections that share their first five letters agree (Colombia/Colombian), and
so does a rendering inside another (Bösing/Sabine Bösing, a title added). German capitalises every noun, so in German
documents only names the English keeps verbatim at least once count. The ratio is consistent names over repeated
names. It finds inconsistency, not wrongness: a name dropped every time is consistent. Units that fail alignment are left out and
counted. Writes results/scores/consistency/<run>.json.
"""
import os
import json
import re
import sys
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import rules  # noqa: E402

CAP = re.compile(r"\b[A-ZÀ-ÖØ-Þ][\w'’-]+(?:\s+(?:[A-ZÀ-ÖØ-Þ][\w'’-]+|de|da|di|del|della|do|dos|von|van|la|le))*"
                 r"(?<![\s-])")
OPENER = re.compile(r"^\W*[\w'’-]+")


def names(sentence: str) -> list[str]:
    first = OPENER.match(sentence)
    start = first.end() if first else 0
    out = []
    for m in CAP.finditer(sentence):
        span = m.group(0)
        if m.start() < start:  # the sentence's first word is capitalised anyway; keep what follows it
            rest = span[start - m.start():].strip()
            if not rest or not rest[0].isupper():
                continue
            span = rest
        if len(span) >= 3:
            out.append(span)
    return out


def rendering(name: str, english: str) -> str:
    spans = [re.sub(r"['’]s$", "", s) for s in names(english)]
    best = max(spans, key=lambda s: SequenceMatcher(None, name.lower(), s.lower()).ratio(), default="")
    if best and SequenceMatcher(None, name.lower(), best.lower()).ratio() >= 0.5:
        return best
    return "<missing>"


def same(a: str, b: str) -> bool:
    """One rendering: inflected (Colombia/Colombian), or one inside the other (Bösing/Sabine Bösing,
    Minister Dias Toffoli/Dias Toffoli), as a later mention shortens a name or adds a title."""
    a, b = a.lower(), b.lower()
    if a == b or a + "s" == b or b + "s" == a or (min(len(a), len(b)) >= 5 and a[:5] == b[:5]):
        return True
    short, long_ = sorted((a.split(), b.split()), key=len)
    return any(long_[i:i + len(short)] == short for i in range(len(long_) - len(short) + 1))


def consistent(renderings: list[str]) -> bool:
    kept = [r for r in renderings if r != "<missing>"]  # a pronoun or a rephrase is not a second rendering
    return all(same(x, y) for i, x in enumerate(kept) for y in kept[i + 1:])


out_dir = CODE / "results" / "scores" / "consistency"
out_dir.mkdir(parents=True, exist_ok=True)
for run_id in sys.argv[1:]:
    run = json.loads((ROOT / "data" / "runs" / run_id / "run.json").read_text())
    ds = json.loads((ROOT / "data" / "datasets" / f"{run['dataset_id']}.json").read_text())
    items = {it["item_id"]: it for it in ds["items"]}
    occ: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    seen: dict[str, dict[str, set]] = defaultdict(lambda: defaultdict(set))
    misaligned = 0
    german: set[str] = set()
    for line in (ROOT / "data" / "runs" / run_id / "outputs.jsonl").open():
        o = json.loads(line)
        it = items[o["item_id"]]
        src = json.loads((ROOT / ds["source_dir"] / it["source_path"]).read_text())
        chk = rules.check_unit(src["sentences"], src.get("context"), o.get("text") or "")
        if not chk["aligned"]:
            misaligned += 1
            continue
        doc = it["fields"]["doc"]
        if it["fields"]["lang"] == "de":
            german.add(doc)
        for k, (s, e) in enumerate(zip(src["sentences"], chk["english"])):
            for n in set(names(s)):
                occ[doc][n].append(rendering(n, e))
                seen[doc][n].add((o["item_id"], k))
    per_doc = {}
    for doc, terms in occ.items():
        repeated = {n: r for n, r in terms.items() if len(seen[doc][n]) >= 2}
        if doc in german:  # German capitalises every noun: keep only names the English keeps verbatim somewhere
            repeated = {n: r for n, r in repeated.items() if n in r}
        bad = {n: sorted(set(r)) for n, r in repeated.items() if not consistent(r)}
        per_doc[doc] = {"repeated": len(repeated), "consistent": len(repeated) - len(bad),
                        "ratio": round((len(repeated) - len(bad)) / len(repeated), 4) if repeated else None,
                        "inconsistent": bad}
    rated = [d for d in per_doc.values() if d["repeated"]]
    total = sum(d["repeated"] for d in rated)
    rec = {"run_id": run_id, "dataset_id": run["dataset_id"], "documents": len(per_doc),
           "repeated_names": total, "ratio": round(sum(d["consistent"] for d in rated) / total, 4) if total else None,
           "misaligned_units": misaligned, "per_doc": per_doc}
    (out_dir / f"{run_id}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    print(f"{run_id}: term consistency {rec['ratio']} over {total} repeated names in {len(per_doc)} documents"
          f" ({misaligned} misaligned units left out)  "
          + "  ".join(f"{d}={v['ratio']}({v['repeated']})" for d, v in sorted(per_doc.items())))
