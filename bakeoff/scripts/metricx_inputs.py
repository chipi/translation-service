"""MetricX-24 input jsonl for runs' saved outputs: scripts/metricx_inputs.py OUT.jsonl RUN_ID [...] [--limit N].
One line per item: {"run_id", "item_id", "source", "hypothesis", "reference"} (reference empty off FLORES). The English
is the unit's lines as rules.check_unit reads them, joined; the source is the unit's sentences, joined."""
import os
import argparse
import json
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import rules  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("runs", nargs="+")
ap.add_argument("--limit", type=int, default=0)
a = ap.parse_args()

n = 0
with open(a.out, "w") as f:
    for run_id in a.runs:
        run = json.loads((ROOT / "data" / "runs" / run_id / "run.json").read_text())
        ds = json.loads((ROOT / "data" / "datasets" / f"{run['dataset_id']}.json").read_text())
        items = {it["item_id"]: it for it in ds["items"]}
        answers = ROOT / "data" / "labels" / run["dataset_id"] / "answers"
        rows = [json.loads(line) for line in (ROOT / "data" / "runs" / run_id / "outputs.jsonl").open()]
        for o in rows[: a.limit or None]:
            it = items[o["item_id"]]
            src = json.loads((ROOT / ds["source_dir"] / it["source_path"]).read_text())
            chk = rules.check_unit(src["sentences"], src.get("context"), o.get("text") or "")
            ref_file = answers / f"{o['item_id']}.txt"
            ref = json.loads(ref_file.read_text())["english"] if ref_file.exists() else ""
            f.write(json.dumps({"run_id": run_id, "item_id": o["item_id"], "source": " ".join(src["sentences"]),
                                "hypothesis": " ".join(chk["english"]).strip(), "reference": ref},
                               ensure_ascii=False) + "\n")
            n += 1
print(f"{n} lines -> {a.out}")
