# ADR-0002 — A plain-chat template on the engine, and the fallback in the gateway

**Status:** Accepted. **Date:** 2026-12-11 (operator). **Source:** [RFC-0018 §7](../rfc/RFC-0018-translation-service.md#7-when-the-engine-is-down).

## Context

The service must always answer, so when the DGX engine is down a cloud model takes over. LiteLLM's fallback re-sends
the same request to another alias, so both must accept the same request. TranslateGemma's own chat template accepts
only structured messages with language codes and refuses a plain chat message (400); the pipeline used raw
completions with the model's prompt, which a cloud chat model does not take.

## Decision

1. vLLM serves TranslateGemma with a custom chat template (`vllm/translategemma_plain_chat.jinja`) that renders a plain
   user message into exactly the tokens of the model's raw prompt.
2. The service sends ordinary chat completions to one alias, `translate`; the gateway's `fallbacks` route to
   `translate-cloud` (Qwen4-Max, Alibaba token plan) when the DGX fails. Same pattern as `assistant` and `vision`.
3. The podcast pipeline keeps its own no-fallback pass-through: its transcripts must not leave the homelab.

## Consequences

- Positive: one router, the gateway; the service never knows which engine is up. Verified identical: 425/425 prompts
  render to the same tokens offline, 20/20 served with identical tokens and outputs.
- Negative: the template lives here and is mounted by chipi/infra: a change needs both repos.
- Neutral: the report reads which engine answered from LiteLLM's `x-litellm-model-api-base` and
  `x-litellm-attempted-fallbacks` headers.

## Alternatives considered

- **Per-engine adapters in the service, fallback between two aliases in the service:** a second router; kept as the
  plan B if the template had cost quality.
- **Request-supplied chat templates:** production vLLM refuses them by design (`--trust-request-chat-template` off).
- **A queue instead of a fallback:** fine for batch callers, not for a chat.
