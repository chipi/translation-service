# ADR-0006 — Its own public repo, and the home of everything translation

**Status:** Accepted. **Date:** 2026-12-11 (repo), 2026-12-12 (docs and bake-off moved in) (operator).

## Context

RFC-0018 defaulted the service to a folder in agentic-ai-homelab. The service is used by several projects, has its own
release cycle and tests, and its design docs and the bake-off were spread over the homelab repo and a private
bake-off repo.

## Decision

- The service lives in `chipi/translation-service`, public.
- Everything translation-related lives here: the PRD, the RFCs (RFC-0016 to RFC-0018 keep their numbers from the
  homelab, so existing references such as "RFC-0017 D44" stay valid), the ADRs, the user guide, and the bake-off's
  code and results (`bakeoff/`).
- The bake-off's data stays in the private `chipi/translation-bakeoff`: its sources are podcast episodes under the
  publishers' copyright, and its runs are translations of them.
- The homelab keeps only the infrastructure it owns: the gateway aliases, the Caddy node, the chat UIs' wiring.

## Consequences

- Positive: one place to read and change translation; a public docs site.
- Negative: two repos for the bake-off (code here, data private), joined by `make bakeoff-link`.
- Neutral: RFC numbers here start at 0016.

## Alternatives considered

- **Stay in the homelab:** the operator chose a separate repo (option A).
- **Make this repo private and move the data in:** loses the public repo and a free Pages site.
