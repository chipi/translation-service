"""COMET (Unbabel/wmt22-comet-da, reference-based) over runs' saved outputs: scripts/comet_score.py RUN_ID [...]
[--limit N] [--gpus 0]. FLORES only (it needs the human reference). Writes results/scores/comet/<run>.json: the system
score, per-language means and per-item scores, with the model and its revision. Outputs are read as the run saved them;
nothing is called again.
"""
import os
import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import rules  # noqa: E402

MODELS = {"comet": "Unbabel/wmt22-comet-da", "kiwi": "Unbabel/wmt22-cometkiwi-da"}

ap = argparse.ArgumentParser()
ap.add_argument("runs", nargs="+")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--gpus", type=int, default=0)
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--metric", choices=sorted(MODELS), default="comet", help="kiwi: CometKiwi, reference-free (episodes too)")
a = ap.parse_args()

from comet import download_model, load_from_checkpoint  # noqa: E402

MODEL = MODELS[a.metric]
model = load_from_checkpoint(download_model(MODEL))
out_dir = CODE / "results" / "scores" / a.metric
out_dir.mkdir(parents=True, exist_ok=True)

for run_id in a.runs:
    run = json.loads((ROOT / "data" / "runs" / run_id / "run.json").read_text())
    ds = json.loads((ROOT / "data" / "datasets" / f"{run['dataset_id']}.json").read_text())
    items = {it["item_id"]: it for it in ds["items"]}
    rows = []
    for line in (ROOT / "data" / "runs" / run_id / "outputs.jsonl").open():
        o = json.loads(line)
        it = items[o["item_id"]]
        src = json.loads((ROOT / ds["source_dir"] / it["source_path"]).read_text())
        ref_file = ROOT / "data" / "labels" / run["dataset_id"] / "answers" / f"{o['item_id']}.txt"
        ref = json.loads(ref_file.read_text()) if ref_file.exists() else {"english": ""}
        if a.metric == "comet" and not ref["english"]:
            sys.exit(f"{run_id}: no reference for {o['item_id']}; COMET needs one (use --metric kiwi)")
        chk = rules.check_unit(src["sentences"], src.get("context"), o.get("text") or "")
        lines = ref.get("lines")
        if a.metric == "kiwi" and not lines:  # no reference: align on the source sentences
            lines = [""] * len(src["sentences"])
        if lines and chk["aligned"] and len(chk["english"]) == len(lines) == len(src["sentences"]):  # per line (RFC-0017 §1)
            for s, h, r in zip(src["sentences"], chk["english"], lines):
                rows.append({"item_id": o["item_id"], "src": s, "mt": h, "ref": r})
        else:  # single-sentence sets, or a misaligned unit: the joined text against the joined reference
            rows.append({"item_id": o["item_id"], "src": " ".join(src["sentences"]),
                         "mt": " ".join(chk["english"]).strip(), "ref": ref["english"]})
    if a.limit:
        keep = list(dict.fromkeys(r["item_id"] for r in rows))[: a.limit]
        rows = [r for r in rows if r["item_id"] in set(keep)]
    t0 = time.monotonic()
    keys = ("src", "mt", "ref") if a.metric == "comet" else ("src", "mt")
    pred = model.predict([{k: r[k] for k in keys} for r in rows], batch_size=a.batch, gpus=a.gpus,
                         progress_bar=False)
    took = time.monotonic() - t0
    unit: dict[str, list[float]] = defaultdict(list)
    for r, s in zip(rows, pred.scores):
        unit[r["item_id"]].append(s)
    per_item = {i: sum(v) / len(v) for i, v in unit.items()}
    by = defaultdict(list)
    for i, s in per_item.items():
        by[i.split("-")[1]].append(s)
    rec = {"run_id": run_id, "dataset_id": run["dataset_id"], "model": MODEL, "items": len(per_item),
           "system_score": round(sum(per_item.values()) / len(per_item), 4), "scored_lines": len(rows),
           "by_lang": {k: round(sum(v) / len(v), 4) for k, v in sorted(by.items())},
           "seconds": round(took, 1), "per_item": {i: round(s, 4) for i, s in per_item.items()}}
    if not a.limit:
        (out_dir / f"{run_id}.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{run_id}: {a.metric} {rec['system_score']} over {len(per_item)} items ({len(rows)} lines) in {took:.0f} s  {rec['by_lang']}")
