"""SiteEye MCP server — so Amber (or any MCP client) can call SiteEye directly.

Run:  python -m src.mcp_server        (from the project root)

Tools exposed:
  - verify_delivery(photo_path, delivery_id)
  - verify_placement(photo_path, room_id)
  - list_expected_deliveries()
  - get_site_plan()

Every tool returns structured JSON with verdict, per-item status, source
citations, confidence scores and a human_review_required flag.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import models
from .agent import verify_delivery as _verify_delivery
from .agent import verify_placement as _verify_placement

mcp = FastMCP("siteeye")


@mcp.tool()
def verify_delivery(photo_path: str, delivery_id: str) -> dict:
    """Verify a photo of a delivery against the expected items.

    Args:
        photo_path: path to a site photo (e.g. data/photos/photo_gate_generator.jpg)
        delivery_id: delivery to check against, e.g. "DLV-001" (see list_expected_deliveries)

    Returns a JSON report: verdict (MATCHED/PARTIAL/MISMATCH/FLAGGED), one entry
    per expected item with status, source (PO line), confidence, and whether a
    human must review it before signing the delivery note.
    """
    return _verify_delivery(photo_path, delivery_id)


@mcp.tool()
def verify_placement(photo_path: str, room_id: str) -> dict:
    """Check that equipment photographed in a room belongs in that room.

    Args:
        photo_path: path to a site photo of installed/staged equipment
        room_id: room the photo was taken in, e.g. "L3-PLANT" (see get_site_plan)

    Returns a JSON report flagging any equipment that is planned for a
    different room, with the correct room named.
    """
    return _verify_placement(photo_path, room_id)


@mcp.tool()
def list_expected_deliveries() -> dict:
    """List all expected deliveries (delivery_id, PO, gate, laydown area, items)."""
    return models.load_delivery_notes()


@mcp.tool()
def get_site_plan() -> dict:
    """Return the site plan: rooms and the equipment planned for each."""
    return models.load_site_plan()


if __name__ == "__main__":
    mcp.run()
