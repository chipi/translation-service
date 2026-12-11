"""Throughput of one arm at a fixed concurrency (RFC-0016 §4; podcast_scraper #2251's first item for the baseline):
scripts/throughput.py SYSTEM DATASET [--concurrency 4] [--limit N] [--out FILE].

Sends the dataset's items through the arm with N in flight, as the pipeline does (translation_max_concurrency: 4), and
reports units per minute, completion tokens per second (summed over the run's wall time) and per-unit latency
percentiles. The outputs are not scored here; `evh run` does that. Run it on a quiet DGX and say so in the record.
"""
import os
import argparse
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import adapter  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("system")
ap.add_argument("dataset")
ap.add_argument("--concurrency", type=int, default=4)
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--out", default="")
a = ap.parse_args()

params = yaml.safe_load((ROOT / "data" / "systems" / f"{a.system}.yaml").read_text())["params"]
rec = json.loads((ROOT / "data" / "datasets" / f"{a.dataset}.json").read_text())
items = rec["items"][: a.limit or None]
texts = [(ROOT / rec["source_dir"] / it["source_path"]).read_text() for it in items]


def one(text):
    t0 = time.monotonic()
    try:
        r = adapter.call_system(text, params)
        return (time.monotonic() - t0, r.tokens_out or 0, None)
    except Exception as e:  # noqa: BLE001 - counted and reported, not hidden
        return (time.monotonic() - t0, 0, f"{type(e).__name__}: {e}"[:200])


t0 = time.monotonic()
with ThreadPoolExecutor(a.concurrency) as pool:
    res = list(pool.map(one, texts))
wall = time.monotonic() - t0
lat = sorted(x[0] for x in res)
errors = [x[2] for x in res if x[2]]
q = statistics.quantiles(lat, n=100) if len(lat) > 1 else [lat[0]] * 99
out = {"system": a.system, "dataset": a.dataset, "concurrency": a.concurrency, "units": len(res),
       "errors": len(errors), "wall_s": round(wall, 1), "units_per_min": round(len(res) / wall * 60, 2),
       "completion_tok_per_s": round(sum(x[1] for x in res) / wall, 2),
       "latency_s": {"p50": round(q[49], 2), "p90": round(q[89], 2), "p99": round(q[98], 2), "max": round(lat[-1], 2)},
       "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "first_errors": errors[:3]}
print(json.dumps(out, indent=1))
if a.out:
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
