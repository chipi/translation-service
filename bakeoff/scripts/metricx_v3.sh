#!/bin/bash
# MetricX-24 QE (descriptive only, RFC-0017: TranslateGemma's RL reward) over the tr_episodes_v3 runs of 2026-12-10.
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}"
RUNS="tr_tg12b_dgx_20261210T183948Z tr_qwen4_max_20261210T183949Z tr_dsv41_flash_20261210T190432Z
tr_milmmt46_12b_dgx_20261210T190627Z tr_lmt60_8b_dgx_sent_20261210T210016Z tr_deepl_20261210T210003Z"
mkdir -p .build/metricx
.venv/bin/python "$HERE"/scripts/metricx_inputs.py .build/metricx/v3.jsonl $RUNS
(cd .cache/metricx && ../../.venv-metricx/bin/python -m metricx24.predict --tokenizer google/mt5-large \
  --model_name_or_path google/metricx-24-hybrid-large-v2p6 --max_input_length 1536 --batch_size 1 \
  --input_file ../../.build/metricx/v3.jsonl --output_file ../../.build/metricx/v3.qe.jsonl --qe)
.venv/bin/python "$HERE"/scripts/metricx_summary.py .build/metricx/v3.qe.jsonl
