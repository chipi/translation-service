# AGENTS.md — translation-service

Rules for any agent (or person) working in this repo. They layer on top of the operator's global rules
(`~/.config/AGENTS.md`); never duplicate or contradict them.

## What this is

The homelab's translation service: whole documents in, assembled translations out, behind MCP, OpenAPI and HTTP
(`https://translate.tail6d0ed4.ts.net`). It is also the home of everything translation: the PRD, ADRs, RFCs
(RFC-0016 to 0018, numbered as in agentic-ai-homelab where they were drafted), the user guide, and the bake-off's code.

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Packages | uv (`uv.lock` committed; `uv sync --frozen` in CI) |
| Web and MCP | FastAPI, the MCP Python SDK 2.x (`MCPServer`, stateless streamable HTTP) |
| Detection | lingua |
| Lint and format | ruff (line length 120) |
| Tests | pytest, fake engines, no network |
| Docs | MkDocs Material, strict, published to GitHub Pages |
| Deploy | docker compose on the homelab mini |

## Gates

`make ci` before every push: lint, format check, tests, strict docs build. CI runs the same (`ci.yml`, `docs.yml`).
After a change to engine prompts, checks or the glossary path, also run `make live-check` / `make glossary-check`
($0 on the DGX; they need `GATEWAY_KEY`).

## Rules for this repo

1. **This repo is public.** Never commit keys, `.env`, or podcast/publisher text. The bake-off's datasets and runs live
   only in the private `chipi/translation-bakeoff`; `bakeoff/data` is a gitignored link to it. Run
   `gitleaks git --staged` before committing.
2. **`bakeoff/` is a record.** Do not edit `adapter.py` or `rules.py` in place: evh fingerprints the adapter's code
   in every run, so an edit is a new scorer (`scripts/score_cache.py` rewrites its cache pin on purpose). Ruff skips `bakeoff/`. A change to the bake-off's method is a new system or dataset
   id in the data repo, per its eval-harness rules.
3. **The engine does not take instructions; the editor does.** Anything that needs judgement (repairs, term fixes)
   goes to `translate-editor`, never into the engine's prompt beyond the terminology line
   ([ADR-0004](docs/adr/ADR-0004-glossary-terminology-lines-and-editor.md)).
4. **Nothing dropped silently.** A sentence that fails is kept (best output or source) and listed in the report. Do not
   add a path that returns text without its report entry.
5. **Measure before claiming.** A change to how text reaches the engine (prompt, units, context, terminology) is
   measured on real calls before it ships; the numbers go in the ADR or the guide with their date.
6. **The chat template** (`vllm/`) is mounted by chipi/infra on the DGX: change it here, re-run
   `scripts/template_check.py` and `scripts/chat_vs_completions.py`, then update chipi/infra.
7. **Docs move with code.** A new parameter, report field or setting updates `docs/guide/reference.md` in the same
   commit; a significant decision gets an ADR (`docs/adr/`, next number); the PRD's roadmap is the plan (no WIP notes).

## Where the rest lives

| What | Where |
|---|---|
| Gateway aliases `translate`, `translate-editor`, `translate-cloud`, the service's key | agentic-ai-homelab `infra/litellm/config.yaml` |
| The Caddy node | agentic-ai-homelab `infra/reverse-proxy/Caddyfile` |
| Open WebUI / LibreChat wiring, the Translate model | agentic-ai-homelab `infra/x3/assistant-ui-eval/` |
| The engine's container (`vllm-translate`, FP8, the template mount) | chipi/infra `infra/ai/vllm/translate` |
| The bake-off's data | chipi/translation-bakeoff (private) |

## Production

The service on the mini is production for the chats and agents. Deploying (`make deploy` on the mini) is routine
after green CI. Changes to the DGX engine, the gateway or the podcast pipeline's route need the operator's go per
instance. The podcast pipeline's translation route must never gain a fallback.
