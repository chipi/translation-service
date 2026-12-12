# The bake-off

How the engine was chosen. The full design, every decision (D1-D44) and all the numbers are in
[RFC-0016](rfc/RFC-0016-translation-engine-bakeoff.md) and [RFC-0017](rfc/RFC-0017-translation-bakeoff-stage2.md);
this page is the short version and how to reproduce it.

## What was compared

| Arm | Where |
|---|---|
| TranslateGemma 12B, bf16 (production before) and FP8 | the DGX |
| MiLMMT 12B, LMT-60 8B | the DGX, in a measurement window |
| DeepL, Qwen4-Max, DeepSeek V4.1 Flash | cloud references |

On: FLORES and Europarl (public sentence sets, with references), podcast units in five languages, a hard set, and nine
whole episodes. Scored by the pipeline's own rules (line counts, English out, nothing dropped), chrF and COMET where
references exist, CometKiwi and MetricX-QE without references, a term-consistency count over whole episodes, and paired
non-inferiority tests against production at a margin of 0.0027 CometKiwi (the measured noise floor).

## What it found

- The cloud models lead on reference metrics in every language; on the podcast episodes no metric separates
  TranslateGemma from DeepL.
- On whole episodes all three DGX candidates pass the margin: MiLMMT +0.0058, LMT-60 +0.0028, TranslateGemma FP8
  -0.0003 against production (D42a).
- FP8 holds bf16's quality with 12.46 GiB of weights, freeing about 10.9 GiB of GPU memory for the DGX's prod mode.
- Decision ([ADR-0001](adr/ADR-0001-translategemma-fp8-engine.md)): TranslateGemma FP8 in production; MiLMMT the next
  candidate; Qwen4-Max the cloud fallback (it led CometKiwi on every language).

## Reproducing it

The code is in [`bakeoff/`](https://github.com/chipi/translation-service/tree/main/bakeoff) (adapter, rules, prompts,
scripts, candidate compose files, tests, score summaries). It is an
[eval-harness](https://github.com/chipi/eval-harness) project whose **data is private**
(`chipi/translation-bakeoff`): the episode sources are podcast text under the publishers' copyright, and the runs are
translations of it. With access to that repo:

```sh
git clone --recurse-submodules git@github.com:chipi/translation-bakeoff.git ../translation-bakeoff
make bakeoff-link        # links the data into bakeoff/, and the adapter into the data checkout
make bakeoff-validate    # evh validate over the data
make bakeoff-test        # the adapter's unit tests
```

Without it, `bakeoff/results/` still has every score summary behind the RFCs' numbers, keyed by item id. Paths in
RFC-0016/0017 that read `docs/baseline/` and `docs/scores/` are now `bakeoff/results/baseline/` and
`bakeoff/results/scores/`.
