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
it out next to this repo (`git clone --recurse-submodules`), or point `BAKEOFF_DATA` at it. Scripts write score
summaries into `results/` here and derived files into the data checkout.

Everything a repeat needs is in that repo (since 2026-12-12), so nothing is downloaded again: the episode files
ingestion handed over (`.inbox/`), FLORES+ and Europarl-ST (`.cache/flores`, `.cache/europarl`), the MetricX
inputs and predictions (`.build/metricx`), the catalog screenshots (`.build/shots`), and MetricX-24's code as a
submodule (`.cache/metricx`, google-research/metricx `fc4978e`). Not in git: the venvs (`uv venv -p 3.12` with
`requirements.txt`; `.venv-metricx` with `requirements-metricx.txt`) and the scorers' model weights in
`~/.cache/huggingface` (COMET, CometKiwi, MetricX-24, about 9 GB; fetched on first use).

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

evh identifies the adapter by its code's behaviour (comments, docstrings and path do not count), and the move kept it: `a41d5c9fdeae`, the same as the private repo's last adapter (`eac2b4a`, 2026-12-11 18:37). The recorded runs carry `961f8ee8e134` or older because the adapter changed after the last run (the score cache pinned in it), before the move.

Runs record the data repo's commit: commit `data/` before a run. Arms call paid or GPU-hosted models (DeepL key in
`~/.config/translation-bakeoff/`, the dev LiteLLM, the DGX over a tunnel); none of the above does.

Editing `adapter.py` or `rules.py` changes the scorer's fingerprint the harness records, so a run made from an older copy
is not directly comparable by adapter id.

## Verified after the move (2026-12-12)

Run from this folder against the linked data, $0:

- `evh validate`: VALIDATION PASSED; the adapter's 11 unit tests pass.
- A `--scratch` pass of the production baseline (`tr_tg12b_dgx`, 3 FLORES items) through the linked adapter, directly
  and through `run_arm.sh`: 3/3 `rules_pass=1`, COMET, CometKiwi and MetricX read from the score cache; nothing in
  `data/` changed.
- Reproduced byte for byte: the three paired tests (`results/scores/paired/`), term consistency on the FP8
  whole-episode run, and `score_cache.py` (same cache sha256, so the adapter's pin is unchanged). `comet_score.py` on
  `tr_deepl_20261210T133206Z` reproduced every score (0.8926); only its timing and a field added later differ.
- Ran: `by_lang`, `goal_datasets`, `gap_by_length`, `hard_survey`, `shared_windows`, `metricx_inputs`,
  `metricx_windows`, `metricx_summary`, `smoke` (one call), `throughput` (4 items), `dgx_memlog` (two samples).

Not run, and why: `candidate_smoke.py`, `candidate_window.sh`, `whole_window.sh`, `dgx_fetch_candidates.sh` (need a DGX
candidate window and its tunnel); `metricx_*.sh` (MetricX-24 large over whole sets; their Python steps above ran);
`build_*.sh`, `goal_*.sh` (they create frozen datasets and goal settings that exist); `fetch_flores.sh`,
`fetch_europarl.py` (re-download gated or large data already cached); `cut_to_one.sh` (a one-off of 2026-12-10). Each of
these passes `bash -n` / `py_compile` only.

## Not public, and why

- `data/datasets/`, `data/sources/`, `data/materialized/`, `.inbox/`: episode sources carry the publisher's copyright text.
- `data/runs/`, `data/labels/`: translations and references of that text.
- `.env`, key files: credentials.

`results/` holds scores keyed by item id and short proper names (`consistency`); it quotes no episode text.
