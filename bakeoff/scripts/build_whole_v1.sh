#!/bin/bash
# tr_episodes_whole_v1 (RFC-0017 D34): every unit of the nine whole episodes in item 10 and the top-up, in order.
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && .venv/bin/evh dataset-create --dataset-id tr_episodes_whole_v1 --source whole_episodes \
  --fieldset tr_doc_fields \
  --description "Every unit of the nine whole episodes production translated on 2026-12-09/10 (ingestion item 10 and the top-up), in order, with production's own TranslateGemma translation of each unit: the document-level goal's podcast set. Publisher copyright: private repo only." \
  --query '{"inbox": ["item10", "item10c"]}'
.venv/bin/evh dataset-materialize --dataset-id tr_episodes_whole_v1
