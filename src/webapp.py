"""SiteEye web app — a phone-style UI for the site engineer.

Upload a delivery photo, pick the delivery record, and get the verdict card.
Backed by the same agent code the MCP server uses, so the web UI and Amber
see identical verdicts.

Run:  python -m src.webapp        then open http://localhost:8000
"""

from __future__ import annotations

import base64
import json
import os
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import agent, models

ROOT = Path(__file__).resolve().parent.parent

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SiteEye — Amber's eyes on the job site</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: #0b0f14; color: #e6edf3; min-height: 100vh;
    display: flex; justify-content: center; padding: 24px 16px;
  }
  .phone {
    width: 100%; max-width: 460px; background: #11171e;
    border: 1px solid #1f2b36; border-radius: 20px; overflow: hidden;
    box-shadow: 0 24px 60px rgba(0,0,0,.55); align-self: flex-start;
  }
  header {
    padding: 18px 20px; border-bottom: 1px solid #1f2b36;
    background: linear-gradient(135deg, #12202c, #11171e);
  }
  header h1 { font-size: 17px; letter-spacing: .2px; }
  header h1 span { color: #38bdf8; }
  header p { font-size: 11.5px; color: #7d8b99; margin-top: 3px; }
  .body { padding: 18px 20px 24px; }

  .drop {
    border: 1.5px dashed #2b3b4a; border-radius: 12px; padding: 26px 16px;
    text-align: center; cursor: pointer; transition: .15s; background: #0d1319;
  }
  .drop:hover { border-color: #38bdf8; background: #0f1a24; }
  .drop .icon { font-size: 26px; }
  .drop .label { font-size: 13px; color: #a9b7c4; margin-top: 8px; }
  .drop .hint { font-size: 10.5px; color: #64748b; margin-top: 4px; }
  input[type=file] { display: none; }

  .thumb {
    width: 100%; height: 180px; object-fit: cover;
    border-radius: 12px; margin-top: 12px; border: 1px solid #1f2b36;
  }

  label.field { display: block; font-size: 11px; color: #8b9aa8;
    margin: 16px 0 6px; text-transform: uppercase; letter-spacing: .6px; }
  select, button {
    width: 100%; font: inherit; font-size: 13.5px; border-radius: 10px;
    border: 1px solid #2b3b4a; background: #0d1319; color: #e6edf3; padding: 11px 12px;
  }
  button.go {
    margin-top: 16px; border: none; cursor: pointer; font-weight: 600;
    background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff;
  }
  button.go:disabled { opacity: .5; cursor: not-allowed; }

  .verdict { margin-top: 20px; border-radius: 12px; padding: 16px;
    border: 1px solid #1f2b36; background: #0d1319; display: none; }
  .verdict.show { display: block; }
  .vc-head { display: flex; align-items: center; gap: 10px; }
  .pill { font-size: 11px; font-weight: 700; padding: 5px 11px;
    border-radius: 999px; letter-spacing: .4px; }
  .v-MATCHED  { background: #052e1c; color: #4ade80; border: 1px solid #166534; }
  .v-MISMATCH { background: #350f0f; color: #f87171; border: 1px solid #7f1d1d; }
  .v-PARTIAL  { background: #351f05; color: #fbbf24; border: 1px solid #92400e; }
  .v-FLAGGED  { background: #2b1050; color: #c084fc; border: 1px solid #6b21a8; }
  .summary { font-size: 12.5px; color: #a9b7c4; margin-top: 10px; line-height: 1.5; }

  .item { margin-top: 12px; padding: 12px; border-radius: 10px;
    background: #0a1015; border-left: 3px solid #334155; }
  .item.matched    { border-left-color: #22c55e; }
  .item.mismatched { border-left-color: #ef4444; }
  .item.missing    { border-left-color: #f59e0b; }
  .item.wrong_placement { border-left-color: #a855f7; }
  .item.needs_review { border-left-color: #f59e0b; }
  .item .row { font-size: 11.5px; color: #8b9aa8; margin-top: 3px; }
  .item .row b { color: #cbd5e1; font-weight: 500; }
  .item .note { font-size: 11.5px; color: #94a3b8; margin-top: 8px; line-height: 1.45; }
  .src { font-size: 10.5px; color: #38bdf8; margin-top: 7px; }

  .conf { display: flex; align-items: center; gap: 8px; margin-top: 9px; }
  .bar { flex: 1; height: 4px; background: #1e2b38; border-radius: 999px; overflow: hidden; }
  .bar i { display: block; height: 100%; border-radius: 999px; }
  .conf span { font-size: 10.5px; color: #7d8b99; font-variant-numeric: tabular-nums; }

  .review { margin-top: 16px; padding: 12px; border-radius: 10px;
    background: #351f05; border: 1px solid #92400e;
    font-size: 12px; color: #fbbf24; line-height: 1.5; }
  .meta { margin-top: 14px; font-size: 10.5px; color: #64748b; line-height: 1.7; }
  .err { color: #f87171; font-size: 12.5px; margin-top: 14px; }
  .spin { display: inline-block; width: 12px; height: 12px; border: 2px solid #64748b;
    border-top-color: #fff; border-radius: 50%; animation: s .7s linear infinite;
    vertical-align: -1px; margin-right: 6px; }
  @keyframes s { to { transform: rotate(360deg); } }
</style>
</head>
<body>
<div class="phone">
  <header>
    <h1>Site<span>Eye</span></h1>
    <p>Amber's eyes on the job site · Track 02</p>
  </header>
  <div class="body">

    <div class="drop" id="drop">
      <div class="icon">📷</div>
      <div class="label">Take or upload a site photo</div>
      <div class="hint">JPG or PNG · gate delivery or plant room</div>
    </div>
    <input type="file" id="file" accept="image/*">
    <img id="thumb" class="thumb" style="display:none">

    <label class="field">What are you checking?</label>
    <select id="mode">
      <option value="delivery">Delivery at the gate</option>
      <option value="placement">Equipment placement in a room</option>
    </select>

    <label class="field" id="targetLabel">Delivery record</label>
    <select id="target"></select>

    <button class="go" id="go" disabled>Verify with SiteEye</button>
    <div id="out"></div>
  </div>
</div>

<script>
const DELIVERIES = __DELIVERIES__;
const ROOMS = __ROOMS__;

const fileInput = document.getElementById('file');
const drop = document.getElementById('drop');
const thumb = document.getElementById('thumb');
const go = document.getElementById('go');
const out = document.getElementById('out');
const mode = document.getElementById('mode');
const target = document.getElementById('target');
const targetLabel = document.getElementById('targetLabel');
let pickedFile = null;

function fillTargets() {
  target.innerHTML = '';
  const list = mode.value === 'delivery' ? DELIVERIES : ROOMS;
  for (const [id, name] of list) {
    const o = document.createElement('option');
    o.value = id; o.textContent = id + ' — ' + name;
    target.appendChild(o);
  }
  targetLabel.textContent = mode.value === 'delivery' ? 'Delivery record' : 'Room';
}
mode.addEventListener('change', fillTargets);
fillTargets();

drop.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', e => {
  const f = e.target.files[0];
  if (!f) return;
  pickedFile = f;
  thumb.src = URL.createObjectURL(f);
  thumb.style.display = 'block';
  drop.querySelector('.label').textContent = f.name;
  go.disabled = false;
});

function confColor(c) {
  if (c >= 0.9) return '#22c55e';
  if (c >= 0.75) return '#f59e0b';
  return '#ef4444';
}

go.addEventListener('click', async () => {
  if (!pickedFile) return;
  go.disabled = true;
  out.innerHTML = '<div class="meta"><span class="spin"></span>SiteEye is reading the photo…</div>';

  const fd = new FormData();
  fd.append('photo', pickedFile);
  fd.append('mode', mode.value);
  fd.append('target', target.value);

  try {
    const res = await fetch('/api/verify', { method: 'POST', body: fd });
    const r = await res.json();
    if (r.error) { out.innerHTML = '<div class="err">' + r.error + '</div>'; go.disabled = false; return; }
    render(r);
  } catch (err) {
    out.innerHTML = '<div class="err">Request failed: ' + err.message + '</div>';
  }
  go.disabled = false;
});

function render(r) {
  let html = '<div class="verdict show">';
  html += '<div class="vc-head"><span class="pill v-' + r.verdict + '">' + r.verdict + '</span></div>';
  html += '<div class="summary">' + r.summary + '</div>';

  for (const it of r.items) {
    html += '<div class="item ' + it.status + '">';
    html += '<div class="row"><b>' + (it.observed || 'not visible') + '</b></div>';
    if (it.expected) html += '<div class="row">expected: <b>' + it.expected + '</b></div>';
    html += '<div class="src">source: ' + it.source + '</div>';
    const pct = Math.round(it.confidence * 100);
    html += '<div class="conf"><div class="bar"><i style="width:' + pct + '%;background:'
         + confColor(it.confidence) + '"></i></div><span>' + pct + '%</span></div>';
    html += '<div class="note">' + it.notes + '</div>';
    html += '</div>';
  }

  if (r.human_review_required) {
    html += '<div class="review">⚠️ Flagged for human review — SiteEye does not sign off '
         + 'deliveries it cannot verify. Escalate with the cited order line.</div>';
  } else {
    html += '<div class="review" style="background:#052e1c;border-color:#166534;color:#4ade80">'
         + '✓ Verified — safe to update the delivery record. No human action needed.</div>';
  }

  html += '<div class="meta">model: ' + r.model_used
       + ' · cost: $' + r.cost_estimate_usd.toFixed(4)
       + ' · ' + Math.round(r.response_time_ms) + ' ms</div>';
  html += '</div>';
  out.innerHTML = html;
}
</script>
</body>
</html>
"""


def _options():
    deliveries = [(d["delivery_id"], f'{d["po_id"]} · {d.get("gate", "")}')
                  for d in models.load_delivery_notes()["deliveries"]]
    rooms = [(r["room_id"], r["name"]) for r in models.load_site_plan()["rooms"]]
    return deliveries, rooms


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            deliveries, rooms = _options()
            html = (PAGE
                    .replace("__DELIVERIES__", json.dumps(deliveries))
                    .replace("__ROOMS__", json.dumps(rooms)))
            self._send(200, html.encode(), "text/html; charset=utf-8")
            return
        if path == "/healthz":
            self._send(200, json.dumps({"ok": True}).encode())
            return
        self._send(404, json.dumps({"error": "not found"}).encode())

    def do_POST(self):
        if urlparse(self.path).path != "/api/verify":
            self._send(404, json.dumps({"error": "not found"}).encode())
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            ctype = self.headers.get("Content-Type", "")
            boundary = ctype.split("boundary=")[-1].encode()
            fields, photo = _parse_multipart(raw, boundary)

            if not photo:
                self._send(400, json.dumps({"error": "No photo received."}).encode())
                return

            suffix = ".jpg"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(photo)
                tmp_path = tmp.name

            try:
                if fields.get("mode") == "placement":
                    report = agent.verify_placement(tmp_path, fields.get("target", ""))
                else:
                    report = agent.verify_delivery(tmp_path, fields.get("target", ""))
            finally:
                os.unlink(tmp_path)

            self._send(200, json.dumps(report).encode())
        except Exception as exc:  # surface a readable error to the UI
            self._send(400, json.dumps({"error": f"{type(exc).__name__}: {exc}"}).encode())


def _parse_multipart(raw: bytes, boundary: bytes):
    """Minimal multipart/form-data parser — one text field set + one file."""
    fields, photo = {}, None
    for part in raw.split(b"--" + boundary):
        if b'name="' not in part:
            continue
        head, _, body = part.partition(b"\r\n\r\n")
        name = head.split(b'name="')[1].split(b'"')[0].decode()
        body = body.rstrip(b"\r\n-")
        if name == "photo":
            photo = body
        else:
            fields[name] = body.decode(errors="replace").strip()
    return fields, photo


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = HTTPServer(("0.0.0.0", port), Handler)
    print(f"SiteEye web UI on http://localhost:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
