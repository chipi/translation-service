# ADR-0004 — Glossary terms as terminology lines, checked, repaired by an editor model

**Status:** Accepted. **Date:** 2026-12-12 (operator: the `translate-editor` alias; the glossary optional, for
finite bodies of text, not ad-hoc use). **Source:** [RFC-0018 §2](../rfc/RFC-0018-translation-service.md#2-how-a-document-is-translated).

## Context

A site or a book needs its terms rendered one way everywhere; ad-hoc text has nothing to be consistent with.
TranslateGemma is an MT engine, assumed not to follow instructions. Three ways to get a term in were measured on eight
sentences whose glossary choice differs from the engine's own (2026-12-11): plain translation carried 3/8; the target
term written into the source 5/8, and it garbled a sentence ("launch window" became "Anmeldeportal"); one
`Terminology: translate "X" as "Y".` line before the request 7/8.

## Decision

- `glossary` is an optional parameter: `{term, translation, variants?}` for the target language. The service stores
  no glossaries; callers own them.
- Each unit receives the terminology lines for the terms it uses, and only those.
- Each sentence that uses a term is checked for it, Unicode-aware and tolerant of inflection (stem plus up to four
  letters for words of five letters or more; `variants` for the rest).
- A miss, or a sentence still failing a check after the retries, goes to an instruction-following **editor** (gateway
  alias `translate-editor`: Qwen3-30B on the DGX, Qwen4-Max as fallback) with the findings; the repair is kept only if
  it passes every check. What remains is reported.
- The editor fixing a document's names and terms up front (consistency without a glossary) is built but **off**: on
  the sample it left "Neptune" in English in German and wrote "Mission Zeitplan". Consistency will be checked after
  translation instead.

## Consequences

- Positive: 8/8 terms carried with the repair; ad-hoc calls are unchanged and cost no editor call.
- Negative: the editor shares the DGX's chat model; repairs are few per document, but a glossary-heavy batch adds
  load there.
- Neutral: matching is lenient by design (Orrery's lesson: strict matching made reviewers "fix" correct Serbian and
  Dutch); a wrong word sharing a stem can pass.

## Alternatives considered

- **Write the target term into the source:** 5/8 and garbles meaning.
- **A stored glossary per project in the service:** couples the service to its callers; rejected by the operator.
- **Post-editing every unit with an LLM:** slower and rewrites good translations.
