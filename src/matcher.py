"""Matching logic: compare what the photo shows against the project data.

Deliberately pure code — no model calls. The vision model *reads*; this
module *decides*. Every verdict is deterministic and traceable.

Confidence rules (built from evidence, not asked of the model):
  - exact type + model match            -> 0.95, matched
  - type matches, model differs         -> 0.85, mismatched, human review
  - type matches, model unreadable      -> 0.60, needs_review
  - expected item not seen in photo     -> 0.80, missing, human review
  - seen in photo, not expected         -> 0.50, unexpected, human review
Anything below 0.85 is handed to a person (needs_review=True).
"""

from __future__ import annotations

import re

from . import models

HUMAN_REVIEW_THRESHOLD = 0.85


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _type_match(a: str, b: str) -> bool:
    """Loose equipment-type match: shared key words (generator, chiller...)."""
    keywords = ["generator", "switchgear", "chiller", "ups", "transformer",
                "panel", "pump", "ahu", "compressor"]
    na, nb = _norm(a), _norm(b)
    if na and nb and (na in nb or nb in na):
        return True
    return any(k in na and k in nb for k in keywords)


def _find_observed(observed: list[dict], expected: dict) -> dict | None:
    for obs in observed:
        if _type_match(obs.get("type", ""), expected.get("description", "")):
            return obs
    return None


def match_delivery(observed: list[dict], delivery: dict) -> list[dict]:
    """Match observed items against a delivery's expected items."""
    items: list[dict] = []
    po_id = delivery["po_id"]

    for i, exp in enumerate(delivery["expected_items"], start=1):
        source = f"{po_id} line {i} (delivery {delivery['delivery_id']})"
        obs = _find_observed(observed, exp)

        if obs is None:
            items.append({
                "observed": None,
                "status": "missing",
                "expected": f"{exp['description']} — {exp['model']} × {exp['qty']}",
                "source": source,
                "confidence": 0.80,
                "needs_review": True,
                "notes": "Expected on this delivery but not visible in the photo. "
                         "Confirm whether it is still on the truck, in another crate, "
                         "or short-shipped before signing the delivery note.",
            })
            continue

        obs_model = obs.get("model")
        if obs_model and _norm(obs_model) == _norm(exp["model"]):
            items.append({
                "observed": f"{obs['type']} — {obs_model} × {obs.get('qty', 1)}",
                "status": "matched",
                "expected": f"{exp['description']} — {exp['model']} × {exp['qty']}",
                "source": source,
                "confidence": 0.95,
                "needs_review": False,
                "notes": "Model number read from the photo matches the order line exactly.",
            })
        elif obs_model:
            items.append({
                "observed": f"{obs['type']} — {obs_model} × {obs.get('qty', 1)}",
                "status": "mismatched",
                "expected": f"{exp['description']} — {exp['model']} × {exp['qty']}",
                "source": source,
                "confidence": 0.85,
                "needs_review": True,
                "notes": f"Photo shows model {obs_model} but the order line specifies "
                         f"{exp['model']}. Do NOT sign for this delivery until the "
                         "vendor confirms the substitution in writing.",
            })
        else:
            items.append({
                "observed": f"{obs['type']} — model unreadable",
                "status": "needs_review",
                "expected": f"{exp['description']} — {exp['model']} × {exp['qty']}",
                "source": source,
                "confidence": 0.60,
                "needs_review": True,
                "notes": "Equipment type matches but the model label could not be read "
                         "from this photo. Ask for a close-up of the nameplate.",
            })

    # Anything in the photo that was not expected on this delivery.
    for obs in observed:
        if not any(_type_match(obs.get("type", ""), e["description"])
                   for e in delivery["expected_items"]):
            items.append({
                "observed": f"{obs['type']} — {obs.get('model') or 'model unreadable'}",
                "status": "unexpected",
                "expected": None,
                "source": f"Photo: {obs.get('location', 'site')}",
                "confidence": 0.50,
                "needs_review": True,
                "notes": "Visible in the photo but not on this delivery's order lines. "
                         "Check whether it belongs to another PO before accepting it.",
            })

    return items


def match_placement(observed: list[dict], room: dict) -> list[dict]:
    """Check whether observed equipment belongs in the given room."""
    items: list[dict] = []
    planned_models = {e["model"].strip().lower() for e in room["planned_equipment"]}

    for obs in observed:
        obs_model = (obs.get("model") or "").strip()
        obs_label = f"{obs['type']} — {obs_model or 'model unreadable'}"
        source = f"Site plan: {room['room_id']} ({room['name']})"

        if obs_model and obs_model.lower() in planned_models:
            items.append({
                "observed": obs_label,
                "status": "correct_placement",
                "expected": f"Planned in {room['name']}",
                "source": source,
                "confidence": 0.95,
                "needs_review": False,
                "notes": "Equipment matches the site plan for this room.",
            })
            continue

        correct_room = models.find_room_for_model(obs_model) if obs_model else None
        if correct_room:
            items.append({
                "observed": obs_label,
                "status": "wrong_placement",
                "expected": f"Planned in {correct_room['name']} ({correct_room['room_id']})",
                "source": source,
                "confidence": 0.90,
                "needs_review": True,
                "notes": f"This unit is planned for {correct_room['name']}, not "
                         f"{room['name']}. Moving it now is cheap; moving it after "
                         "installation means rework, re-testing and delay.",
            })
        else:
            items.append({
                "observed": obs_label,
                "status": "needs_review",
                "expected": None,
                "source": source,
                "confidence": 0.60,
                "needs_review": True,
                "notes": "Could not confirm this equipment against the site plan. "
                         "Check the drawing and the delivery record before installation.",
            })

    return items


def verdict_for(items: list[dict]) -> str:
    statuses = {i["status"] for i in items}
    if statuses == {"matched"} or statuses == {"correct_placement"}:
        return "MATCHED"
    if "mismatched" in statuses:
        return "MISMATCH"
    if "missing" in statuses:
        return "PARTIAL"
    if "wrong_placement" in statuses or "unexpected" in statuses:
        return "FLAGGED"
    return "FLAGGED"
