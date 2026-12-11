"""The dataset ids a goal names, space-separated: scripts/goal_datasets.py GOAL."""
import os
import sys
from pathlib import Path

import yaml

goal = yaml.safe_load((Path(os.environ.get("BAKEOFF_DATA") or Path(__file__).resolve().parents[3] / "translation-bakeoff") / "data" / "goals" / f"{sys.argv[1]}.yaml").read_text())
print(" ".join(d["dataset_id"] for d in goal["datasets"]))
