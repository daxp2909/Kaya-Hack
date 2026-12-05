"""SiteEye demo: run all four sample scenarios and print the JSON reports.

Run from the project root:  python demo/run_demo.py

Scenarios (sample project: Project Alpha — Data Center, Mumbai):
  1. photo_gate_generator.jpg  vs DLV-001 -> MATCHED (generator matches PO-1042)
  2. photo_gate_switchgear.jpg vs DLV-002 -> MISMATCH (wrong model delivered)
  3. photo_gate_partial.jpg    vs DLV-001 -> PARTIAL (AMF panel missing)
  4. photo_plantroom_chiller.jpg in L3-PLANT -> FLAGGED (planned for L4-PLANT)

No API key needed: runs in demo mode using built-in scene descriptions.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agent import verify_delivery, verify_placement  # noqa: E402

PHOTOS = Path(__file__).resolve().parent.parent / "data" / "photos"

SCENARIOS = [
    ("1. Clean delivery — generator + AMF panel match the order",
     lambda: verify_delivery(str(PHOTOS / "photo_gate_generator_panel.jpg"), "DLV-001")),
    ("2. Wrong model delivered — switchgear mismatch",
     lambda: verify_delivery(str(PHOTOS / "photo_gate_switchgear.jpg"), "DLV-002")),
    ("3. Short delivery — AMF panel missing",
     lambda: verify_delivery(str(PHOTOS / "photo_gate_partial.jpg"), "DLV-001")),
    ("4. Wrong room — 500 TR chiller on the 3rd floor (planned for 4th)",
     lambda: verify_placement(str(PHOTOS / "photo_plantroom_chiller.jpg"), "L3-PLANT")),
]


def main() -> None:
    for title, run in SCENARIOS:
        print("=" * 78)
        print(title)
        print("=" * 78)
        print(json.dumps(run(), indent=2, ensure_ascii=False))
        print()


if __name__ == "__main__":
    main()
