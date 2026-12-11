#!/bin/bash
# MetricX-24 QE over 3-unit windows of the nine whole episodes (RFC-0017 D41, descriptive only: MetricX was
# TranslateGemma's RL reward) for production's translation and the three arms of the D42 window.
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}"
RUNS="tr_tg12b_prod_ledger_20261211T100406Z tr_tg12b_fp8_dgx_20261211T141255Z tr_lmt60_8b_dgx_sent_20261211T151737Z
tr_milmmt46_12b_dgx_20261211T155749Z"
mkdir -p .build/metricx
.venv/bin/python "$HERE"/scripts/metricx_windows.py .build/metricx/whole_win3.jsonl $RUNS --size 3
(cd .cache/metricx && ../../.venv-metricx/bin/python -m metricx24.predict --tokenizer google/mt5-large \
  --model_name_or_path google/metricx-24-hybrid-large-v2p6 --max_input_length 1536 --batch_size 1 \
  --input_file ../../.build/metricx/whole_win3.jsonl --output_file ../../.build/metricx/whole_win3.qe.jsonl --qe)
.venv/bin/python "$HERE"/scripts/metricx_summary.py .build/metricx/whole_win3.qe.jsonl
