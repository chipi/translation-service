#!/bin/bash
# The harness's record check over data/ (systems, datasets, goals): scripts/validate.sh
HERE="$(cd "$(dirname "$0")/.." && pwd)"; cd "${BAKEOFF_DATA:-$HERE/../../translation-bakeoff}" && exec .venv/bin/evh validate
