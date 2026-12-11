#!/bin/bash
# Run one arm over every dataset of a goal, one dataset after another: scripts/run_arm.sh SYSTEM GOAL [evh run args...]
# DATASETS="a b" in the environment narrows it. A failed dataset is reported and the next one still runs.
set -u
SYS=$1; GOAL=$2; shift 2
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" || exit 1
export EVH_ACTOR=${EVH_ACTOR:-agent:homelab} EVH_FOR=${EVH_FOR:-person:marko}
rc=0
for d in ${DATASETS:-$(.venv/bin/python "$HERE"/scripts/goal_datasets.py "$GOAL")}; do
  echo "== $SYS on $d $(date -u +%T)"
  .venv/bin/evh run --system "$SYS" --dataset "$d" --goal "$GOAL" "$@" || { echo "FAILED: $d"; rc=1; }
done
echo "== done $(date -u +%T) EXIT=$rc"
exit $rc
