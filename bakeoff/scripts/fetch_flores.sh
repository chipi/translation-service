#!/usr/bin/env bash
# Downloads FLORES+ devtest for English and the five source languages at the pinned revision into .cache/flores/
# (gitignored; CC-BY-SA-4.0, gated). Needs a Hugging Face token whose account accepted the dataset's terms and, for a
# fine-grained token, "read access to public gated repos". data/dataset_sources/flores.py checks each file's sha256.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}"
REV=286d1e920e5ad8cf3a5bbbb5baac111d13d082de
mkdir -p .cache/flores
TOKEN=$(cat "${HF_TOKEN_FILE:-$HOME/.cache/huggingface/token}")
for l in eng_Latn spa_Latn ita_Latn por_Latn deu_Latn fra_Latn; do
  curl -sf -L -m 60 -K <(printf 'header = "Authorization: Bearer %s"\n' "$TOKEN") -o ".cache/flores/$l.jsonl" \
    "https://huggingface.co/datasets/openlanguagedata/flores_plus/resolve/$REV/devtest/$l.jsonl"
  echo "$l $(wc -l < ".cache/flores/$l.jsonl") lines"
done
