"""Europarl-ST's test split as jsonl, for the tr_europarl source: run with .venv-metricx/bin/python (it has pyarrow; the
main venv's NumPy 1.x cannot load it). Reads the HF mirror tj-solergibert/Europarl-ST at a pinned commit (CC BY-NC 4.0;
the operator accepted non-commercial data for private scoring, 2026-12-10) and keeps segments spoken in es, it, pt, de
or fr that carry an English translation. Writes .cache/europarl/test.jsonl: {"seg", "lang", "source", "english"}.
"""
import os
import hashlib
import json
import urllib.request
from pathlib import Path

import pyarrow.parquet as pq

CODE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get("BAKEOFF_DATA") or CODE.parents[1] / "translation-bakeoff")
REV = "9635c1dc32c9"
URL = (f"https://huggingface.co/datasets/tj-solergibert/Europarl-ST/resolve/{REV}/"
       "data/test-00000-of-00001-a20ab69c25d8337e.parquet")
OUT = ROOT / ".cache" / "europarl"
OUT.mkdir(parents=True, exist_ok=True)
pq_path = OUT / "test.parquet"
if not pq_path.exists():
    urllib.request.urlretrieve(URL, pq_path)
print("parquet sha256", hashlib.sha256(pq_path.read_bytes()).hexdigest())

rows = pq.read_table(pq_path).to_pylist()
kept = 0
with (OUT / "test.jsonl").open("w") as f:
    for i, r in enumerate(rows):
        lang = r["original_language"]
        tr = r["transcriptions"] or {}
        if lang in {"es", "it", "pt", "de", "fr"} and (tr.get(lang) or "").strip() and (tr.get("en") or "").strip():
            f.write(json.dumps({"seg": f"{r['audio_path']}:{r['segment_start']:.2f}", "lang": lang,
                                "source": tr[lang].strip(), "english": tr["en"].strip()}, ensure_ascii=False) + "\n")
            kept += 1
print(f"{len(rows)} test segments, {kept} spoken in es/it/pt/de/fr with English")
