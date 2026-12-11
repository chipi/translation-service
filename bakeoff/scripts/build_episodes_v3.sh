#!/bin/bash
# tr_episodes_v3: tr_episodes_v2's draw (60 per language, seed 20261210) over item 10 plus ingestion's top-up
# (item10c: Il Mondo it and L'Heure du Monde fr, 2026-12-09/10). de/es/pt draw from unchanged pools, so their items are
# v2's; it and fr gain units (v2 had 31 and 19).
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && .venv/bin/evh dataset-create --dataset-id tr_episodes_v3 --source episodes \
  --fieldset tr_fields \
  --description "Units production sent to TranslateGemma: ingestion item 10 (2026-12-10, five shows) plus the top-up item10c (Il Mondo it and L'Heure du Monde fr, 2026-12-09 and 2026-12-10); up to 60 per language by seed 20261210, as v2. Publisher copyright: private repo only." \
  --query '{"inbox": ["item10", "item10c"], "per_language": 60, "seed": 20261210}'
.venv/bin/evh dataset-materialize --dataset-id tr_episodes_v3
