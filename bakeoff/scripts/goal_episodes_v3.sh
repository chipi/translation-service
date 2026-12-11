#!/bin/bash
# The goal's deciding set moves from tr_episodes_v2 to tr_episodes_v3 (v2 plus the it/fr top-up; de/es/pt items
# unchanged), 2026-12-10.
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && EVH_FOR=person:marko exec .venv/bin/evh goal-set podcast_translation --by agent:homelab \
  --set datasets.1.dataset_id=tr_episodes_v3 \
  --set "datasets.1.role=deciding: the units production sent (rules now; the judge composite once validated); v2 plus ingestion's it/fr top-up of 2026-12-10, 60 per language"
