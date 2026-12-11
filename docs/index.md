# translation-service

Whole documents in, assembled translations out, for every agent and chat on the homelab's tailnet.

Send a Markdown or plain-text document and a target language. The service detects the source, splits the document by
its structure, translates it in parallel on a dedicated MT engine, checks every sentence, retries or repairs what
fails, puts the document back together, and tells you exactly what happened.

<div class="grid cards" markdown>

- **[Getting started](guide/getting-started.md)**: connect Claude Code, opencode, Open WebUI, LibreChat or plain HTTP
  in one step.
- **[Usage](guide/usage.md)**: ad-hoc text, Markdown, glossaries for sites and books, long documents, the report.
- **[Reference](guide/reference.md)**: every tool, endpoint, parameter, report field and setting.
- **[Operations](guide/operations.md)**: where it runs, deploy, verify, roll back, observe.
- **[Architecture](architecture.md)**: the pieces and why they are built this way.
- **[The bake-off](bakeoff.md)**: how the engine was chosen, and how to reproduce it.

</div>

## At a glance

| | |
|---|---|
| Endpoint | `https://translate.tail6d0ed4.ts.net` (MCP at `/mcp`, OpenAPI, HTTP) |
| Engine | TranslateGemma 12B FP8 on the DGX; Qwen4-Max in the cloud when the DGX is down |
| Languages | 39, ISO 639-1 |
| Formats | Markdown, plain text |
| Speed | about 60 s per 1,000 words |
| Cost | $0 on the DGX; the fallback runs on a flat plan |

## Design records

[Product (PRD)](prd/PRD-0001-translation-service.md) · [Decisions (ADR)](adr/README.md) ·
[Proposals (RFC)](rfc/README.md) · [History](history/README.md)
