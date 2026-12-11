#!/bin/bash
# One DGX candidate on the nine whole episodes in infra's window (RFC-0017 D42): scripts/whole_window.sh SYSTEM_ID
# Needs infra's "ready on 8007" for this model and the window's key in ~/.config/translation-bakeoff/candidate-key.env.
# The 5-unit smoke first, then every unit of tr_episodes_whole_v1 one request at a time, with no goal, like production's
# ledger arm it is paired against.
set -u
SYS=$1
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" || exit 1
export EVH_ACTOR=${EVH_ACTOR:-agent:homelab} EVH_FOR=${EVH_FOR:-person:marko}
# the window's key (BAKEOFF_API_KEY), sourced from infra's file and never copied
KEYFILE="$HOME/.config/translation-bakeoff/candidate-key.env"
[ -r "$KEYFILE" ] || { echo "FAILED: no $KEYFILE (infra writes it for the window)"; exit 1; }
set -a; . "$KEYFILE"; set +a
echo "== smoke $(date -u +%T)"
.venv/bin/python "$HERE"/scripts/candidate_smoke.py "$SYS" || { echo "FAILED: smoke"; exit 1; }
echo "== $SYS on tr_episodes_whole_v1 $(date -u +%T)"
.venv/bin/evh run --system "$SYS" --dataset tr_episodes_whole_v1; rc=$?
echo "== done $(date -u +%T) EXIT=$rc"
exit $rc
