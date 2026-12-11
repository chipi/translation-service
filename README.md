# translation-service

**Whole documents in, assembled translations out**: one `translate` tool for every agent and chat on the homelab's
tailnet, with Markdown kept intact, every sentence checked, and a report of exactly what happened.

[![ci](https://github.com/chipi/translation-service/actions/workflows/ci.yml/badge.svg)](https://github.com/chipi/translation-service/actions/workflows/ci.yml)
[![docs](https://github.com/chipi/translation-service/actions/workflows/docs.yml/badge.svg)](https://chipi.github.io/translation-service/)

**Docs:** [chipi.github.io/translation-service](https://chipi.github.io/translation-service/): user guide, reference,
architecture, PRD, ADRs, RFCs, and the bake-off that chose the engine.

---

## Why

Agents are bad at translating long documents through a translation model: they split text badly, lose formatting,
stitch pieces back wrong, and never notice a dropped sentence. MT engines are good at translating sentences and bad at
everything around them. This service does everything around them in code, and lets the engine do only what it is
good at.

```text
you:      "Translate docs/guide.md into German"
agent:    translate(text=<the whole file>, target="de")
service:  detect source -> split by structure -> 4 units in parallel on the DGX -> check every sentence
          -> retry / repair what fails -> reassemble -> translation + report
```

## What it does

- **Whole documents, one call.** Markdown or plain text; headings, lists, quotes, tables, code blocks, links, URLs and
  inline code come back where they were.
- **Nothing dropped silently.** Each sentence is checked (not empty, not cut short, links and code unchanged, glossary
  terms present). Failures are retried without context, then per sentence, then repaired by an editor model; whatever
  still fails is listed in the report.
- **Source detection.** Leave `source` out.
- **Glossaries, when you need them.** For a site or a book, pass `term -> translation` pairs; they go to the engine
  where used, are checked (inflection-tolerant, any script), and missed ones are repaired. For ad-hoc text, pass
  nothing.
- **Long documents** answer within 240 s or hand back a job to follow, so chat tool timeouts never lose work.
- **Always answers.** TranslateGemma 12B (FP8) on the DGX; when it is down the gateway falls back to Qwen4-Max, and the
  report says which engine answered.
- **Every harness.** MCP for Claude Code, opencode, Open WebUI and LibreChat; OpenAPI and plain HTTP for the rest.

## Quick start

```sh
claude mcp add --transport http --scope user translation https://translate.tail6d0ed4.ts.net/mcp
```

Then: *"translate this into Japanese"*. Or over HTTP (the answer below is abridged):

```sh
curl -s https://translate.tail6d0ed4.ts.net/v1/translate -H 'Content-Type: application/json' \
  -d '{"text": "# Hello\n\nThe launch window opens on Tuesday.", "target": "de",
       "glossary": [{"term": "launch window", "translation": "Startfenster"}]}' | jq
```

```json
{
  "status": "done",
  "translation": "# Hallo\n\nDas Startfenster öffnet sich am Dienstag.",
  "report": {"source": "en", "source_detected": true, "units": 1, "failed": [], "term_uses": 1, "term_misses": 0,
             "engines": {"http://100.69.49.126:8005/v1": 1}, "fallbacks": 0, "seconds": 2.1}
}
```

Open WebUI, LibreChat and opencode: [Getting started](https://chipi.github.io/translation-service/guide/getting-started/).
Every parameter and report field: [Reference](https://chipi.github.io/translation-service/guide/reference/).

## Measured

| | |
|---|---|
| Speed | about 60 s per 1,000 words on the DGX (4 units in parallel) |
| Chat fidelity | Open WebUI's Translate model returns the service's output unchanged, 4/4 documents (de, ja, sr, it) |
| Glossary | 8/8 terms carried on the test set (3/8 without the glossary) |
| Markdown | links and inline code survived raw in 17/18 test sentences; the checks flag a changed one for retry |
| Engine | TranslateGemma FP8 within the 0.0027 CometKiwi margin of bf16 on whole episodes, with 10.9 GiB less GPU memory |

## How it fits

```text
Claude Code / opencode / Open WebUI / LibreChat / HTTP
        |  MCP, OpenAPI, HTTP (tailnet only)
        v
Caddy  translate.tail6d0ed4.ts.net  ->  translation-service (this repo, on the homelab mini)
        |  translate, translate-editor  (one gateway key, three aliases, $5 budget)
        v
LiteLLM gateway  ->  DGX: TranslateGemma 12B FP8 (:8005), Qwen3-30B editor (:8003)
                 ->  fallback: Qwen4-Max (Alibaba token plan)
```

Design and decisions: [Architecture](https://chipi.github.io/translation-service/architecture/),
[ADRs](docs/adr/README.md), [RFC-0018](docs/rfc/RFC-0018-translation-service.md).

## Repository

| Path | What |
|---|---|
| `src/translation_service/` | the service: segmentation, units, engine, checks, glossary, editor, jobs, MCP and HTTP faces |
| `tests/` | unit tests with fake engines (no network) |
| `scripts/` | live checks against the real gateway, and the chat-template checks |
| `vllm/` | the engine's plain-chat template, mounted on the DGX by chipi/infra |
| `docs/` | the docs site: guide, architecture, PRD, ADRs, RFCs, history |
| `bakeoff/` | the bake-off's code and score summaries; its data is private ([why](docs/bakeoff.md#reproducing-it)) |

## Develop

```sh
make install       # uv: service, dev and docs dependencies
make ci            # lint, format check, tests, strict docs build
make docs-serve    # the site at http://127.0.0.1:8765
make live-check    # the sample document through the real gateway (needs GATEWAY_KEY)
make help          # everything else
```

Python 3.12, FastAPI, the MCP Python SDK, lingua, uv. Contributor and agent rules: [AGENTS.md](AGENTS.md).

## Deploy

On the homelab mini, in `~/translation-service` with its `.env` (`GATEWAY_KEY`): `make deploy`.
[Operations](https://chipi.github.io/translation-service/guide/operations/) covers rollback and observability.

## Not in this repo

Keys and `.env` files; podcast text (the bake-off's datasets and runs stay in the private `chipi/translation-bakeoff`);
the gateway and UI configuration (agentic-ai-homelab); the engine's container (chipi/infra).
