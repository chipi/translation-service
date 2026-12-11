# PRD-0001 — The translation service

**Status:** Live, in progress (first slice 2026-12-11). **Owner:** the operator. **Design:**
[RFC-0018](../rfc/RFC-0018-translation-service.md). **Engine:** chosen by [RFC-0016](../rfc/RFC-0016-translation-engine-bakeoff.md)
and [RFC-0017](../rfc/RFC-0017-translation-bakeoff-stage2.md).

## Problem

Translation is needed in several places: the podcast pipeline (episodes into English), Orrery (English into 13
languages), the chat (Open WebUI, LibreChat) and coding agents (Claude Code, opencode). Each would otherwise split
documents, call an engine in its own prompt format, stitch the pieces back and check nothing. Translated piece by
piece, a document reads like a Frankenstein: the same name rendered three ways, a link broken, a sentence dropped.

## Users

| User | Needs |
|---|---|
| The operator, in a chat | "translate this" and the whole translation back, verbatim, in one step |
| Coding agents | a typed tool: a file in, a file out, Markdown intact |
| Agents working on a site or a book (Orrery) | the same plus the site's glossary honoured |
| The podcast pipeline | units into English, no cloud fallback (later) |

## Requirements

1. **One operation for whole documents.** The caller passes the whole text and a target; the service splits,
   translates and reassembles. *Live.*
2. **Structure kept.** Markdown headings, lists, quotes, tables, code, links, URLs and inline code come back intact or
   the sentence is reported. *Live.*
3. **No silent failure.** Every sentence that fails a check is retried, repaired or listed in the report; none is
   dropped. *Live.*
4. **The source language is optional.** Detected when left out. *Live.*
5. **Long documents work from chat harnesses** whose tool calls time out. *Live (jobs); not yet seen in a chat on a
   document longer than 240 s.*
6. **Glossary, optional.** Callers working on a finite body of text pass terms that must always read the same; ad-hoc
   callers pass nothing. *Live.*
7. **Always answers.** When the DGX engine is down, a cloud model answers and the report says so. *Live; the fallback
   has not yet been seen firing in production.*
8. **Every harness.** Claude Code, opencode, Open WebUI, LibreChat and plain HTTP. *Live.*
9. **Consistency without a glossary.** Names and recurring terms in a long document read the same throughout.
   *Not yet: the first attempt (the editor fixing forms up front) made German worse; next is checking after
   translation.*
10. **Transcripts** (speaker turns) as a format. *Not yet.*

## Success measures

- The chat's Translate model returns the service's translation unchanged: measured 4/4 (German 1518/1518 characters,
  Japanese 769/769, Serbian 1380/1380, Italian 1443/1443), 2026-12-11.
- Glossary terms carried: 8/8 on the test set, 2026-12-11.
- Throughput: about 60 s per 1,000 words on the DGX.
- Quality per engine: measured by the bake-off; the service's own document-level evaluation is goal 3 in the eval
  harness (not yet).

## Non-goals

- Choosing the engine (the bake-off does).
- Audio, images, PDFs: text only.
- Storing glossaries or translations: callers own them.
- A login: the tailnet is the access boundary.

## Roadmap

Done:

- [x] Engine chosen and switched: TranslateGemma 12B FP8 on the DGX (2026-12-11), bf16 on standby.
- [x] Plain-chat template, gateway aliases `translate` and `translate-cloud`, the fallback.
- [x] Service first slice: segmentation, units with context, checks, retries, report; MCP, OpenAPI, HTTP.
- [x] Wired into Claude Code, opencode, Open WebUI (incl. the Translate model), LibreChat.
- [x] Source detection; long-document jobs.
- [x] Glossary with terminology lines, checks and editor repairs (`translate-editor`).

Next, in order:

1. Consistency checked after translation: the same source name rendered differently in one document is found and
   repaired toward the majority form, instead of the editor imposing forms up front.
2. Evaluation as the eval harness's goal 3: whole documents in and out, the service as an arm. Production traffic
   is already in Langfuse (every engine and editor call, input and output); grouping each document's calls under
   its job id (a Langfuse trace or session per job) comes first, so a production document can be pulled back whole.
3. Transcripts as a format.
4. The podcast pipeline moves to the service on a no-fallback alias (the podcast session's change).

Open from the bake-off ([bake-off](../bakeoff.md)):

- MetricX over 2-3-unit windows on the whole-episode arms; MetricX on the hard set.
- The document judge's validation (RFC-0017 D33), then the judge on the whole episodes.
- The adapter rules still missing: `finish_reason`, names and numbers carried over, the reproduction check.
- The first nightly runs on FP8 checked against D42a's figures.
- MiLMMT stays the next candidate engine; the candidates' weights on the DGX removed after the decision.
- Orrery as a test set (licence and provenance check first).
