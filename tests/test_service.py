import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from translation_service import app as app_module
from translation_service import checks
from translation_service.engine import Answer, parse_numbered
from translation_service.segment import parse
from translation_service.service import Translator
from translation_service.units import make_units, sentences

DOC = """---
title: Orbit
---
# The orbit of Mars

Mars takes 687 days to go around the Sun. Its orbit is more eccentric than Earth's.

- See the [NASA chart](https://nasa.example/mars.png) for details.
- Run `orbit --planet mars` to plot it.

| Planet | Period |
|---|---|
| Mars | 687 days |

```python
print("not translated")
```
"""


class FakeEngine:
    """Prefixes every line with the target code, keeping numbering, links and code: a translation that passes."""

    def __init__(self, misalign_context: bool = False, drop_link: bool = False):
        self.calls: list[str] = []
        self.misalign_context = misalign_context
        self.drop_link = drop_link

    async def translate(self, text: str, source: str, target: str) -> Answer:
        self.calls.append(text)
        lines = parse_numbered(text) if "\n" in text or text[:3].rstrip(".").isdigit() else None
        if lines is None:
            out = self._one(text, target)
        else:
            if self.misalign_context and len(lines) > 2:
                lines = lines[1:]
            out = "\n".join(f"{i}. {self._one(t, target)}" for i, t in enumerate(lines, 1))
        return Answer(out, "http://dgx:8005/v1", 0)

    async def aclose(self) -> None:
        pass

    def _one(self, t: str, target: str) -> str:
        if self.drop_link:
            t = t.replace("](https://nasa.example/mars.png)", "]")
        return f"[{target}] {t}"


def run(translator, *args, **kw):
    return asyncio.run(translator.translate(*args, **kw))


def test_markdown_round_trip_is_exact_without_translation():
    doc = parse(DOC, "markdown")
    assert doc.assemble() == DOC


def test_markdown_keeps_code_front_matter_and_markers():
    doc = parse(DOC, "markdown")
    texts = [p.text for p in doc.blocks()]
    assert "The orbit of Mars" in texts
    assert "Planet" in texts and "Mars" in texts and "687 days" in texts
    assert not any("print" in t or "title" in t for t in texts)
    heading = next(p for p in doc.blocks() if p.text == "The orbit of Mars")
    assert heading.prefix == "# "


def test_soft_line_breaks_join_into_one_paragraph():
    doc = parse("One sentence\nbroken in two lines.\n", "markdown")
    assert [p.text for p in doc.blocks()] == ["One sentence broken in two lines."]


def test_wrapped_quotes_and_list_items_join():
    md = "> Found by maths: Galle saw it\n> within a degree.\n\n- A long item\n  that wraps.\n- Next.\n"
    assert [p.text for p in parse(md, "markdown").blocks()] == [
        "Found by maths: Galle saw it within a degree.",
        "A long item that wraps.",
        "Next.",
    ]


def test_heading_and_cell_lose_an_added_full_stop():
    assert checks.tidy("The orbit of Mars", "Die Umlaufbahn des Mars.") == "Die Umlaufbahn des Mars"
    assert checks.tidy("惑星", "惑星。") == "惑星"
    assert checks.tidy("It ends here.", "Es endet hier.") == "Es endet hier."


def test_sentences_and_units_carry_context():
    assert sentences("It is late. Dr Who said “Go!” Then 3 more came.") == [
        "It is late.",
        "Dr Who said “Go!”",
        "Then 3 more came.",
    ]
    a = " ".join(f"A {i}." for i in range(6))
    b = " ".join(f"B {i}." for i in range(4))
    units = make_units(parse(f"# Title\n\n{a}\n\n{b}\n", "markdown").blocks())
    assert [u.sentences for u in units] == [["Title", *sentences(a), "B 0."], ["B 1.", "B 2.", "B 3."]]
    assert units[0].blocks == [0] + [1] * 6 + [2] and units[1].blocks == [2, 2, 2]
    assert units[1].context == ["A 5.", "B 0."]


def test_translates_everything_and_reports():
    out, report = run(Translator(FakeEngine()), DOC, "de", "en")
    assert "# [de] The orbit of Mars" in out
    assert "[de] Mars takes 687 days to go around the Sun. [de] Its orbit" in out
    assert "| [de] Mars | [de] 687 days |" in out
    assert 'print("not translated")' in out and "title: Orbit" in out
    assert "(https://nasa.example/mars.png)" in out and "`orbit --planet mars`" in out
    assert report.failed == [] and report.retries == 0
    assert report.engines == {"http://dgx:8005/v1": report.calls}


def test_misaligned_context_is_retried_without_it():
    out, report = run(Translator(FakeEngine(misalign_context=True)), "A one. A two.\n\nB one. B two.\n", "de", "en")
    assert out == "[de] A one. [de] A two.\n\n[de] B one. [de] B two.\n"
    assert report.retries >= 1 and report.failed == []


def test_a_sentence_that_keeps_failing_is_kept_and_reported():
    out, report = run(
        Translator(FakeEngine(drop_link=True)), "See the [chart](https://nasa.example/mars.png).\n", "de", "en"
    )
    assert out.startswith("[de] See the [chart]")
    assert report.failed and report.failed[0]["reason"] == "link changed"


def test_same_language_and_unknown_language():
    out, report = run(Translator(FakeEngine()), "Hello there.\n", "en", "en")
    assert out == "Hello there.\n" and report.calls == 0
    with pytest.raises(ValueError):
        run(Translator(FakeEngine()), "Hello.\n", "xx", "en")


def test_checks():
    assert checks.problem("Run `ls` now.", "Führe jetzt aus.", "de") == "inline code changed"
    assert checks.problem("A long sentence that says a lot.", "Ein.", "de") == "truncated"
    assert checks.problem("A long sentence that says a lot.", "長い文。", "ja") is None
    assert checks.problem("Go to https://x.example/a now.", "Geh zu https://x.example/b jetzt.", "de") == "URL changed"


@pytest.fixture(scope="module")
def client():
    # One client for the module: the MCP session manager runs once per process.
    real = app_module.translator.engine
    app_module.translator.engine = FakeEngine()
    with TestClient(app_module.app) as c:
        yield c
    app_module.translator.engine = real


def test_http_faces(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/v1/languages").json()["de"] == "German"
    r = client.post("/v1/translate", json={"text": "Hello there.", "target": "de", "source": "en"})
    assert r.status_code == 200 and r.json()["translation"] == "[de] Hello there."
    assert client.post("/v1/translate", json={"text": "Hi.", "target": "xx", "source": "en"}).status_code == 422
    assert "/v1/translate" in client.get("/openapi.json").json()["paths"]


def test_mcp_face(client):
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": "2025-06-18",
    }
    r = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200, r.text
    assert {t["name"] for t in r.json()["result"]["tools"]} == {
        "translate",
        "translation_result",
        "detect_language",
        "languages",
    }
    r = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "translate", "arguments": {"text": "Hello there.", "target": "fr", "source": "en"}},
        },
    )
    result = r.json()["result"]
    payload = result.get("structuredContent") or json.loads(result["content"][0]["text"])
    assert payload["translation"] == "[fr] Hello there."


def test_detects_the_source_language():
    from translation_service.detect import detect

    assert detect("Die Nächte in der Wüste sind kalt, und der Weg ist weit. Nimm warme Kleidung mit.")[0] == "de"
    assert detect("Le notti nel deserto sono fredde e la strada è lunga. Porta vestiti caldi.")[0] == "it"
    assert detect("砂漠の夜は寒く、道は長い。暖かい服を持っていこう。")[0] == "ja"
    assert detect("Ноћи у пустињи су хладне, а пут је дуг. Понеси топлу одећу.")[0] == "sr"
    assert detect("```\nprint(1)\n```\n") == (None, 0.0)


def test_translate_without_source_detects_it():
    out, report = run(Translator(FakeEngine()), "Die Nächte in der Wüste sind kalt. Nimm warme Kleidung mit.\n", "en")
    assert out.startswith("[en] Die Nächte")
    assert report.source == "de" and report.source_detected


class SlowEngine(FakeEngine):
    async def translate(self, text: str, source: str, target: str) -> Answer:
        await asyncio.sleep(0.3)
        return await super().translate(text, source, target)


def test_long_translation_answers_running_then_done(client):
    app_module.translator.engine = SlowEngine()
    try:
        r = client.post("/v1/translate?wait=0.05", json={"text": "Hello there.", "target": "de", "source": "en"})
        assert r.status_code == 200 and r.json()["status"] == "running", r.text
        job = r.json()["job_id"]
        r = client.get(f"/v1/jobs/{job}?wait=5")
        assert r.json()["status"] == "done" and r.json()["translation"] == "[de] Hello there."
        assert client.get("/v1/jobs/nope?wait=0").status_code == 404
        assert client.post("/v1/translate", json={"text": "Hi.", "target": "xx"}).status_code == 422
    finally:
        app_module.translator.engine = FakeEngine()
