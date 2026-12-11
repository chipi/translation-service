"""Paired candidate minus baseline on CometKiwi and MetricX QE, by sentences per unit:
scripts/gap_by_length.py BASELINE_RUN CANDIDATE_RUN. Tests whether a per-sentence arm's MetricX gap grows with unit
length (context lost) or is flat (it is there for 1-sentence units too)."""
import os
import json
import sys
from collections import defaultdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
base, cand = sys.argv[1], sys.argv[2]
kiwi = {r: json.loads((CODE / "results/scores/kiwi" / f"{r}.json").read_text())["per_item"] for r in (base, cand)}
mx = {r: json.loads((CODE / "results/scores/metricx" / f"{r}.qe.json").read_text())["per_item"] for r in (base, cand)}
ds = json.loads((ROOT / "data/datasets/tr_episodes_v3.json").read_text())
n_sent = {i["item_id"]: len(json.loads((ROOT / ds["source_dir"] / i["source_path"]).read_text())["sentences"])
          for i in ds["items"]}
bins = defaultdict(lambda: {"kiwi": [], "mx": []})
for i, n in n_sent.items():
    b = "1" if n == 1 else "2-3" if n <= 3 else "4-6" if n <= 6 else "7+"
    if i in kiwi[base] and i in kiwi[cand]:
        bins[b]["kiwi"].append(kiwi[cand][i] - kiwi[base][i])
    if i in mx[base] and i in mx[cand]:
        bins[b]["mx"].append(mx[cand][i] - mx[base][i])
for b in ("1", "2-3", "4-6", "7+"):
    k, m = bins[b]["kiwi"], bins[b]["mx"]
    print(f"{b:4} n={len(k):3} kiwi diff {sum(k) / len(k):+.4f}  metricx diff {sum(m) / len(m):+.3f} (lower is better)")
