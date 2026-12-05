"""SiteEye agent: orchestrate vision + matching into a structured report.

Two public entry points (also exposed as MCP tools in mcp_server.py):
  - verify_delivery(photo_path, delivery_id)
  - verify_placement(photo_path, room_id)

Every report follows the schema documented in models.py: verdict, per-item
status with source citation and confidence, human_review_required, and the
model / cost / response-time metadata the hackathon requires.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request

from . import matcher, models
from .vision import describe_photo


def _log_report(report: dict) -> None:
    """Optionally persist the report to Supabase (if configured).

    Best-effort only: logging must never break or slow down verification.
    Set SUPABASE_URL + SUPABASE_ANON_KEY (or SUPABASE_SERVICE_KEY) in .env
    and run supabase/schema.sql once. Without them, this is a no-op.
    """
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not key:
        return
    try:
        payload = {
            "tool": report["tool"],
            "verdict": report["verdict"],
            "summary": report["summary"],
            "report": report,
        }
        req = urllib.request.Request(
            f"{url.rstrip('/')}/rest/v1/verification_reports",
            data=json.dumps(payload).encode(),
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            method="POST",
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass  # never let logging break verification


def _report(tool: str, verdict: str, items: list[dict], summary: str,
            model_used: str, cost: float, elapsed_ms: float) -> dict:
    return {
        "tool": tool,
        "verdict": verdict,
        "summary": summary,
        "items": items,
        "human_review_required": any(i["needs_review"] for i in items),
        "model_used": model_used,
        "cost_estimate_usd": cost,
        "response_time_ms": int(elapsed_ms),
    }


def _summarise_delivery(verdict: str, items: list[dict], delivery: dict) -> str:
    n = len(items)
    if verdict == "MATCHED":
        return (f"Delivery {delivery['delivery_id']} ({delivery['po_id']}) verified: "
                f"all {n} expected item(s) match the order lines.")
    flags = [i for i in items if i["needs_review"]]
    return (f"Delivery {delivery['delivery_id']} ({delivery['po_id']}) needs attention: "
            f"{len(flags)} of {n} item(s) flagged for a human to check.")


def _summarise_placement(verdict: str, items: list[dict], room: dict) -> str:
    if verdict == "MATCHED":
        return f"All equipment in {room['name']} matches the site plan."
    flags = [i for i in items if i["needs_review"]]
    return (f"{len(flags)} item(s) in {room['name']} need attention "
            "before installation proceeds.")


def verify_delivery(photo_path: str, delivery_id: str) -> dict:
    """Verify a delivery photo against the expected items for a delivery."""
    start = time.time()
    delivery = models.get_delivery(delivery_id)
    if delivery is None:
        raise ValueError(f"Unknown delivery_id: {delivery_id!r}")

    observed, model_used, cost = describe_photo(photo_path)
    items = matcher.match_delivery(observed, delivery)
    verdict = matcher.verdict_for(items)

    return _report(
        "verify_delivery", verdict, items,
        _summarise_delivery(verdict, items, delivery),
        model_used, cost, (time.time() - start) * 1000,
    )


def verify_placement(photo_path: str, room_id: str) -> dict:
    """Verify that equipment photographed in a room belongs there."""
    start = time.time()
    room = models.get_room(room_id)
    if room is None:
        raise ValueError(f"Unknown room_id: {room_id!r}")

    observed, model_used, cost = describe_photo(photo_path)
    items = matcher.match_placement(observed, room)
    verdict = matcher.verdict_for(items)

    report = _report(
        "verify_placement", verdict, items,
        _summarise_placement(verdict, items, room),
        model_used, cost, (time.time() - start) * 1000,
    )
    _log_report(report)
    return report
