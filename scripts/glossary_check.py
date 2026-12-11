# usage: set -a; . ~/.config/translation-service/gateway.env; set +a
#        uv run python scripts/glossary_check.py [document.md target]
"""Live checks of the glossary path through the real gateway (engine and editor):
1. eight invented sentences whose glossary choice differs from the engine's usual one, translated with the glossary:
   how many carry the glossary term, and how many the editor had to repair;
2. optionally a document with consistency on: what the editor fixed, and the time it took."""

import asyncio
import os
import sys
import time
from pathlib import Path

from translation_service import glossary as gl
from translation_service.editor import Editor
from translation_service.engine import Engine
from translation_service.service import Translator

BASE = os.environ.get("GATEWAY_BASE", "https://litellm.tail6d0ed4.ts.net/v1")
CASES = [
    ("de", "The orbit of the probe changed after the burn.", "orbit", "Orbit"),
    ("de", "Each orbit takes about ninety minutes, so the crew sees many sunsets.", "orbit", "Orbit"),
    ("de", "The launch window opens on Tuesday and closes a week later.", "launch window", "Startfenster"),
    ("de", "We used a gravity assist at Venus to save fuel.", "gravity assist", "Swing-by"),
    ("it", "The spacecraft entered a parking orbit before the transfer burn.", "parking orbit", "orbita di parcheggio"),
    ("it", "Engineers call this manoeuvre a gravity assist.", "gravity assist", "fionda gravitazionale"),
    ("fr", "The probe reached the Lagrange point after six months.", "Lagrange point", "point de Lagrange"),
    ("fr", "A gravity assist from Jupiter sent the probe outward.", "gravity assist", "assistance gravitationnelle"),
]


async def main() -> None:
    key = os.environ["GATEWAY_KEY"]
    engine, editor = Engine(BASE, key), Editor(BASE, key)
    t = Translator(engine, editor=editor)
    try:
        ok = repaired = 0
        for target, sentence, term, want in CASES:
            entry = gl.Entry(term, want)
            out, r = await t.translate(sentence + "\n", target, "en", "text", glossary=[entry])
            hit = gl.rendered(entry, out)
            ok += hit
            repaired += r.repaired
            print(f"{'OK ' if hit else '-- '}{target} repairs {r.repairs}/{r.repaired} | {out.strip()}")
        print(f"\nglossary term carried: {ok}/{len(CASES)}; editor repairs that passed: {repaired}")
        if len(sys.argv) > 2:
            doc, target = Path(sys.argv[1]).read_text(), sys.argv[2]
            for consistency in (False, True):
                started = time.monotonic()
                out, r = await t.translate(doc, target, None, "markdown", consistency=consistency)
                print(
                    f"\nconsistency={consistency}: {time.monotonic() - started:.1f} s, calls {r.calls}, "
                    f"term uses {r.term_uses}, misses {r.term_misses}, repairs {r.repairs}/{r.repaired}"
                )
                for e in r.glossary:
                    print(f"   {e.term} -> {e.translation}")
                Path(sys.argv[1]).with_suffix(f".{target}.consistency-{consistency}.md").write_text(out)
    finally:
        await engine.aclose()
        await editor.aclose()


asyncio.run(main())
