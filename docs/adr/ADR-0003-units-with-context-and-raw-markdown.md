# ADR-0003 — Units with context, and Markdown sent raw then checked

**Status:** Accepted. **Date:** 2026-12-11. **Source:** [RFC-0018 §2](../rfc/RFC-0018-translation-service.md#2-how-a-document-is-translated).

## Context

The DGX engine serves 4,096 tokens and is trained on short text. A whole document in one call fails as one; single
sentences lose the context that fixes pronouns, gender and terms. Markdown carries links, URLs and inline code that
must survive. The usual protection, placeholders, was expected to be mangled by an MT engine.

## Decision

- The document is segmented by structure; verbatim pieces never reach the engine.
- Sentences are packed into **units** of up to 8 sentences or 1,500 characters, across block boundaries (a heading
  goes with its paragraph), sent as numbered lines with the two preceding source sentences as context.
- Markdown inside a sentence is sent **as written**, and checked after: a link target, URL or code span that changed
  fails the sentence.
- A failing unit is retried without context, then sentence by sentence; a sentence that still fails keeps its best
  output and is reported.

## Consequences

- Positive: on TranslateGemma, links and inline code survived raw in 17 of 18 test sentences; placeholders standing for
  nouns were replaced by the engine. Packing across blocks cut a 220-word document from 20 calls to 3.
- Negative: a numbered unit can come back misaligned (merged lines); the retry ladder handles it at the cost of calls.
- Neutral: unit size and context length are per-engine settings; a sentence-level engine would take no context.

## Alternatives considered

- **Whole documents:** one failure loses everything; beyond the context window for long ones.
- **One sentence per call:** no context, and many more calls.
- **Placeholders for links and code:** measured worse on this engine.
