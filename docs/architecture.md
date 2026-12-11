# Architecture

## In one picture

```mermaid
flowchart LR
  subgraph Callers
    CC[Claude Code / opencode]
    OW[Open WebUI / LibreChat]
    AG[Agents, scripts]
  end
  subgraph mini[Homelab mini]
    CAD[Caddy<br/>translate.tail6d0ed4.ts.net]
    SVC[translation-service<br/>FastAPI + MCP]
    GW[LiteLLM gateway]
  end
  subgraph DGX
    TG[vllm-translate<br/>TranslateGemma 12B FP8]
    QW[prod-vllm<br/>Qwen3-30B]
  end
  CLOUD[Alibaba token plan<br/>Qwen4-Max]
  CC -- MCP --> CAD
  OW -- MCP --> CAD
  AG -- HTTP --> CAD
  CAD --> SVC
  SVC -- translate --> GW
  SVC -- translate-editor --> GW
  GW --> TG
  GW --> QW
  GW -. fallback .-> CLOUD
```

The service holds the document logic; the gateway holds routing, keys, budgets and fallbacks; the DGX holds the
models. Each can change without the others: a new engine is a new alias in the gateway, a new caller is a new MCP
client.

## The pipeline inside one call

```mermaid
flowchart TD
  IN[document, target, source?, glossary?] --> DET{source given?}
  DET -- no --> LNG[detect: lingua over the prose]
  DET -- yes --> SEG
  LNG --> SEG[segment by structure]
  SEG --> UN[pack sentences into units<br/>8 sentences / 1,500 chars, 2 sentences of context]
  UN --> PAR[translate units, 4 at a time<br/>numbered lines + terminology lines]
  PAR --> CHK{each sentence passes?}
  CHK -- no --> RT[retry without context, then per sentence]
  RT --> CHK2{passes?}
  CHK2 -- no --> ED[editor repair with the findings]
  CHK -- yes --> ASM
  ED --> CHK3{passes?}
  CHK3 -- yes --> ASM
  CHK3 -- no --> REP[keep best output, list in report]
  REP --> ASM[assemble into the structure]
  ASM --> OUT[translation + report]
```

## Modules

| Module | Does |
|---|---|
| `segment.py` | parses Markdown or text into pieces: verbatim pieces (code, front matter, HTML, table rules) and translatable blocks with their prefix and suffix (heading markers, list bullets, quote markers, table pipes) |
| `units.py` | splits blocks into sentences and packs them into units across blocks, each with the two preceding source sentences as context |
| `engine.py` | the engine adapter: TranslateGemma's instruction text, numbered lines for a multi-sentence unit, terminology lines, the gateway call; reads which engine answered from LiteLLM's response headers |
| `checks.py` | the per-sentence checks and `tidy()` |
| `glossary.py` | glossary entries; Unicode-aware, inflection-tolerant matching |
| `editor.py` | the instruction-following model: repairs, and (off) finding a document's names and terms |
| `service.py` | `Translator`: detection, units in parallel, the retry ladder, repairs, assembly, the report |
| `jobs.py` | each call is a job; a call waits a bounded time, then answers with progress |
| `detect.py` | language detection with lingua over the document's prose |
| `app.py` | the faces: MCP tools and HTTP endpoints over the same functions |

## Why it is built this way

- **Code does what models get wrong.** Splitting, reassembling, keeping Markdown and checking links is deterministic
  work; the engine only translates sentences ([RFC-0018 §2](rfc/RFC-0018-translation-service.md)).
- **An MT engine does not follow instructions; an LLM editor does.** TranslateGemma translates better than general
  LLMs of its size but ignores most instructions, so anything that needs judgement (repairs) goes to a second model
  ([ADR-0004](adr/ADR-0004-glossary-terminology-lines-and-editor.md)).
- **Units, not whole documents, not single sentences.** The DGX engine serves 4,096 tokens and is trained on short
  text; a whole document fails as one. Single sentences lose context. Units of up to eight sentences with two sentences
  of context sit between ([ADR-0003](adr/ADR-0003-units-with-context-and-raw-markdown.md)).
- **One routing point.** The fallback lives in the gateway, as it does for chat and vision, so the service never knows
  which engine is up ([ADR-0002](adr/ADR-0002-plain-chat-template-and-gateway-fallback.md)).
- **Bounded waits.** Chat harnesses time out tool calls; a call answers within 240 s, with a job to follow
  ([ADR-0005](adr/ADR-0005-bounded-waits-and-jobs.md)).

## Trust boundaries

- The service is reachable only on the tailnet, without a login, like the homelab's search and other tools.
- Its gateway key reaches three aliases and has a $5 budget.
- Text leaves the homelab only when the gateway falls back to the cloud model. The podcast pipeline, whose transcripts
  must not leave, keeps its own no-fallback route and does not use this service yet.
