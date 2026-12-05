# SiteEye — Amber's eyes on the job site

**Kaya AI Grand Challenge (India Edition 2) · Track 02: Contextual Intelligence**

Amber knows every purchase order, delivery, schedule and submittal — but she
can't see the job site. SiteEye joins what the site shows (a phone photo) with
what the systems know (POs, delivery records, the site plan), and returns a
structured verdict a superintendent can act on in seconds.

## The problem

Hundreds of small checks happen every day on a mission-critical site, made
from memory and phone calls:

- A delivery is unloaded at the gate and signed for — only later does someone
  find two items short against the order.
- A 500 TR chiller meant for the 4th-floor plant room gets bolted in on the
  3rd floor. Nobody notices until it's installed.
- A vendor delivers the wrong model of switchgear. The paperwork says one
  thing; the nameplate says another.

Every one of these slips costs rework, delay or money. SiteEye catches them
at the moment they happen — with a photo.

## What it does

| Tool | Question it answers | Output |
|---|---|---|
| `verify_delivery` | Is what arrived what we ordered? | Per order line: **matched / mismatched / missing / unexpected**, with the PO line cited |
| `verify_placement` | Does this equipment belong in this room? | **correct / wrong placement** — names the room it *is* planned for |
| `list_expected_deliveries` | What is due at the gate? | Delivery records with PO, gate, laydown area |
| `get_site_plan` | What goes where? | Rooms and planned equipment |

Every answer carries a **confidence score** and a **human_review_required**
flag. When the agent can't match something, it **flags it rather than
guessing** — exactly what the challenge asks for.

## How it works

```
photo ──► vision model (reads) ──► observed equipment + model numbers
                                        │
project data (POs, deliveries, site plan) ▼
                              matcher (decides, pure code)
                                        │
                                        ▼
                              JSON report: verdict + sources + confidence
```

**The model reads; code decides.** The vision model only extracts what's in
the photo. All comparisons, verdicts and confidence scores are computed in
deterministic Python (`src/matcher.py`), so every finding can be traced to
an order line or a site-plan room.

**Confidence is built from evidence, not asked of the model:**
- exact type + model match → 0.95
- type matches, model differs → 0.85, human review
- model unreadable → 0.60, human review
- expected item not seen → 0.80, human review
- seen but not expected → 0.50, human review

Anything below 0.85 is handed to a person.

## How to test it

**Requirements:** Python 3.10+, pip. That's it for demo mode.

```bash
# 1. Install
pip install -r requirements.txt

# 2. Run the four end-to-end scenarios (no API key needed)
python demo/run_demo.py

# 3. Open the web UI — upload a photo, get the verdict card
python -m src.webapp            # then open http://localhost:8000

# 4. See Amber call SiteEye over MCP (the Kaya integration)
python demo/amber_client.py

# 5. Run the unit tests
python tests/test_matcher.py
```

**Expected output:** four JSON reports with verdicts `MATCHED`, `MISMATCH`,
`PARTIAL`, `FLAGGED` — one per scenario. The Amber client demo shows Amber
connecting to SiteEye, calling `verify_delivery`, and escalating the mismatch.

**Live vision mode (optional):** to analyse *any* photo with a real vision
model, add one key to `.env` (see `.env.example`): `ANTHROPIC_API_KEY` or
`OPENAI_API_KEY`. Without a key, demo mode uses built-in scene descriptions
for the sample photos.

## Setup

```bash
pip install -r requirements.txt
```

**Demo mode (no API key, no cost):** runs against the sample photos using
built-in scene descriptions. Good for the demo video and for judges without
a key.

```bash
python demo/run_demo.py          # all four scenarios, JSON reports
```

**Live vision mode:** add one key to `.env` (see `.env.example`):

```bash
ANTHROPIC_API_KEY=sk-ant-...   # Claude vision (recommended)
# or
OPENAI_API_KEY=sk-...          # GPT-4o vision
```

Then any photo works — `verify_delivery("path/to/photo.jpg", "DLV-001")`.

**MCP server (how Amber calls SiteEye):**

```bash
python -m src.mcp_server
```

Exposes the four tools above over MCP (stdio). Point any MCP client at it.

## Sample project data

`data/` contains a realistic sample project — **Project Alpha, a data center
in Mumbai** — created by the team for this challenge (all vendors, models and
quantities are fictional sample data; photos are AI-generated, no real people):

- `purchase_orders.json` — 4 POs (generator, switchgear, chiller, UPS)
- `delivery_notes.json` — expected deliveries with gate + laydown area
- `site_plan.json` — which equipment is planned for which room
- `photos/` — 4 site photos covering the four verdicts: clean match, wrong
  model, short delivery, wrong room

## Models, cost and speed

| Mode | Model | Cost / run | Speed |
|---|---|---|---|
| Demo | built-in scene descriptions | $0.00 | < 50 ms |
| Live (recommended) | Claude Sonnet 4.5 (vision) | ≈ $0.02 / photo | ≈ 2–4 s |
| Live (alternative) | GPT-4o (vision) | ≈ $0.015 / photo | ≈ 2–4 s |

Matching itself is local Python — no model calls, no cost.

## Privacy & safety

- No real people are tracked or recorded. Sample photos are AI-generated;
  the agent only reads equipment, labels and locations.
- The agent never signs off a delivery: mismatches and low-confidence items
  are flagged for a human, with the exact order line cited.

## Project layout

```
siteeye/
├── README.md
├── requirements.txt
├── .env.example
├── data/                  # sample project: POs, deliveries, site plan, photos
├── src/
│   ├── models.py          # data loaders + report schema
│   ├── vision.py          # photo -> observed equipment (Claude / GPT-4o / demo)
│   ├── matcher.py         # observed vs expected -> verdicts (pure code)
│   ├── agent.py           # verify_delivery / verify_placement (+ optional Supabase log)
│   ├── mcp_server.py      # MCP tools for Amber
│   └── webapp.py          # phone-style web UI (upload a photo -> verdict card)
├── demo/
│   ├── run_demo.py        # four end-to-end scenarios
│   └── amber_client.py    # Amber calling SiteEye over MCP
├── supabase/
│   └── schema.sql         # optional verification_reports table
└── tests/
    └── test_matcher.py    # unit tests for the matcher
```

## Why this fits Kaya

Amber already holds the project graph — every PO, delivery and schedule.
SiteEye gives her the one sense she's missing: **sight**. A photo at the gate
becomes a verified record in the same project graph, with the order line it
matched and the confidence behind it. No new hardware, no new app — a phone
camera and an MCP call.
