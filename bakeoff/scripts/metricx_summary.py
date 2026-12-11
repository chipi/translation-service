"""MetricX-24 predictions per run and language: scripts/metricx_summary.py PRED.jsonl [...]. Lower is better (0-25).
Writes results/scores/metricx/<run>.json (mode, model, per-language means, per-item scores)."""
import os
import json
import sys
from collections import defaultdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
MODEL = "google/metricx-24-hybrid-large-v2p6"
by_run: dict = defaultdict(lambda: defaultdict(dict))
for path in sys.argv[1:]:
    mode = "qe" if ".qe." in Path(path).name else "ref"
    for line in open(path):
        r = json.loads(line)
        by_run[(r["run_id"], mode)][r["item_id"].split("-")[1]][r["item_id"]] = round(r["prediction"], 4)

out = CODE / "results" / "scores" / "metricx"
out.mkdir(parents=True, exist_ok=True)
langs = ["de", "es", "fr", "it", "pt"]
print(f"{'run':40}{'mode':>5}" + "".join(f"{x:>7}" for x in langs) + f"{'all':>7}{'n':>5}")
for (run_id, mode), by in sorted(by_run.items()):
    every = [v for d in by.values() for v in d.values()]
    means = {k: round(sum(d.values()) / len(d), 3) for k, d in sorted(by.items())}
    rec = {"run_id": run_id, "mode": mode, "model": MODEL, "items": len(every), "mean": round(sum(every) / len(every), 3),
           "by_lang": means, "per_item": {i: s for d in by.values() for i, s in d.items()}}
    (out / f"{run_id}.{mode}.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{run_id:40}{mode:>5}" + "".join(f"{means[x]:7.2f}" if x in means else f"{'-':>7}" for x in langs)
          + f"{rec['mean']:7.2f}{len(every):5}")
