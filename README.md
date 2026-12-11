# translation-service

The operator's universal translation engine as a service: one `translate` operation that takes a whole document
(Markdown or plain text) and returns the assembled translation with a report, for any agent or harness on the
tailnet.

Design: [RFC-0018](https://github.com/chipi/agentic-ai-homelab/blob/main/docs/rfc/RFC-0018-translation-service.md).
The engine was chosen by the translation bake-off
([RFC-0017](https://github.com/chipi/agentic-ai-homelab/blob/main/docs/rfc/RFC-0017-translation-bakeoff-stage2.md)):
TranslateGemma 12B at FP8 on the DGX, behind the homelab's LiteLLM gateway (alias `translate`, which falls back to
`translate-cloud`, Qwen4-Max, when the DGX engine is down).

## Use it

| Caller | Endpoint |
|---|---|
| Claude Code and other MCP harnesses | `https://translate.tail6d0ed4.ts.net/mcp` (streamable HTTP; tools `translate`, `translation_result`, `detect_language`, `languages`) |
| Open WebUI (OpenAPI tool server) | `https://translate.tail6d0ed4.ts.net` (`/openapi.json`) |
| HTTP | `POST /v1/translate?wait=240` `{"text", "target", "source"?, "format": "markdown" \| "text"}`; `GET /v1/jobs/{job_id}?wait=240` |

```sh
claude mcp add --transport http translation https://translate.tail6d0ed4.ts.net/mcp
```

Languages are ISO 639-1 codes (`GET /v1/languages`). Leave `source` out and it is detected (lingua, over the
document's prose); `detect_language` / `POST /v1/detect` answers that alone.

## How it works

1. **Segment** by structure: fenced code, front matter, HTML lines and table rules stay as they are; headings, list
   items and quotes keep their markers; table cells are translated one by one; a paragraph, quote or list item
   hard-wrapped across lines is joined into one block.
2. **Units**: the document's sentences in order, packed up to 8 sentences or 1,500 characters (headings and cells go with
   their neighbours), each with the two source sentences before it as context. Markdown is sent as it is: tested on
   TranslateGemma, links and inline code survived in 17 of 18 sentences, placeholders did worse.
3. **Translate** the units 4 at a time through the gateway, as numbered lines.
4. **Check** each sentence (not empty, not cut short, every link target, URL and inline code span unchanged) and
   **retry**: without context, then sentence by sentence. A sentence that still fails keeps its last output (or its
   source) and is listed in the report, never dropped.
5. **Assemble** and **report**: units, calls, retries, failed sentences, which engine answered and how often the
   gateway fell back.

Measured 2026-12-11 on `tests/data/sample.md` (220 words, en to de, ja and sr): 3 calls, no retries, about 60 s per
1,000 words.

**Long documents**: a call waits up to 240 s (`TOOL_WAIT_SECONDS`, under the harnesses' tool timeouts). A document not
done by then answers `status: running` with a `job_id` and its progress (units done of units); `translation_result`
(or `GET /v1/jobs/{job_id}`) waits again. Jobs are kept in memory for an hour; a restart of the service loses the
running ones.

Not yet (RFC-0018 order): the glossary and the editor model that repairs failed units, term consistency checks,
transcripts, and the evaluation as the eval harness's goal 3.

## Develop

```sh
uv sync
uv run pytest -q && uv run ruff check . && uv run ruff format --check .
set -a; . ~/.config/translation-service/gateway.env; set +a
uv run python scripts/live_check.py tests/data/sample.md en de ja   # through the real gateway
```

`scripts/template_check.py` and `scripts/chat_vs_completions.py` are the checks behind the DGX's plain-chat template
(`vllm/`); they read the private translation-bakeoff checkout next to this one.

## Deploy (homelab mini)

`~/translation-service` is a checkout of this repo with `.env` (mode 600, `GATEWAY_KEY`, see `.env.example`);
`docker compose up -d --build`. The homelab's Caddy serves it as `translate.tail6d0ed4.ts.net` over `translation_ui`.

## Not in this repo

Keys, `.env` files and any publisher text. Evaluation data lives in the private translation-bakeoff project.
