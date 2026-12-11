# Translation bake-off

The bake-off that picked this service's translation engine: arms (TranslateGemma 12B on the DGX, DeepL, Qwen4-Max,
DeepSeek V4 Flash, and the MiLMMT / LMT-60 / FP8 candidates) translate the same units into English and are scored by the
pipeline's own hard rules, chrF (FLORES), CometKiwi, COMET, MetricX QE and a term-consistency count. The decision and
its numbers are in [RFC-0016](../docs/rfc/RFC-0016-translation-engine-bakeoff.md) and [RFC-0017](../docs/rfc/RFC-0017-translation-bakeoff-stage2.md); `results/` here holds the score summaries
those numbers come from.

This folder is code, prompts, configs, docs and score summaries. The frozen datasets and the runs are private (below).

## Layout

| Path | What |
|---|---|
| `adapter.py`, `rules.py` | the eval-harness adapter (call_system, score) and the pipeline's unit rules |
| `prompts/` | the per-model prompt templates |
| `infra/` | compose files for the DGX candidate servers |
| `scripts/` | dataset builds, arm runs, scorers (COMET, MetricX), paired tests, throughput, consistency |
| `tests/test_adapter.py` | unit tests for the prompts and rules (no network) |
| `results/baseline/` | throughput and DGX memory baselines |
| `results/scores/` | per-item scores by metric (`comet`, `kiwi`, `metricx`, `consistency`, `paired`): numbers and item ids only |
| `requirements*.txt` | the pinned environments (main; MetricX) |

## Where the data is

The data lives in the private repo `chipi/translation-bakeoff`, an [eval-harness](https://github.com/chipi/eval-harness)
(`evh`) project: `config.yaml`, `data/` (systems, datasets, sources, labels, runs, goals), its `.venv` and `.env`. Scripts
here read it from a sibling checkout: `BAKEOFF_DATA`, default `../translation-bakeoff` relative to this repo's root. Check
it out next to this repo, or point `BAKEOFF_DATA` at it. Scripts write score summaries into `results/` here and
derived files (`.build/`, `.cache/`, `data/score_cache.jsonl`) into the data checkout.

## Validate and test

```bash
bakeoff/scripts/validate.sh                  # evh validate over the data checkout (needs its .venv)
python -m unittest discover -s bakeoff/tests # 11 tests; needs evaluation-harness and the adapter's imports installed
```

`evh validate` passes in the data checkout without any code there: the systems in `data/systems/` name no adapter, and
validate does not load one.

## Run

`evh run` loads `adapter.py` from the project root, and the adapter finds `rules.py` and `data/score_cache.jsonl`
next to its own resolved path. `make bakeoff-link` (repo root) makes both links, neither committed:

```bash
make bakeoff-link                              # bakeoff/data -> ../translation-bakeoff/data, and the data
                                               # checkout's adapter.py -> this folder's adapter.py
bakeoff/scripts/run_arm.sh SYSTEM_ID GOAL_ID   # DATASETS=... overrides the goal's datasets
```

`adapter.py` is byte-identical to the one the recorded runs were made with, so their adapter fingerprint still
matches.

Runs record the data repo's commit: commit `data/` before a run. Arms call paid or GPU-hosted models (DeepL key in
`~/.config/translation-bakeoff/`, the dev LiteLLM, the DGX over a tunnel); none of the above does.

Editing `adapter.py` or `rules.py` changes the scorer's fingerprint the harness records, so a run made from an older copy
is not directly comparable by adapter id.

## Not public, and why

- `data/datasets/`, `data/sources/`, `data/materialized/`, `.inbox/`: episode sources carry the publisher's copyright text.
- `data/runs/`, `data/labels/`: translations and references of that text.
- `.env`, key files: credentials.

`results/` holds scores keyed by item id and short proper names (`consistency`); it quotes no episode text.
