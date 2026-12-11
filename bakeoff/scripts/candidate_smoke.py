"""Five units through a candidate system before its runs: scripts/candidate_smoke.py SYSTEM_ID. One episode unit per
language from tr_episodes_v3 (the numbered production format), each printed with its output and rule checks."""
import os
import json
import sys
from pathlib import Path

import yaml

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
sys.path.insert(0, str(CODE))
import adapter  # noqa: E402

params = yaml.safe_load((ROOT / "data" / "systems" / f"{sys.argv[1]}.yaml").read_text())["params"]
rec = json.loads((ROOT / "data" / "datasets" / "tr_episodes_v3.json").read_text())
picked = {}
for it in rec["items"]:
    lang = it["fields"]["lang"]
    text = (ROOT / rec["source_dir"] / it["source_path"]).read_text()
    if lang not in picked and len(json.loads(text)["sentences"]) > 1:
        picked[lang] = (it["item_id"], text)
fails = 0
for lang, (item_id, text) in sorted(picked.items()):
    r = adapter.call_system(text, params)
    s = adapter.score(r.output, None, text)
    fails += s["rules_pass"] < 1
    print(f"== {item_id} {r.latency_ms / 1000:.1f}s finish={r.meta.get('finish_reason')} "
          f"rules_pass={s['rules_pass']} line_mismatch={s.get('line_mismatch')} english={s.get('english')}")
    print(r.output[:400])
print(f"SMOKE {'PASS' if not fails else 'FAIL'}: {len(picked) - fails}/{len(picked)} units passed the rules")
