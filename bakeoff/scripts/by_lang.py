"""A metric per language for runs, from their predictions.jsonl: scripts/by_lang.py METRIC RUN_ID [RUN_ID ...].
The language is the item id's second part (flores-de-12, ep-de-...)."""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

RUNS = Path(os.environ.get("BAKEOFF_DATA") or Path(__file__).resolve().parents[3] / "translation-bakeoff") / "data" / "runs"
metric = sys.argv[1]
langs = ["de", "es", "fr", "it", "pt"]
print(f"{'run':44}" + "".join(f"{lang:>8}" for lang in langs) + f"{'all':>8}")
for run_id in sys.argv[2:]:
    by = defaultdict(list)
    for pred in sorted((RUNS / run_id / "scores").glob("*/predictions.jsonl")):
        for line in pred.open():
            row = json.loads(line)
            value = (row.get("scores") or row).get(metric)
            if value is not None:
                by[row["item_id"].split("-")[1]].append(value)
    cells = [sum(by[lang]) / len(by[lang]) if by[lang] else None for lang in langs]
    every = [v for lang in langs for v in by[lang]]
    print(f"{run_id:44}" + "".join(f"{c:8.1f}" if c is not None else f"{'-':>8}" for c in cells)
          + (f"{sum(every) / len(every):8.1f}" if every else ""))
