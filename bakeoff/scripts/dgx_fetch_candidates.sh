#!/bin/bash
# Pre-download the two candidates' weights into the DGX's shared HF cache, as infra asked (2026-12-10): inside the
# vLLM image (no hf CLI on the host), as the cache's owner, one at a time, at the pinned revisions. Must end before
# prod's nightly (23:30Z); prints du -sh of each snapshot at the end. Run from the X3: scripts/dgx_fetch_candidates.sh
set -u
ssh -o ConnectTimeout=10 -o BatchMode=yes markodragoljevic@dgx-llm-1 bash -s <<'EOF'
set -u
for spec in xiaomi-research/MiLMMT-46-12B-v1.0@a27dbbb37142ff076990820a1c9f0827beb5d6ea \
            NiuTrans/LMT-60-8B@c77b9bf3b01db78174e7be3ec1d4927e3a0454f7; do
  repo=${spec%@*}; rev=${spec#*@}
  echo "== $repo @ $rev $(date -u +%T)"
  docker run --rm --user "$(id -u):$(id -g)" -e HF_HOME=/opt/llm-models/huggingface \
    -v /opt/llm-models/huggingface:/opt/llm-models/huggingface --entrypoint hf nvcr.io/nvidia/vllm:26.05-py3 \
    download "$repo" --revision "$rev" 2>&1 | tail -n 3 || { echo "FAILED: $repo"; exit 1; }
done
for d in models--xiaomi-research--MiLMMT-46-12B-v1.0 models--NiuTrans--LMT-60-8B; do
  du -sh /opt/llm-models/huggingface/hub/$d/snapshots/* 2>&1
  du -shL /opt/llm-models/huggingface/hub/$d/snapshots/* 2>&1
done
echo "done $(date -u +%T)"
EOF
