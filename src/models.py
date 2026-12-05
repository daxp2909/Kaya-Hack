"""SiteEye data models and loaders.

Loads the sample project data (purchase orders, delivery notes, site plan)
from data/ and provides the JSON report schema every SiteEye tool returns.
"""

from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _load(name: str) -> dict:
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def load_purchase_orders() -> dict:
    return _load("purchase_orders.json")


def load_delivery_notes() -> dict:
    return _load("delivery_notes.json")


def load_site_plan() -> dict:
    return _load("site_plan.json")


def get_delivery(delivery_id: str) -> dict | None:
    """Return one delivery record by ID, or None."""
    for d in load_delivery_notes()["deliveries"]:
        if d["delivery_id"] == delivery_id:
            return d
    return None


def get_room(room_id: str) -> dict | None:
    """Return one room from the site plan by ID, or None."""
    for r in load_site_plan()["rooms"]:
        if r["room_id"] == room_id:
            return r
    return None


def find_room_for_model(model: str) -> dict | None:
    """Return the room where a given equipment model is planned, or None."""
    model = (model or "").strip().lower()
    for room in load_site_plan()["rooms"]:
        for eq in room["planned_equipment"]:
            if eq["model"].strip().lower() == model:
                return room
    return None


# ---------------------------------------------------------------------------
# Report schema (every SiteEye tool returns this shape)
# ---------------------------------------------------------------------------
# {
#   "tool": "verify_delivery" | "verify_placement",
#   "verdict": "MATCHED" | "PARTIAL" | "MISMATCH" | "FLAGGED",
#   "summary": "one-line human summary",
#   "items": [
#     {
#       "observed": "what the photo shows",
#       "status": "matched" | "mismatched" | "missing" | "unexpected"
#                 | "correct_placement" | "wrong_placement" | "needs_review",
#       "expected": "what the project data says (or null)",
#       "source": "PO-1042 line 1" | "Site plan: L4-PLANT" | ...,
#       "confidence": 0.0-1.0,
#       "needs_review": true/false,
#       "notes": "explanation"
#     }
#   ],
#   "human_review_required": true/false,
#   "model_used": "claude-sonnet-4-5" | "gpt-4o" | "demo-mode",
#   "cost_estimate_usd": 0.02,
#   "response_time_ms": 3200
# }
