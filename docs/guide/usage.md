# Usage: the modes

One operation, `translate`, covers every case. What changes is what you pass with the text.

| You have | Pass | What the service does |
|---|---|---|
| Any text, one-off | `text`, `target` | detects the source, translates, checks, reports |
| Text in a known language | add `source` | skips detection |
| Plain text, not Markdown | `format: "text"` | paragraphs only, no Markdown parsing |
| A site, a book, a product: terms that must always read the same | add `glossary` | puts each term in the engine's prompt where the text uses it, checks it, repairs misses |
| A long document | nothing extra | answers within 240 s, or hands back a `job_id` to follow |

## Ad-hoc translation (the default)

Most calls are this: an email, a page, a paragraph from a chat.

```json
{"text": "Ciao, ci vediamo domani alle nove.", "target": "en"}
```

No glossary, nothing to maintain. The source language is detected over the document's prose (code and URLs left out)
and reported with a confidence; when it cannot tell (`source_confidence` under 0.5, or very short text), the call
fails with *"could not tell the source language; pass source"*, and you pass `source`.

## Markdown and plain text

`format` defaults to `markdown`. The document is split by its structure and put back the same way:

- fenced code blocks, YAML front matter, HTML lines and table rules are **kept as they are**;
- headings, list items and quotes **keep their markers**; table cells are translated one by one;
- a paragraph, quote or list item hard-wrapped across lines is joined, translated as one, and comes back unwrapped;
- links, URLs and inline code are sent as written, and **checked after**: a sentence whose link target, URL or code
  span changed is retried, then reported.

Use `format: "text"` for text that is not Markdown (a transcript line, a subtitle, a CSV cell): blank lines separate
paragraphs, and nothing else is interpreted.

## Glossary: when terms must not drift

For work on a **finite body of text** (a site, a book, a manual, a product UI) where a term must read the same
everywhere, pass a glossary for the target language. Leave it out for ad-hoc text: there is nothing to keep
consistent with.

```json
{
  "text": "The launch window opens on Tuesday. After the launch window closes ...",
  "target": "de",
  "glossary": [
    {"term": "launch window", "translation": "Startfenster", "variants": ["Startfensters"]},
    {"term": "orbit", "translation": "Orbit"}
  ]
}
```

- `term` is written as the source text writes it; matching ignores case.
- `translation` is the one form you want in the target language.
- `variants` (optional) lists other accepted target forms. Matching already tolerates inflection: a word of five
  letters or more matches by its stem (the word less its last two letters) plus up to four letters, so *Startfenster*
  also accepts *Startfensters*, and Serbian *орбита* accepts *орбити*. List a variant when the inflected form changes
  more than that (German umlaut plurals, Slavic stem changes, Arabic prefixes).

What happens with it:

1. Each unit that uses a term goes to the engine with a line
   `Terminology: translate "launch window" as "Startfenster".` Only the terms that unit uses are sent.
2. Every sentence that uses a term is checked for the translation (or a variant).
3. A sentence that misses it goes to the **editor model** (`translate-editor`: Qwen3-30B on the DGX), told exactly
   what to fix, and the repair is kept only if it passes every check.
4. A miss that survives the repair is **listed in the report** (`failed`, reason `term missing: ...`) and counted in
   `term_misses`. Nothing is silently passed.

Measured (2026-12-11, eight sentences whose glossary choice differs from the engine's own): without a glossary 3/8
carried the term, with the terminology line 7/8, with the editor's repair 8/8.

Where a glossary comes from is up to the caller. An agent working on a site keeps it with the site (Orrery keeps one
per locale) and passes the entries for the target language; the service stores none.

## Long documents

A call waits up to **240 s** for the translation (under the chat harnesses' tool timeouts). A document not done by
then answers:

```json
{"job_id": "3f9c...", "status": "running", "units_done": 12, "units": 31, "seconds": 240.1,
 "next": "call translation_result with this job_id to keep waiting"}
```

Call `translation_result(job_id)` (MCP) or `GET /v1/jobs/{job_id}` (HTTP); each waits up to another 240 s and answers
the same way until `status` is `done`. The Translate model in Open WebUI is prompted to do this by itself (not yet seen on a document longer than 240 s). Jobs are kept in memory
for an hour after they finish; a restart of the service loses running ones.

Throughput on the DGX: about 60 s per 1,000 words (4 units in parallel). The HTTP face takes `?wait=` in seconds to
wait shorter or longer.

## Language detection alone

`detect_language(text, format)` / `POST /v1/detect` answers `{"language": "it", "confidence": 0.98}`, or
`language: null` when it cannot tell.

## Reading the report

Every finished translation carries a report. The fields that matter most:

- `failed`: every sentence that did not pass, with its block, the start of the sentence and the reason. Such a
  sentence keeps its best output (or its source) in the translation. **Empty means every sentence passed every check.**
- `engines` and `fallbacks`: which engine answered and how often the gateway fell back to the cloud model
  (`translate-cloud`, Qwen4-Max) because the DGX engine was down.
- `term_uses`, `term_misses`, `repairs`, `repaired`: the glossary's effect and the editor's work.

The [reference](reference.md#the-report) lists every field.

## Which engine translates

You do not choose. The service calls the gateway alias `translate`: TranslateGemma 12B (FP8) on the DGX, chosen by
the [bake-off](../bakeoff.md). When the DGX engine is down, the gateway falls back to Qwen4-Max on the Alibaba token
plan, and the report says so. Swapping the engine is a change of alias in the gateway; no caller changes.

## Limits

- 39 languages (`languages()`), ISO 639-1 codes. Not every pair is equally good: into English and between European
  languages is what the bake-off measured.
- Text only: speech is transcribed first; images and PDFs are not read.
- The text you send goes to the DGX, or to the Alibaba token plan when the DGX is down. Do not send text that must
  not leave the homelab while the fallback may fire; the podcast pipeline uses its own no-fallback route for this
  reason.
