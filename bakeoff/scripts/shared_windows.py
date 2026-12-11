"""Means of window scores over the windows every listed run has: scripts/shared_windows.py METRIC_FILE [...].
METRIC_FILE is results/scores/metricx/<run>.win3.qe.json; a window a run skipped (a misaligned unit) is left out for all,
so the runs are compared on the same text. Prints each run's mean and its paired mean difference from the first."""
import json
import sys

recs = [json.load(open(p)) for p in sys.argv[1:]]
shared = set.intersection(*(set(r["per_item"]) for r in recs))
base = recs[0]["per_item"]
print(f"{len(shared)} windows shared by {len(recs)} runs (lower is better)")
for r in recs:
    p = r["per_item"]
    mean = sum(p[i] for i in shared) / len(shared)
    diff = sum(p[i] - base[i] for i in shared) / len(shared)
    better = sum(p[i] < base[i] for i in shared)
    worse = sum(p[i] > base[i] for i in shared)
    print(f"{r['run_id']:48} mean {mean:.3f}  vs first {diff:+.3f}  better {better} worse {worse}")
