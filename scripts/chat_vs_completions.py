# usage: ../translation-bakeoff/.venv/bin/python scripts/chat_vs_completions.py \
#   ../translation-bakeoff/data/materialized/<dataset> [N]
"""Served-template check (RFC-0018 §7 way 1), after vllm-translate runs with --chat-template: on N units, a plain chat
message must tokenize as the pipeline's raw prompt (/tokenize with `messages`), and /v1/chat/completions must return
the same text as /v1/completions, both through the gateway's pass-through at temperature 0, one request at a time."""

import json
import random
import sys
import urllib.request
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "translation-bakeoff")
)  # the units and prompt live there (private)
import adapter  # noqa: E402

GW = "https://litellm.tail6d0ed4.ts.net/v1/translate"
DGX = "http://100.69.49.126:8005"  # chat completions: the gateway passes only completions, models and tokenize
MODEL = "google/translategemma-12b-it"


def post(path, body, base=GW):
    req = urllib.request.Request(
        base + path,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
    )
    with urllib.request.urlopen(req, timeout=900) as r:
        return json.load(r)


paths = sorted(Path(sys.argv[1]).glob("*.txt"))
n = int(sys.argv[2]) if len(sys.argv) > 2 else 20
items = [json.loads(p.read_text()) for p in random.Random(20261211).sample(paths, min(n, len(paths)))]
same_tok = same_out = 0
for it in items:
    raw = adapter.render_translategemma(it)
    body = raw.split("<start_of_turn>user\n", 1)[1].split("<end_of_turn>", 1)[0]
    msgs = [{"role": "user", "content": body}]
    a = post("/tokenize", {"model": MODEL, "prompt": raw})["tokens"]
    b = post("/tokenize", {"model": MODEL, "messages": msgs, "add_generation_prompt": True})["tokens"]
    c = post(
        "/v1/completions",
        {"model": MODEL, "prompt": raw, "temperature": 0, "max_tokens": 2048, "stop": ["<end_of_turn>"]},
    )["choices"][0]["text"]
    d = post(
        "/v1/chat/completions",
        {"model": MODEL, "messages": msgs, "temperature": 0, "stop": ["<end_of_turn>"], "max_tokens": 2048},
        base=DGX,
    )["choices"][0]["message"]["content"]
    same_tok += a == b
    same_out += c.strip() == (d or "").strip()
    if a != b or c.strip() != (d or "").strip():
        print("DIFF", it["lang"], "tokens" if a != b else "", "output" if c.strip() != (d or "").strip() else "")
print(f"tokens identical {same_tok}/{len(items)}; outputs identical {same_out}/{len(items)}")
