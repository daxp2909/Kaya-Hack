"""Amber client demo: shows how Kaya's Amber calls SiteEye over MCP.

This simulates Amber (Kaya's procurement agent) connecting to SiteEye as an
MCP client — exactly how Amber would use SiteEye in production. Amber asks
SiteEye to verify a delivery photo, receives the structured report, and
decides what to do with it.

Run from the project root:  python demo/amber_client.py
No API key needed (demo mode).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent


async def main() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "src.mcp_server"],
        cwd=str(ROOT),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            print("Amber connected to SiteEye. Tools available:",
                  [t.name for t in tools.tools])
            print()

            # Amber needs to check a delivery that just arrived at Gate 2.
            print("Amber: 'SiteEye, verify this delivery photo against DLV-002.'")
            result = await session.call_tool(
                "verify_delivery",
                {"photo_path": "data/photos/photo_gate_switchgear.jpg",
                 "delivery_id": "DLV-002"},
            )
            report = json.loads(result.content[0].text)
            print(json.dumps(report, indent=2))
            print()

            # Amber interprets the structured report and acts.
            if report["human_review_required"]:
                print("Amber: 'SiteEye flagged a problem. I will NOT sign off this")
                print("       delivery. Escalating to the procurement manager with")
                print("       the cited order line, and drafting a clarification")
                print("       request to the vendor.'")
            else:
                print("Amber: 'Delivery verified. Updating the project graph and")
                print("       the delivery log — no human action needed.'")


if __name__ == "__main__":
    asyncio.run(main())
