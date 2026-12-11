"""Paired non-inferiority of candidates against the baseline on per-item scores (RFC-0017 §3 step 2, §5):
scripts/paired_test.py --metric kiwi --baseline RUN --margin-runs RUN RUN [...] CANDIDATE_RUN [...]

Per item, candidate minus baseline (higher is better), on the items both scored. A bootstrap over items (10,000
resamples, seed fixed) gives the mean difference and its one-sided 95% lower bound, overall and per language.
Non-inferior when the lower bound is above minus the margin.

The margin is the hosted reference's run-to-run spread on the same metric (§5): the largest absolute difference in
system score between any two of the --margin-runs, over the items they share. No minimum effect was fixed before the
candidates ran, so the spread is the margin. Writes results/scores/paired/<metric>.json.
"""
import os
import argparse
import itertools
import json
import random
from collections import defaultdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
ap = argparse.ArgumentParser()
ap.add_argument("candidates", nargs="+")
ap.add_argument("--metric", default="kiwi")
ap.add_argument("--baseline", required=True)
ap.add_argument("--margin-runs", nargs="+", required=True)
ap.add_argument("--resamples", type=int, default=10000)
ap.add_argument("--name", help="writes results/scores/paired/<metric>_<name>.json, so a test on another set keeps the last")
a = ap.parse_args()


def per_item(run: str) -> dict[str, float]:
    return json.loads((CODE / "results" / "scores" / a.metric / f"{run}.json").read_text())["per_item"]


def lang(item_id: str) -> str:
    return item_id.split("-")[1]


systems = {json.loads((ROOT / "data" / "runs" / r / "run.json").read_text())["system_id"] for r in a.margin_runs}
if len(systems) != 1:  # a spread between two systems is a difference in quality, not run-to-run noise
    ap.error(f"--margin-runs must be repeats of one system, got {sorted(systems)}")
spreads = []
for r1, r2 in itertools.combinations(a.margin_runs, 2):
    p1, p2 = per_item(r1), per_item(r2)
    shared = sorted(set(p1) & set(p2))
    spreads.append({"runs": [r1, r2], "items": len(shared),
                    "diff": sum(p1[i] - p2[i] for i in shared) / len(shared)})
margin = max(abs(s["diff"]) for s in spreads)


def lower_bound(diffs: list[float], rng: random.Random) -> float:
    n = len(diffs)
    means = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(a.resamples))
    return means[int(0.05 * a.resamples)]


base = per_item(a.baseline)
out = {"metric": a.metric, "baseline": a.baseline, "margin": margin, "margin_from": spreads,
       "resamples": a.resamples, "candidates": {}}
print(f"margin {margin:.4f} ({a.metric}, the largest run-to-run spread of {len(a.margin_runs)} reference runs)")
for cand in a.candidates:
    c = per_item(cand)
    shared = sorted(set(c) & set(base))
    groups: dict[str, list[float]] = defaultdict(list)
    for i in shared:
        groups["all"].append(c[i] - base[i])
        groups[lang(i)].append(c[i] - base[i])
    rng = random.Random(20261211)
    res = {}
    for g in ["all"] + sorted(k for k in groups if k != "all"):
        d = groups[g]
        lb = lower_bound(d, rng)
        res[g] = {"n": len(d), "mean_diff": sum(d) / len(d), "lower95": lb, "noninferior": lb > -margin,
                  "wins": sum(x > 0 for x in d), "losses": sum(x < 0 for x in d)}
        print(f"{cand[:45]:46} {g:4} n={len(d):3} diff={res[g]['mean_diff']:+.4f} lower95={lb:+.4f} "
              f"{'NON-INFERIOR' if res[g]['noninferior'] else 'not shown'}  wins {res[g]['wins']} losses {res[g]['losses']}")
    out["candidates"][cand] = res
dest = CODE / "results" / "scores" / "paired" / (f"{a.metric}_{a.name}.json" if a.name else f"{a.metric}.json")
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(json.dumps(out, indent=1) + "\n")
print(f"wrote {dest.relative_to(CODE)}")
