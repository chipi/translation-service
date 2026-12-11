"""One item through one route, printed with its scores: scripts/smoke.py KIND [MODEL] [ITEM_ID]. Calls the route once."""
import os
import json
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import adapter  # noqa: E402

kind = sys.argv[1]
model = sys.argv[2] if len(sys.argv) > 2 else None
item_id = sys.argv[3] if len(sys.argv) > 3 else "flores-de-1"
rec = json.loads((ROOT / "data" / "datasets" / "tr_flores_v1.json").read_text())
it = next((i for i in rec["items"] if i["item_id"] == item_id), rec["items"][200])
text = (ROOT / rec["source_dir"] / it["source_path"]).read_text()
ref = (ROOT / "data" / "labels" / "tr_flores_v1" / "answers" / f"{it['item_id']}.txt").read_text()
params = {"kind": kind, "temperature": 0, "max_tokens": 512, **({"model": model} if model else {})}
res = adapter.call_system(text, params)
print(it["item_id"], json.loads(text)["sentences"][0][:120])
print("->", res.output.strip()[:200])
print("reference:", json.loads(ref)["english"][:200])
print("scores:", adapter.score(res.output, ref, text), f"{res.latency_ms:.0f} ms")
