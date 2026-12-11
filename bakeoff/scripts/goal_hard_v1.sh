#!/bin/bash
# tr_hard_v1 joins the goal as a guard (RFC-0017 §2), 2026-12-11.
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && EVH_FOR=person:marko exec .venv/bin/evh goal-set podcast_translation --by agent:homelab \
  --set datasets.5.dataset_id=tr_hard_v1 \
  --set "datasets.5.role=guard: hard cases production sent (long, short, numbers, names, context-dependent); no reference" \
  --set datasets.5.decides=false
