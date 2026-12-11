# usage: set -a; . ~/.config/translation-service/gateway.env; set +a
#        uv run python scripts/live_check.py tests/data/sample.md en de ja sr
"""Translate a document through the real gateway (the service's Translator, no HTTP layer) into each target and print
the report and the time per 1,000 words; writes each translation next to the source as <name>.<target>.md."""

import asyncio
import json
import os
import sys
from pathlib import Path

from translation_service.engine import Engine
from translation_service.service import Translator

BASE = os.environ.get("GATEWAY_BASE", "https://litellm.tail6d0ed4.ts.net/v1")


async def main(path: Path, source: str, targets: list[str]) -> None:
    text = path.read_text()
    words = len(text.split())
    engine = Engine(BASE, os.environ["GATEWAY_KEY"])
    try:
        for target in targets:
            out, report = await Translator(engine).translate(text, target, source, "markdown")
            path.with_suffix(f".{target}.md").write_text(out)
            r = report.as_dict()
            print(f"{source}>{target}: {words} words, {r['seconds']} s ({r['seconds'] * 1000 / words:.1f} s per 1,000)")
            print(
                "  ", json.dumps({k: r[k] for k in ("units", "sentences", "calls", "retries", "engines", "fallbacks")})
            )
            for f in r["failed"]:
                print("   FAILED", f["reason"], "|", f["sentence"][:100])
    finally:
        await engine.aclose()


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]), sys.argv[2], sys.argv[3:]))
