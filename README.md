# translation-service

The operator's universal translation engine as a service: one `translate` operation that takes a whole document
(text, Markdown or a transcript) and returns the assembled translation with a report, for any agent or harness on the
tailnet.

Design: [RFC-0018](https://github.com/chipi/agentic-ai-homelab/blob/main/docs/rfc/RFC-0018-translation-service.md).
The engine was chosen by the translation bake-off
([RFC-0017](https://github.com/chipi/agentic-ai-homelab/blob/main/docs/rfc/RFC-0017-translation-bakeoff-stage2.md)):
TranslateGemma 12B at FP8 on the DGX, behind the homelab's LiteLLM gateway.

Status: started 2026-12-11; nothing runs yet.

## How it works (planned)

1. Segment the document by structure (Markdown blocks, transcript turns, sentences inside long blocks), protecting
   links, numbers, inline code and placeholders.
2. Decide a glossary once per document with an instruction-following "editor" model.
3. Translate units in parallel through the gateway, each with its glossary entries and source context.
4. Reassemble, check consistency (names and terms, numbers, Markdown, line counts), repair failures with the editor,
   and report what was done.

## Faces

- MCP (streamable HTTP over the tailnet): a typed `translate` tool for Claude Code and other harnesses.
- OpenAPI: Open WebUI tools.
- Plain HTTP: the podcast pipeline, last.

## Not in this repo

Keys, `.env` files and any publisher text. Evaluation data lives in the private translation-bakeoff project.
