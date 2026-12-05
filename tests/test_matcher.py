"""Unit tests for the matcher (pure code — no model calls, no API keys).

Run:  python -m pytest tests/ -q     (or: python tests/test_matcher.py)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import matcher, models  # noqa: E402


def test_clean_delivery_matches():
    delivery = models.get_delivery("DLV-001")
    observed = [
        {"type": "Diesel Generator 2000 kVA", "model": "Kirloskar KGC-2000", "qty": 1},
        {"type": "AMF Panel 2000 kVA", "model": "Kirloskar AMF-2000", "qty": 1},
    ]
    items = matcher.match_delivery(observed, delivery)
    assert matcher.verdict_for(items) == "MATCHED"
    assert all(i["confidence"] == 0.95 for i in items)
    assert not any(i["needs_review"] for i in items)


def test_wrong_model_is_mismatch_and_flagged():
    delivery = models.get_delivery("DLV-002")
    observed = [{"type": "Switchgear 11kV 2500A", "model": "Siemens 8DJ22", "qty": 2}]
    items = matcher.match_delivery(observed, delivery)
    assert matcher.verdict_for(items) == "MISMATCH"
    assert items[0]["status"] == "mismatched"
    assert items[0]["needs_review"] is True
    assert "PO-1043" in items[0]["source"]


def test_missing_item_is_partial():
    delivery = models.get_delivery("DLV-001")
    observed = [{"type": "Diesel Generator 2000 kVA", "model": "Kirloskar KGC-2000", "qty": 1}]
    items = matcher.match_delivery(observed, delivery)
    assert matcher.verdict_for(items) == "PARTIAL"
    missing = [i for i in items if i["status"] == "missing"]
    assert len(missing) == 1 and missing[0]["needs_review"] is True


def test_unreadable_model_needs_review():
    delivery = models.get_delivery("DLV-001")
    observed = [{"type": "Diesel Generator 2000 kVA", "model": None, "qty": 1}]
    items = matcher.match_delivery(observed, delivery)
    assert items[0]["status"] == "needs_review"
    assert items[0]["confidence"] == 0.60


def test_unexpected_item_is_flagged():
    delivery = models.get_delivery("DLV-002")
    observed = [
        {"type": "Switchgear 11kV 2500A", "model": "Siemens 8DJ20", "qty": 2},
        {"type": "Transformer 2.5 MVA", "model": "Unknown", "qty": 1},
    ]
    items = matcher.match_delivery(observed, delivery)
    assert any(i["status"] == "unexpected" for i in items)
    assert matcher.verdict_for(items) == "FLAGGED"


def test_wrong_room_is_flagged_with_correct_room():
    room = models.get_room("L3-PLANT")
    observed = [{"type": "Chiller 500 TR", "model": "Daikin DWSC-050", "qty": 1}]
    items = matcher.match_placement(observed, room)
    assert items[0]["status"] == "wrong_placement"
    assert "L4-PLANT" in items[0]["expected"]
    assert items[0]["needs_review"] is True


def test_correct_room_matches():
    room = models.get_room("L4-PLANT")
    observed = [{"type": "Chiller 500 TR", "model": "Daikin DWSC-050", "qty": 1}]
    items = matcher.match_placement(observed, room)
    assert items[0]["status"] == "correct_placement"
    assert matcher.verdict_for(items) == "MATCHED"



def test_reports_log_hook_is_optional_and_safe():
    """Verification must work with no Supabase env vars configured."""
    import os
    from src import agent

    for var in ("SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_KEY"):
        os.environ.pop(var, None)

    report = agent.verify_delivery("data/photos/photo_gate_switchgear.jpg", "DLV-002")
    assert report["verdict"] == "MISMATCH"

    # A bogus Supabase URL must never break a verification.
    os.environ["SUPABASE_URL"] = "https://invalid.invalid"
    os.environ["SUPABASE_ANON_KEY"] = "fake-key"
    try:
        report = agent.verify_delivery("data/photos/photo_gate_switchgear.jpg", "DLV-002")
        assert report["verdict"] == "MISMATCH"
    finally:
        for var in ("SUPABASE_URL", "SUPABASE_ANON_KEY"):
            os.environ.pop(var, None)

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"\n{len(tests)} tests passed.")
