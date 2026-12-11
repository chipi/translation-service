#!/bin/bash
# One DGX candidate in infra's window (RFC-0017 §3): scripts/candidate_window.sh SYSTEM_ID STOP_HHMM
# Needs the ssh tunnel up (X3 127.0.0.1:8007 -> DGX 127.0.0.1:8007) and the window's key in
# ~/.config/translation-bakeoff/candidate.key. Order by what decides first: the 5-unit smoke, the deciding episode set,
# throughput at 4 in flight (the pipeline's concurrency, infra's cap), then the packed guard/context sets. Requests go
# one at a time except the throughput step. Nothing starts after STOP_HHMM (UTC), so the run ends before infra's stop.
set -u
SYS=$1; STOP=$2
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" || exit 1
before_stop() { [ "$(date -u +%H%M)" -lt "$STOP" ] || { echo "== stop time $STOP reached, nothing more starts"; exit 0; }; }
echo "== smoke $(date -u +%T)"
.venv/bin/python "$HERE"/scripts/candidate_smoke.py "$SYS" || { echo "FAILED: smoke"; exit 1; }
for d in tr_episodes_v3; do before_stop; DATASETS=$d "$HERE"/scripts/run_arm.sh "$SYS" podcast_translation; done
before_stop
echo "== throughput $(date -u +%T)"
.venv/bin/python "$HERE"/scripts/throughput.py "$SYS" tr_episodes_v3 --concurrency 4 --out "$HERE/results/baseline/throughput_${SYS}_c4.json"
for d in tr_flores_packed_v1 tr_europarl_packed_v1; do before_stop; DATASETS=$d "$HERE"/scripts/run_arm.sh "$SYS" podcast_translation; done
echo "== window done $(date -u +%T)"
