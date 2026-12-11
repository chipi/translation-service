# usage: ../translation-bakeoff/.venv/bin/python scripts/template_check.py \
#   ../translation-bakeoff/data/materialized/<dataset> [...]
"""Render translategemma_plain_chat.jinja locally (as vLLM/transformers do) and compare its token ids, tokenized
without added special tokens as vLLM does for chat, with the pipeline's raw prompt. Tokenize calls only."""

import json
import sys
import urllib.request
from pathlib import Path

from jinja2.sandbox import ImmutableSandboxedEnvironment

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "translation-bakeoff")
)  # the units and prompt live there (private)
import adapter  # noqa: E402

BASE = "https://litellm.tail6d0ed4.ts.net/v1/translate/tokenize"
MODEL = "google/translategemma-12b-it"


def raise_exception(m):
    raise ValueError(m)


env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)
env.globals["raise_exception"] = raise_exception
tpl = env.from_string((Path(__file__).resolve().parents[1] / "vllm" / "translategemma_plain_chat.jinja").read_text())


def tok(body):
    req = urllib.request.Request(
        BASE,
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": "Bearer EMPTY"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["tokens"]


items = [json.loads(p.read_text()) for d in sys.argv[1:] for p in sorted(Path(d).glob("*.txt"))]
same = 0
for it in items:
    raw = adapter.render_translategemma(it)
    body = raw.split("<start_of_turn>user\n", 1)[1].split("<end_of_turn>", 1)[0]
    rendered = tpl.render(messages=[{"role": "user", "content": body}], bos_token="<bos>", add_generation_prompt=True)
    a = tok({"model": MODEL, "prompt": raw})
    b = tok({"model": MODEL, "prompt": rendered, "add_special_tokens": False})
    same += a == b
    if a != b:
        print("DIFF", it["lang"], len(a), len(b))
print(f"{same}/{len(items)} identical token ids")
