#!/bin/bash
# MetricX-24 QE (descriptive only, RFC-0017) over TranslateGemma FP8's tr_episodes_v3 run (D27), beside the bf16 runs
# metricx_v3.sh scored.
set -eu
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}"
RUNS="tr_tg12b_fp8_dgx_20261211T093928Z"
mkdir -p .build/metricx
.venv/bin/python "$HERE"/scripts/metricx_inputs.py .build/metricx/fp8.jsonl $RUNS
(cd .cache/metricx && ../../.venv-metricx/bin/python -m metricx24.predict --tokenizer google/mt5-large \
  --model_name_or_path google/metricx-24-hybrid-large-v2p6 --max_input_length 1536 --batch_size 1 \
  --input_file ../../.build/metricx/fp8.jsonl --output_file ../../.build/metricx/fp8.qe.jsonl --qe)
.venv/bin/python "$HERE"/scripts/metricx_summary.py .build/metricx/fp8.qe.jsonl
