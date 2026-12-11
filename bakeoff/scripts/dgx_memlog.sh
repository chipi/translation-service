#!/usr/bin/env bash
# The memory guard's instruments (RFC-0015 §4) during a run: every 30 s, the DGX's MemAvailable and vllm-translate's
# resident memory, as CSV: scripts/dgx_memlog.sh OUT.csv. Stop it by its PID when the run ends.
OUT=$1
echo "utc,memavailable_kib,translate_rss_kib" > "$OUT"
while true; do
  line=$(ssh -o ConnectTimeout=10 -o BatchMode=yes markodragoljevic@dgx-llm-1 \
    'm=$(awk "/MemAvailable/{print \$2}" /proc/meminfo); p=$(docker inspect -f "{{.State.Pid}}" vllm-translate 2>/dev/null); r=$(awk "/VmRSS/{print \$2}" /proc/$p/status 2>/dev/null); echo "$m,$r"' 2>/dev/null)
  echo "$(date -u +%FT%TZ),${line:-,}" >> "$OUT"
  sleep 30
done
