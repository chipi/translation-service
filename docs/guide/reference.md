# Reference

## MCP tools

Endpoint: `https://translate.tail6d0ed4.ts.net/mcp` (streamable HTTP, stateless, JSON responses).

### `translate`

| Parameter | Type | Default | Meaning |
|---|---|---|---|
| `text` | string | required | the whole document |
| `target` | string | required | ISO 639-1 code of the target language |
| `source` | string | detected | ISO 639-1 code of the source language |
| `format` | `"markdown"` \| `"text"` | `"markdown"` | how the document is split and put back |
| `glossary` | list of entries | none | terms with one fixed translation ([usage](usage.md#glossary-when-terms-must-not-drift)) |

A glossary entry: `{"term": str, "translation": str, "variants": [str]}`; `variants` is optional. An entry without a
term or a translation is refused with an error before anything is translated.

Returns the [job answer](#the-job-answer).

### `translation_result`

| Parameter | Type | Meaning |
|---|---|---|
| `job_id` | string | the id from a `translate` answer |

Waits up to 240 s more and returns the [job answer](#the-job-answer). An unknown or expired id is an error.

### `detect_language`

| Parameter | Type | Default |
|---|---|---|
| `text` | string | required |
| `format` | `"markdown"` \| `"text"` | `"markdown"` |

Returns `{"language": "it" | null, "confidence": 0.0-1.0}`.

### `languages`

Returns the supported codes and names: `{"ar": "Arabic", ..., "zh": "Chinese"}` (39 languages).

## HTTP

| Method and path | Body / query | Answer |
|---|---|---|
| `POST /v1/translate?wait=240` | `{"text", "target", "source"?, "format"?, "glossary"?}` | the job answer |
| `GET /v1/jobs/{job_id}?wait=240` | | the job answer; 404 for an unknown id |
| `POST /v1/detect` | `{"text", "format"?}` | `{"language", "confidence"}` |
| `GET /v1/languages` | | codes and names |
| `GET /health` | | `{"status": "ok"}` |
| `GET /openapi.json`, `GET /docs` | | the OpenAPI description and its interactive page |

Errors: **422** for an unsupported language code, a glossary entry missing a field, or a source that cannot be
detected; **404** for an unknown job.

## The job answer

Done:

```json
{"job_id": "…", "status": "done", "translation": "…", "report": { … }}
```

Still running after the wait:

```json
{"job_id": "…", "status": "running", "units_done": 12, "units": 31, "seconds": 240.1,
 "next": "call translation_result with this job_id to keep waiting"}
```

## The report

| Field | Meaning |
|---|---|
| `source` | the source language used |
| `source_detected`, `source_confidence` | whether it was detected, and how sure the detector was |
| `units`, `sentences` | how the document was cut: units are what the engine receives (up to 8 sentences or 1,500 characters) |
| `units_done` | units finished (equals `units` when done) |
| `calls`, `retries` | engine calls made; retries without context or per sentence |
| `failed` | sentences that did not pass: `{"block", "sentence" (first 200 characters), "reason"}`. Reasons: `empty output`, `truncated`, `link changed`, `URL changed`, `inline code changed`, `no answer`, `term missing: <term> -> <translation>` |
| `engines` | the engine endpoint that answered, with a count of calls |
| `fallbacks` | how many calls the gateway sent to the cloud fallback |
| `glossary` | the entries used: `{"term", "translation", "variants", "origin"}` |
| `term_uses`, `term_misses` | glossary terms met in the source, and those not rendered as given |
| `repairs`, `repaired` | sentences sent to the editor, and repairs that passed every check |
| `seconds` | wall time for the translation |

## The checks

Each translated sentence must pass all of these, or it is retried (without context, then alone), then sent to the
editor, then reported:

- not empty;
- not cut short: at least a quarter of the source's length (a tenth for Japanese, Korean and Chinese);
- every Markdown link target, bare URL and inline code span unchanged;
- every glossary term the sentence uses rendered as given (or as a variant).

A terminal `.` or `。` that the engine added where the source had none (a heading, a table cell) is removed.

## Configuration

Environment of the service (the deployment's `docker-compose.yml` and `.env`):

| Variable | Default | Meaning |
|---|---|---|
| `GATEWAY_BASE` | `http://127.0.0.1:4001/v1` | the LiteLLM gateway (in compose: `http://litellm:4000/v1`) |
| `GATEWAY_KEY` | | the service's gateway key (in `.env`, never in git) |
| `TRANSLATE_MODEL` | `translate` | the engine's gateway alias |
| `EDITOR_MODEL` | `translate-editor` | the editor's alias; empty turns the editor off (no repairs) |
| `CONCURRENCY` | `4` | units sent in parallel |
| `TOOL_WAIT_SECONDS` | `240` | how long a call waits before answering `running` |
| `MCP_ALLOWED_HOSTS` | | host names the MCP endpoint accepts (DNS-rebinding protection); empty turns the check off |

## The gateway aliases

Defined in agentic-ai-homelab `infra/litellm/config.yaml`; the service's key reaches these three only.

| Alias | Serves | Falls back to |
|---|---|---|
| `translate` | TranslateGemma 12B FP8, the DGX's `vllm-translate` (`:8005`), 300 s timeout | `translate-cloud` |
| `translate-editor` | Qwen3-30B-A3B on the DGX's prod-vllm (`:8003`), 120 s timeout | `translate-cloud` |
| `translate-cloud` | Qwen4-Max on the Alibaba token plan (flat) | |
