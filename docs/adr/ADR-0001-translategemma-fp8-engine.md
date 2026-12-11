# ADR-0001 — TranslateGemma 12B at FP8 is the engine

**Status:** Accepted. **Date:** 2026-12-11 (operator). **Source:** [RFC-0017](../rfc/RFC-0017-translation-bakeoff-stage2.md) D40-D42b.

## Context

The bake-off compared TranslateGemma 12B (bf16 and FP8), LMT-60 8B, MiLMMT 12B on the DGX, and DeepL, Qwen4-Max and
DeepSeek V4 Flash in the cloud, on FLORES, Europarl, podcast units, a hard set and whole episodes, scored by the
pipeline's rules, CometKiwi, COMET and MetricX, with paired non-inferiority tests at a 0.0027 margin.

## Decision

TranslateGemma 12B at FP8 (`--quantization=fp8`) serves as `vllm-translate` on the DGX, the gateway alias `translate`.
Full switch, no canary; bf16 stays on standby (`docker-compose.bf16.yml` in chipi/infra).

## Consequences

- Positive: within the margin of bf16 on whole episodes (CometKiwi -0.0003 against production); 12.46 GiB of weights,
  about 10.9 GiB less GPU memory than bf16, which the DGX's prod mode needs beside the chat model and vision.
- Negative: MiLMMT led on quality (+0.0058) and is not the engine; it stays the next candidate.
- Neutral: a later engine is a change of alias and adapter; no caller changes.

## Alternatives considered

- **MiLMMT 12B:** best quality, larger, newer; next candidate.
- **LMT-60 8B:** sentence-level only, merges lines; waits for the service's document handling.
- **A cloud model as primary:** paid per use and sends text out; kept as the fallback only.
