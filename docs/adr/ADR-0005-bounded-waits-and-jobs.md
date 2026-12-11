# ADR-0005 — Bounded waits, with a job to follow

**Status:** Accepted. **Date:** 2026-12-11. **Source:** [RFC-0018 §5](../rfc/RFC-0018-translation-service.md#5-long-documents).

## Context

A 3,000-word essay takes about three minutes on the DGX. Chat harnesses time out tool calls (LibreChat's is set to
600 s here; Open WebUI's was not measured), and a timed-out call loses the work.

## Decision

Every call starts a job. The call waits up to 240 s (`TOOL_WAIT_SECONDS`); a job not done by then answers
`status: running` with its `job_id` and progress, and `translation_result` (MCP) or `GET /v1/jobs/{id}` (HTTP) waits
again. Jobs live in memory and are kept an hour after they finish.

## Consequences

- Positive: short documents need one call; long ones never hit a harness timeout; one code path for both.
- Negative: a restart loses running jobs; the caller must follow up (the Open WebUI Translate model is prompted to).
- Neutral: no queue or store to run.

## Alternatives considered

- **Always asynchronous:** two calls even for a sentence.
- **Streaming:** not supported uniformly by MCP clients in the harnesses.
- **A persistent queue:** not needed at this volume; revisit for batch callers.
