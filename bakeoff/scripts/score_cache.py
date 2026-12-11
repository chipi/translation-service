"""The model-based scores (CometKiwi, COMET, MetricX QE) as one lookup for adapter.score: scripts/score_cache.py.

The scorers run outside the harness (results/scores/<metric>/<run>.json, per item). This writes data/score_cache.jsonl:
one line per (item text, output) with whatever metrics were computed for it, keyed by sha256 of the item's text and
the run's output, so `evh rescore` puts them into the harness's records for $0 and no model is loaded during scoring.
A run's per-item scores are matched to its outputs.jsonl and its dataset's materialized item text.
"""
import os
import hashlib
import re
import sys
import json
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
FILES = {"kiwi": ("kiwi", ".json"), "comet": ("comet", ".json"), "metricx_qe": ("metricx", ".qe.json")}


def key(item_text: str, output: str) -> str:
    return hashlib.sha256(f"{item_text}\0{output}".encode()).hexdigest()


cache: dict[str, dict] = {}
texts: dict[str, dict[str, str]] = {}
for metric, (folder, suffix) in FILES.items():
    for f in sorted((CODE / "results" / "scores" / folder).glob(f"*{suffix}")):
        if folder == "metricx" and not f.name.endswith(".qe.json"):
            continue
        run_id = f.name[: -len(suffix)]
        run_dir = ROOT / "data" / "runs" / run_id
        if not run_dir.exists():
            run_dir = ROOT / "data" / "stopped_runs" / run_id
        if not (run_dir / "outputs.jsonl").exists():
            continue
        ds = json.loads((run_dir / "run.json").read_text())["dataset_id"]
        if ds not in texts:
            mat = ROOT / "data" / "materialized" / ds
            texts[ds] = {p.stem: p.read_text() for p in mat.glob("*.txt")} if mat.exists() else {}
        outputs = {json.loads(line)["item_id"]: json.loads(line)["text"] for line in (run_dir / "outputs.jsonl").open()}
        for item_id, value in json.loads(f.read_text())["per_item"].items():
            if item_id in outputs and item_id in texts[ds]:
                cache.setdefault(key(texts[ds][item_id], outputs[item_id]), {})[metric] = value
dest = ROOT / "data" / "score_cache.jsonl"
with dest.open("w") as fh:
    for k in sorted(cache):
        fh.write(json.dumps({"sha256": k, **cache[k]}) + "\n")
sha = hashlib.sha256(dest.read_bytes()).hexdigest()
adapter = CODE / "adapter.py"
src = adapter.read_text()
pinned = re.sub(r'^SCORE_CACHE_SHA256 = ".*"$', f'SCORE_CACHE_SHA256 = "{sha}"', src, count=1, flags=re.M)
if pinned == src and f'"{sha}"' not in src:
    sys.exit("adapter.py has no SCORE_CACHE_SHA256 line to pin")
adapter.write_text(pinned)
print(f"pinned the cache's sha256 {sha[:12]} in adapter.py (a new scorer: evh rescore records it as one)")
print(f"wrote {dest.relative_to(ROOT)}: {len(cache)} (item, output) pairs; "
      + ", ".join(f"{m} {sum(m in v for v in cache.values())}" for m in FILES))
