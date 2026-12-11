"""What the episode pools hold for tr_hard_v1 (RFC-0016 §2's failure modes): scripts/hard_survey.py.
Counts, per language, the units production failed on and the candidates for each hard case. Reads the inboxes only."""
import os
import json
import re
import sys
from collections import Counter
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(ROOT / "data" / "dataset_sources"))
from episodes import _episode  # noqa: E402

failed, cases = Counter(), Counter()
for inbox in ("item10", "item10c"):
    for d in sorted((ROOT / ".inbox" / inbox).iterdir()):
        if not (d / "manifest.json").exists():
            continue
        meta, units = _episode(d)
        ledger = json.loads(next(d.glob("*.translation.json")).read_text())["units"]
        failed[meta["lang"]] += sum(1 for u in ledger if u.get("status") not in (None, "translated", "ok"))
        for u in units:
            text = " ".join(u["sentences"])
            words = len(text.split())
            lang = meta["lang"]
            cases[lang, "long>=300w"] += words >= 300
            cases[lang, "short<=3w"] += words <= 3
            cases[lang, "numbers>=3"] += len(re.findall(r"\d", text)) >= 3
            cases[lang, "names>=3"] += len(re.findall(r"(?<=[a-zà-ü,] )[A-ZÀ-Ü][a-zà-ü]+", text)) >= 3
            cases[lang, "units"] += 1
print("production status other than translated:", dict(failed))
for lang in sorted({k[0] for k in cases}):
    print(lang, {k[1]: v for k, v in cases.items() if k[0] == lang})
