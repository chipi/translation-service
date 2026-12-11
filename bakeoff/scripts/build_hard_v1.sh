#!/bin/bash
# tr_hard_v1 (RFC-0017 §2): the hard cases from item 10 and the top-up, up to 8 per case per language.
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && .venv/bin/evh dataset-create --dataset-id tr_hard_v1 --source hard --fieldset tr_hard_fields \
  --description "Hard cases from the units production sent (item 10 and the 2026-12-10 top-up): long (200+ words), short (3 words or fewer), numbers, names, and context-dependent multi-sentence units; up to 8 per case per language by seed 20261211. Publisher copyright: private repo only." \
  --query '{"inbox": ["item10", "item10c"], "per_case": 8, "seed": 20261211}'
.venv/bin/evh dataset-materialize --dataset-id tr_hard_v1
