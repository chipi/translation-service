"""The translation bake-off's adapter (agentic-ai-homelab RFC-0016): an arm translates one unit into English, and the
pipeline's own rules check it.

call_system(text, params): `text` is the item's JSON `{"lang", "sentences": [...], "context"?: [...]}`. The unit is
sent as the pipeline sends it (rules.numbered_source; a lone sentence plain). `params["kind"]` picks the route:
- "translategemma": TranslateGemma's own prompt (prompts/translategemma_v1.txt, copied from podcast_scraper's store)
  rendered here and posted to the dev LiteLLM's /v1/translate/v1/completions pass-through, as production does;
- "chat": an OpenAI chat completion through the dev LiteLLM alias `params["model"]`, with prompts/chat_v1.txt;
- "deepl": DeepL's /v2/translate (key in ~/.config/translation-bakeoff/deepl.key), one request per unit, the
  numbered lines sent as they are.
- "candidate": a DGX candidate in the 2026-12-11 window, through an ssh tunnel, with its model card's prompt
  (prompts/milmmt_v1.txt, prompts/lmt_v1.txt).

score(output, reference): the hard rules (rules.check_unit) on every item; with a reference (FLORES), chrF of the
English against it. COMET, MetricX and the judge are scored later over the runs' outputs, not here.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

from evaluation_harness.adapter import Result

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import rules  # noqa: E402

DEV_BASE = "https://litellm.tail6d0ed4.ts.net/v1"
TRANSLATE_BASE = "https://litellm.tail6d0ed4.ts.net/v1/translate/v1"
DEEPL_KEY = Path.home() / ".config" / "translation-bakeoff" / "deepl.key"
CANDIDATE_BASE = "http://127.0.0.1:8007/v1"
CANDIDATE_KEY = Path.home() / ".config" / "translation-bakeoff" / "candidate.key"
NAMES = {"es": "Spanish", "it": "Italian", "pt": "Portuguese", "de": "German", "fr": "French", "en": "English"}

PRIMARY_METRIC = "rules_pass"
METRIC_DIRECTIONS = {"failed_rule": "lower", "line_mismatch": "lower", "metricx_qe": "lower"}
METRIC_KINDS = {"rules_pass": "quality", "chrf": "quality", "english": "quality", "failed_rule": "descriptive",
                "line_mismatch": "descriptive", "out_chars": "descriptive", "kiwi": "quality", "comet": "quality",
                "metricx_qe": "descriptive"}
METRIC_DESCRIPTIONS = {
    "rules_pass": "1 when the output passes the pipeline's own checks: aligned numbered lines and no commentary, "
                  "option list, empty or truncated line (podcast_scraper 66fab515 reject_translation_output)",
    "failed_rule": "1 when any of those checks failed",
    "line_mismatch": "1 when a numbered unit came back with the wrong number of lines",
    "chrf": "chrF (sacrebleu, default settings) of the English against the human reference, 0-100; FLORES only",
    "out_chars": "length of the output in characters",
    "kiwi": "CometKiwi (Unbabel/wmt22-cometkiwi-da), reference-free, per line then the unit's mean, 0-1; computed by "
            "scripts/comet_score.py and looked up (scripts/score_cache.py)",
    "comet": "COMET (Unbabel/wmt22-comet-da) against the human reference, per line then the unit's mean; reference sets only",
    "metricx_qe": "MetricX-24 hybrid-large QE, 0-25, lower is better; descriptive only (TranslateGemma's RL reward, RFC-0017)",
    "english": "1 when lingua (English and the five source languages only) reads the English lines as English; not scored "
               "under 4 words. A guard, not a verdict: English dense with source-language names can read as the source "
               "(2026-12-10, a Portuguese unit), so every 0 is read by hand",
}


def _env() -> dict[str, str]:
    env = dict(os.environ)
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    return env


def _prompt(name: str) -> str:
    return (ROOT / "prompts" / name).read_text()


def unit_text(item: dict) -> str:
    sentences, context = item["sentences"], item.get("context") or []
    return sentences[0].strip() if rules.is_plain(sentences, context) else rules.numbered_source(sentences, context)


def render_translategemma(item: dict) -> str:
    """TranslateGemma's prompt, as podcast_scraper's build_prompt renders it, plus the generation cue."""
    lang = item["lang"]
    body = _prompt("translategemma_v1.txt").format(source_name=NAMES[lang], source_code=lang, target_name="English",
                                                    target_code="en", text=unit_text(item).strip())
    return body.rstrip() + "\n"  # render_prompt strips trailing whitespace; the provider re-adds the one cue newline


def _translategemma(item: dict, params: dict) -> tuple[str, dict]:
    from openai import OpenAI  # noqa: PLC0415

    if params.get("served") == "candidate":  # the same model and prompt served in a bake-off window (TG FP8)
        client = OpenAI(base_url=CANDIDATE_BASE, api_key=_candidate_key(), max_retries=0, timeout=900)
    else:
        client = OpenAI(base_url=TRANSLATE_BASE, api_key="EMPTY", max_retries=0, timeout=900)
    resp = client.completions.create(model=params["model"], prompt=render_translategemma(item), temperature=0,
                                     max_tokens=params.get("max_tokens", 2048), stop=["<end_of_turn>"])
    c = resp.choices[0]
    return c.text, {"finish_reason": c.finish_reason, "usage": resp.usage.model_dump() if resp.usage else None}


def _chat(item: dict, params: dict) -> tuple[str, dict]:
    from openai import OpenAI  # noqa: PLC0415

    env = _env()
    client = OpenAI(base_url=DEV_BASE, api_key=env["LITELLM_API_KEY"], max_retries=0, timeout=900)
    numbered = not rules.is_plain(item["sentences"], item.get("context"))
    user = _prompt("chat_v1.txt").format(source_name=NAMES[item["lang"]], numbered=(
        "Each line is numbered. Return exactly the same number of lines, each with its number, in the same order."
        if numbered else "Return one line."), text=unit_text(item))
    kw = {k: params[k] for k in ("temperature", "max_tokens", "extra_body") if k in params}
    resp = client.chat.completions.create(model=params["model"], messages=[{"role": "user", "content": user}], **kw)
    c = resp.choices[0]
    return (c.message.content or ""), {"finish_reason": c.finish_reason,
                                       "usage": resp.usage.model_dump() if resp.usage else None}


def _deepl(item: dict, params: dict) -> tuple[str, dict]:
    import urllib.request  # noqa: PLC0415

    key = DEEPL_KEY.read_text().strip()
    host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
    body = json.dumps({"text": [unit_text(item)], "source_lang": item["lang"].upper(), "target_lang": "EN-US",
                       "preserve_formatting": True, "split_sentences": "nonewlines"}).encode()
    req = urllib.request.Request(f"https://{host}/v2/translate", data=body, method="POST", headers={
        "Authorization": f"DeepL-Auth-Key {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.load(r)["translations"][0]["text"]
    return out, {"finish_reason": "stop", "billed_characters": len(unit_text(item))}




def _candidate_key() -> str:
    """The window's key, from infra (2026-12-11): env BAKEOFF_API_KEY or ~/.config/translation-bakeoff/candidate.key."""
    return os.environ.get("BAKEOFF_API_KEY") or CANDIDATE_KEY.read_text().strip()


def _candidate(item: dict, params: dict) -> tuple[str, dict]:
    """A DGX candidate (RFC-0017 §3) on CANDIDATE_BASE, an ssh tunnel to the DGX's 127.0.0.1:8007, with its model
    card's own prompt and the unit as the pipeline sends it. `params["api"]`: "completions" sends the prompt raw
    (MiLMMT's card: no chat template), "chat" as the user turn (LMT's card: the chat template). Greedy at 0."""
    from openai import OpenAI  # noqa: PLC0415

    client = OpenAI(base_url=CANDIDATE_BASE, api_key=_candidate_key(), max_retries=0, timeout=900)
    prompt = _prompt(params["prompt"]).format(source_name=NAMES[item["lang"]], text=unit_text(item).strip())
    kw = {"model": params["model"], "temperature": 0, "max_tokens": params.get("max_tokens", 2048)}
    if params.get("per_sentence"):
        # A sentence-level model (LMT-60 merges numbered lines into one paragraph): one request per sentence, the
        # English rebuilt in the pipeline's numbered format. Each sentence is translated without its neighbours.
        outs, usage = [], {"prompt_tokens": 0, "completion_tokens": 0}
        for s in item["sentences"]:
            one = _prompt(params["prompt"]).format(source_name=NAMES[item["lang"]], text=s.strip())
            resp = client.chat.completions.create(messages=[{"role": "user", "content": one}], **kw)
            outs.append(" ".join((resp.choices[0].message.content or "").split()))
            if resp.usage:
                usage = {k: usage[k] + getattr(resp.usage, k) for k in usage}
        out = outs[0] if len(outs) == 1 else "\n".join(f"{i}. {t}" for i, t in enumerate(outs, 1))
        return out, {"finish_reason": resp.choices[0].finish_reason, "usage": usage}
    if params["api"] == "completions":
        resp = client.completions.create(prompt=prompt, **kw)
        c = resp.choices[0]
        out = c.text
    else:
        resp = client.chat.completions.create(messages=[{"role": "user", "content": prompt}], **kw)
        c = resp.choices[0]
        out = c.message.content or ""
    return out.strip(), {"finish_reason": c.finish_reason, "usage": resp.usage.model_dump() if resp.usage else None}


def _ledger(item: dict, params: dict) -> tuple[str, dict]:
    """Production's own translation of the unit, from the pipeline's ledger (tr_episodes_whole_v1 carries it as
    `prod_english`), in the numbered form the pipeline sends: the baseline arm of a whole-document set, no call made."""
    english = [e.strip() for e in item["prod_english"]]
    if rules.is_plain(item["sentences"], item.get("context")):
        return english[0], {"finish_reason": "ledger"}
    return "\n".join(f"{i}. {e}" for i, e in enumerate(english, 1)), {"finish_reason": "ledger"}


ROUTES = {"translategemma": _translategemma, "chat": _chat, "deepl": _deepl, "candidate": _candidate,
          "ledger": _ledger}


def call_system(text: str, params: dict) -> Result:
    item = json.loads(text)
    t0 = time.monotonic()
    out, meta = ROUTES[params["kind"]](item, params)
    latency = (time.monotonic() - t0) * 1000
    usage = meta.get("usage") or {}
    return Result(output=out, tokens_in=usage.get("prompt_tokens"), tokens_out=usage.get("completion_tokens"),
                  cost_usd=0.0 if params.get("zero_cost") else None, latency_ms=latency,
                  extra={"out_chars": float(len(out))}, meta={**meta, "item_lang": item["lang"]})


_DETECTOR = None


def _detector():
    """lingua, limited to English and the five source languages: the question is only whether the output is still in
    the source language, and a closed set is both faster and more accurate than all 75."""
    global _DETECTOR  # noqa: PLW0603
    if _DETECTOR is None:
        from lingua import Language, LanguageDetectorBuilder  # noqa: PLC0415

        _DETECTOR = LanguageDetectorBuilder.from_languages(
            Language.ENGLISH, Language.SPANISH, Language.ITALIAN, Language.PORTUGUESE, Language.GERMAN,
            Language.FRENCH).build()
    return _DETECTOR


def score(output: str, reference: str | None, item_text: str | None = None) -> dict[str, float]:
    """The harness hands the item's text as the third argument (score_wants_source): the hard rules need its
    sentences. The reference, where there is one, is `{"english"}`."""
    ref = json.loads(reference) if reference else {}
    item = json.loads(item_text) if item_text else {}
    sentences = item.get("sentences")
    m: dict[str, float] = {"out_chars": float(len(output))}
    english = [output.strip()]
    if sentences:
        chk = rules.check_unit(sentences, item.get("context"), output)
        english = chk["english"]
        m["rules_pass"] = float(chk["failure"] is None)
        m["failed_rule"] = float(chk["failure"] is not None)
        m["line_mismatch"] = float(not chk["aligned"])
    text = " ".join(english).strip()
    if len(text.split()) >= 4:  # "TCU Minutes." is too short to call (2026-12-10: both arms flagged it)
        m["english"] = float(_detector().detect_language_of(text).iso_code_639_1.name.lower() == "en")
    if ref.get("english"):
        import sacrebleu  # noqa: PLC0415

        lines = ref.get("lines")
        if lines and len(lines) == len(english):  # per aligned line, then the unit's mean (RFC-0017 §1)
            m["chrf"] = sum(sacrebleu.sentence_chrf(h, [r]).score for h, r in zip(english, lines)) / len(lines)
        else:  # single-sentence sets, or a misaligned unit: the joined text against the joined reference
            m["chrf"] = sacrebleu.sentence_chrf(" ".join(english), [ref["english"]]).score
    if item_text is not None:
        m.update(_model_scores().get(_cache_key(item_text, output), {}))
    return m


_MODEL_SCORES = None
# The cache's sha256, pinned here so the scorer's identity (the harness fingerprints this file) changes with it: a
# rebuilt cache is a new scorer, never the same scorer giving other rows. scripts/score_cache.py rewrites the line.
SCORE_CACHE_SHA256 = "8fa37f44a141a4cd53d2d7208884b976986f689ed847e3bbdeef50a8148da256"


def _cache_key(item_text: str, output: str) -> str:
    import hashlib  # noqa: PLC0415

    return hashlib.sha256(f"{item_text}\0{output}".encode()).hexdigest()


def _model_scores() -> dict[str, dict[str, float]]:
    """CometKiwi, COMET and MetricX QE computed outside the harness (scripts/comet_score.py, the MetricX venv) and
    gathered by scripts/score_cache.py; looked up here so `evh rescore` records them without loading a model."""
    global _MODEL_SCORES
    if _MODEL_SCORES is None:
        p = ROOT / "data" / "score_cache.jsonl"
        if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() != SCORE_CACHE_SHA256:
            raise RuntimeError("data/score_cache.jsonl is not the cache this adapter pins: run scripts/score_cache.py")
        rows = [json.loads(line) for line in p.open()] if p.exists() else []
        _MODEL_SCORES = {r.pop("sha256"): r for r in rows}
    return _MODEL_SCORES
