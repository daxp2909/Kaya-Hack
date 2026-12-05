"""Vision layer: turn a site photo into structured equipment observations.

Three modes, in order of preference:
  1. Anthropic Claude vision  (ANTHROPIC_API_KEY set)
  2. OpenAI GPT-4o vision     (OPENAI_API_KEY set)
  3. DEMO MODE                (no key) — built-in scene descriptions for the
     sample photos in data/photos/. No API calls, no cost. Clearly labelled
     in every report via model_used="demo-mode".

The vision model only *reads* the photo. All matching decisions are made in
code (src/matcher.py), so every verdict can be traced.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

VISION_PROMPT = """You are a construction site inspector. Look at this photo and list EVERY
piece of equipment visible. For each item return:
- "type": equipment type and rating (e.g. "Diesel Generator 2000 kVA")
- "model": model number exactly as printed on any visible label, or null if unreadable
- "qty": how many units are visible
- "location": where in the photo/site it is (e.g. "Gate 2, Laydown Area A", "3rd Floor Plant Room")

Return ONLY a JSON array of objects. No other text. If you cannot read a model
number, set it to null — never guess one."""

# Built-in scene descriptions for the sample photos (demo mode only).
DEMO_SCENES: dict[str, list[dict]] = {
    "photo_gate_generator_panel.jpg": [
        {"type": "Diesel Generator 2000 kVA", "model": "Kirloskar KGC-2000",
         "qty": 1, "location": "Gate 2, Laydown Area A"},
        {"type": "AMF Panel 2000 kVA", "model": "Kirloskar AMF-2000",
         "qty": 1, "location": "Gate 2, Laydown Area A"},
    ],
    "photo_gate_switchgear.jpg": [
        {"type": "Switchgear 11kV 2500A", "model": "Siemens 8DJ22",
         "qty": 2, "location": "Gate 2, Laydown Area A"},
    ],
    "photo_plantroom_chiller.jpg": [
        {"type": "Chiller 500 TR", "model": "Daikin DWSC-050",
         "qty": 1, "location": "3rd Floor Plant Room"},
    ],
    "photo_gate_partial.jpg": [
        {"type": "Diesel Generator 2000 kVA", "model": "Kirloskar KGC-2000",
         "qty": 1, "location": "Gate 2, Laydown Area A"},
    ],
}

# Rough per-image cost estimates (USD) for reporting.
COST_USD = {"claude-sonnet-4-5": 0.02, "gpt-4o": 0.015, "demo-mode": 0.0}


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def _describe_with_claude(path: Path) -> tuple[list[dict], str]:
    import anthropic  # lazy import — only needed in live mode

    model = os.environ.get("SITEYE_VISION_MODEL", "claude-sonnet-4-5")
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model=model,
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                              "data": _b64(path)}},
                {"type": "text", "text": VISION_PROMPT},
            ],
        }],
    )
    text = "".join(b.text for b in resp.content if hasattr(b, "text"))
    return json.loads(text), model


def _describe_with_openai(path: Path) -> tuple[list[dict], str]:
    from openai import OpenAI  # lazy import — only needed in live mode

    model = os.environ.get("SITEYE_VISION_MODEL", "gpt-4o")
    client = OpenAI()
    resp = client.chat.completions.create(
        model=model,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": VISION_PROMPT},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{_b64(path)}"}},
            ],
        }],
    )
    return json.loads(resp.choices[0].message.content), model


def describe_photo(photo_path: str | Path) -> tuple[list[dict], str, float]:
    """Return (observed_items, model_used, cost_estimate_usd) for a photo."""
    path = Path(photo_path)
    if not path.exists():
        raise FileNotFoundError(f"Photo not found: {path}")

    if os.environ.get("ANTHROPIC_API_KEY"):
        items, model = _describe_with_claude(path)
        return items, model, COST_USD.get(model, 0.02)
    if os.environ.get("OPENAI_API_KEY"):
        items, model = _describe_with_openai(path)
        return items, model, COST_USD.get(model, 0.015)

    # Demo mode: built-in scene description for the sample photos.
    items = DEMO_SCENES.get(path.name)
    if items is None:
        # Uploads arrive as temp files with random names, so fall back to
        # matching the image content against the bundled sample photos.
        key = _match_sample_by_content(path)
        if key is not None:
            items = DEMO_SCENES[key]
    if items is None:
        raise ValueError(
            f"No demo scene for '{path.name}' and no vision API key is set. "
            "Set ANTHROPIC_API_KEY or OPENAI_API_KEY to analyse new photos."
        )
    return items, "demo-mode", 0.0


def _match_sample_by_content(path: Path) -> str | None:
    """Identify which bundled sample photo an uploaded file is (demo mode)."""
    import hashlib

    target = hashlib.sha256(path.read_bytes()).hexdigest()
    for sample in (Path(__file__).resolve().parent.parent / "data" / "photos").iterdir():
        if sample.is_file() and hashlib.sha256(sample.read_bytes()).hexdigest() == target:
            return sample.name
    return None
