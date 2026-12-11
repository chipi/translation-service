"""MetricX-24 input over windows of consecutive units (RFC-0017 D41, descriptive only): scripts/metricx_windows.py
OUT.jsonl RUN_ID [...] [--size 3]. For a run on a whole-document set, each window is `size` consecutive units of one
document (sliding by one unit), source and English each joined in order, so the metric reads a unit with its
neighbours. A window with a misaligned unit is skipped and counted. One line per window, as metricx_inputs.py writes,
with run_id "<run>.win<size>" so metricx_summary.py keeps it apart from unit scores; item_id is the window's first
unit."""
import os
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import rules  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("runs", nargs="+")
ap.add_argument("--size", type=int, default=3)
a = ap.parse_args()

n = 0
with open(a.out, "w") as f:
    for run_id in a.runs:
        run = json.loads((ROOT / "data" / "runs" / run_id / "run.json").read_text())
        ds = json.loads((ROOT / "data" / "datasets" / f"{run['dataset_id']}.json").read_text())
        items = {it["item_id"]: it for it in ds["items"]}
        docs: dict[str, list] = defaultdict(list)
        for line in (ROOT / "data" / "runs" / run_id / "outputs.jsonl").open():
            o = json.loads(line)
            it = items[o["item_id"]]
            src = json.loads((ROOT / ds["source_dir"] / it["source_path"]).read_text())
            chk = rules.check_unit(src["sentences"], src.get("context"), o.get("text") or "")
            docs[it["fields"]["doc"]].append((int(it["fields"]["pos"]), o["item_id"], src["sentences"],
                                              chk["english"] if chk["aligned"] else None))
        skipped = 0
        for units in docs.values():
            units.sort()
            for i in range(len(units) - a.size + 1):
                win = units[i:i + a.size]
                if any(u[3] is None for u in win):
                    skipped += 1
                    continue
                f.write(json.dumps({"run_id": f"{run_id}.win{a.size}", "item_id": win[0][1],
                                    "source": " ".join(s for u in win for s in u[2]),
                                    "hypothesis": " ".join(e for u in win for e in u[3]).strip(), "reference": ""},
                                   ensure_ascii=False) + "\n")
                n += 1
        print(f"{run_id}: {skipped} windows skipped (a misaligned unit)")
print(f"{n} windows -> {a.out}")
