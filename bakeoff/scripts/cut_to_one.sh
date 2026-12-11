#!/bin/bash
# One-off (operator, 2026-12-10): TranslateGemma's FLORES repeats were byte-identical, so the baseline runs the episodes
# once. Waits for the baseline job to start the episodes, stops it, and resumes that episode run alone (its _r1).
set -u
J=~/.claude/skills/long-job/scripts/long-job.sh
LOG=~/.local/state/long-job/tr-baseline.log
until grep -q "^== tr_tg12b_dgx on tr_episodes_v2" "$LOG"; do sleep 5; done
until ls -d data/runs/tr_tg12b_dgx_*_r1 2>/dev/null | grep -v 134905Z >/dev/null; do sleep 2; done
sleep 3
$J stop tr-baseline
RUN=$(ls -d data/runs/tr_tg12b_dgx_*_r1 | grep -v 134905Z | xargs -n1 basename)
echo "resuming $RUN as the only episodes repeat"
$J start tr-baseline-ep --lock tr-dgx-translate --cwd "$PWD" -- env EVH_ACTOR=agent:homelab EVH_FOR=person:marko \
  .venv/bin/evh run --system tr_tg12b_dgx --dataset tr_episodes_v2 --goal podcast_translation --resume "$RUN"
