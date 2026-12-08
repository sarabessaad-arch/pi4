"""
Local review screen for TuniAI images.

Open http://127.0.0.1:8765
Decisions are appended to metadata/human_review_decisions.csv.
Original dataset files are not modified.
Nothing is marked human-verified until you press a button.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import pandas as pd

OUTPUT = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset")
DECISIONS = OUTPUT / "metadata" / "human_review_decisions.csv"
HOST, PORT = "127.0.0.1", 8765

CATEGORIES = {
    "jewelry": ["fibula", "necklace", "bracelet", "earring", "pendant", "ring", "headpiece", "ankle_bracelet", "brooch", "pectoral", "diadem", "chain", "amulet", "other_jewelry"],
    "costumes": ["female_costume", "male_costume", "headwear", "footwear", "accessory", "bridal", "other_costume"],
    "carpets_textiles": ["knotted_carpet", "mergoum", "klim", "embroidery", "woven_textile", "blanket", "other_textile"],
    "pottery_ceramics": ["traditional_pottery", "figurine", "tile", "glazed_ceramic", "other_pottery"],
    "basketry": ["basket", "mat", "fan", "other_basketry"],
    "leatherwork": ["bag", "saddle", "shoe", "other_leather"],
    "woodwork": ["carved_wood", "turned_wood", "domestic_utensil", "furniture", "other_wood"],
    "metalwork": ["copperware", "ironwork", "tinware", "other_metal"],
}


def load_queue() -> list[dict]:
    done = set()
    if DECISIONS.exists():
        previous = pd.read_csv(DECISIONS)
        done = set(previous.image_path.astype(str))
    items = []

    def add(row: dict, priority: int) -> None:
        path = str(row.get("image_path") or "")
        if not path or path in done or any(item["image_path"] == path for item in items):
            return
        if not (OUTPUT / path).exists():
            return
        row["priority"] = priority
        items.append(row)

    targeted = OUTPUT / "processed" / "targeted_weak_candidates.csv"
    if targeted.exists():
        for record in pd.read_csv(targeted).to_dict(orient="records"):
            add({
                "image_id": str(record.get("sha256", ""))[:12],
                "image_path": record.get("local_path"),
                "category": record.get("proposed_category"),
                "subcategory": record.get("proposed_subcategory"),
                "designation": record.get("source_title") or record.get("object_name"),
                "source": record.get("source_page"),
                "license": record.get("license_short_name"),
                "split": "targeted_candidate",
                "current_note": f"{record.get('craft_type')} | {record.get('repository')} | {record.get('tunisia_evidence')}. Not human-verified.",
                "pool": "targeted_weak",
            }, 0)

    pending = OUTPUT / "metadata" / "needs_confirmation.csv"
    if pending.exists():
        for record in pd.read_csv(pending).to_dict(orient="records"):
            add({
                "image_id": f"PEND{int(record.get('sheet_index', 0)):03d}",
                "image_path": record.get("local_path"),
                "category": record.get("category"),
                "subcategory": record.get("subcategory"),
                "designation": record.get("commons_title"),
                "source": record.get("source_page"),
                "license": record.get("license_short_name"),
                "split": "pending_confirmation",
                "current_note": record.get("review_note"),
                "pool": "commons_pending",
            }, 0)

    weak = OUTPUT / "processed" / "weak_category_candidates.csv"
    if weak.exists():
        for record in pd.read_csv(weak).to_dict(orient="records"):
            add({
                "image_id": str(record.get("sha256", ""))[:12],
                "image_path": record.get("local_path"),
                "category": record.get("proposed_category"),
                "subcategory": record.get("proposed_subcategory"),
                "designation": record.get("commons_title"),
                "source": record.get("source_page"),
                "license": record.get("license_short_name"),
                "split": "new_weak_candidate",
                "current_note": "Open-license candidate. Not verified.",
                "pool": "weak_candidate",
            }, 1)

    enriched = pd.read_csv(OUTPUT / "processed" / "tuniai_enriched_dataset.csv")
    by_craft = enriched.set_index("craft_id").to_dict(orient="index")
    sources = pd.read_csv(OUTPUT / "metadata" / "sources_metadata_inventory.csv")
    by_source = sources.drop_duplicates("craft_id").set_index("craft_id").to_dict(orient="index")
    approved = pd.read_csv(OUTPUT / "metadata" / "approved_commons.csv") if (OUTPUT / "metadata" / "approved_commons.csv").exists() else pd.DataFrame()
    by_path = {}
    if len(approved) and "local_path" in approved.columns:
        by_path = approved.drop_duplicates("local_path").set_index("local_path").to_dict(orient="index")

    for split_name, priority in (("val", 2), ("test", 2), ("train", 3)):
        frame = pd.read_csv(OUTPUT / "processed" / f"final_{split_name}.csv")
        for record in frame.to_dict(orient="records"):
            craft = str(record.get("craft_id") or "")
            cultural = by_craft.get(craft, {})
            source = by_source.get(craft, {})
            commons = by_path.get(record.get("image_path"), {})
            add({
                "image_id": record.get("image_id"),
                "image_path": record.get("image_path"),
                "category": record.get("category"),
                "subcategory": record.get("subcategory"),
                "designation": cultural.get("designation_fr") or record.get("object_type") or commons.get("commons_title"),
                "source": source.get("source_title") or commons.get("source_page") or record.get("record_origin"),
                "license": record.get("license_status"),
                "split": split_name,
                "current_note": cultural.get("description_fr") or "",
                "pool": record.get("pool"),
            }, priority)
    items.sort(key=lambda item: (item["priority"], str(item["image_id"])))
    return items


def pending_queue() -> list[dict]:
    return load_queue()

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>TuniAI review</title>
<style>
body { font-family: Georgia, serif; margin: 0; background: #f4f1ea; color: #1c1c1c; }
main { display: grid; grid-template-columns: minmax(320px, 1fr) 360px; gap: 16px; padding: 16px; }
img { max-width: 100%; max-height: 78vh; background: #fff; }
button { font: inherit; margin: 4px 4px 0 0; padding: 8px 12px; }
#progress { padding: 12px 16px 0; }
label { display: block; margin-top: 8px; }
select, textarea { width: 100%; font: inherit; }
</style>
<div id="progress"></div>
<main>
  <img id="photo" alt="">
  <section>
    <h1 id="designation"></h1>
    <p id="meta"></p>
    <p id="note"></p>
    <label>Category <select id="category"></select></label>
    <label>Subcategory <select id="subcategory"></select></label>
    <label>Note <textarea id="comment" rows="3"></textarea></label>
    <button data-decision="approve">Approve (a)</button>
    <button data-decision="correct">Correct (c)</button>
    <button data-decision="uncertain">Uncertain (u)</button>
    <button data-decision="reject">Reject (r)</button>
    <p><button id="prev">Previous</button></p>
  </section>
</main>
<script>
const categories = %CATEGORIES%;
let items = [], index = 0;
const category = document.getElementById('category');
const subcategory = document.getElementById('subcategory');
function fillCategories(selected, sub) {
  category.innerHTML = Object.keys(categories).map(name => `<option>${name}</option>`).join('');
  category.value = selected || 'jewelry';
  fillSubs(sub);
}
function fillSubs(selected) {
  const names = categories[category.value] || [];
  subcategory.innerHTML = names.map(name => `<option>${name}</option>`).join('');
  if (selected) subcategory.value = selected;
}
category.onchange = () => fillSubs();
function show() {
  const item = items[index];
  if (!item) {
    document.getElementById('progress').textContent = 'Queue complete.';
    return;
  }
  document.getElementById('progress').textContent = `${index + 1} / ${items.length} · ${item.split} · ${item.pool}`;
  document.getElementById('photo').src = '/media/' + encodeURI(item.image_path);
  document.getElementById('designation').textContent = item.designation || '(no designation)';
  document.getElementById('meta').textContent = `${item.category} / ${item.subcategory} · ${item.license || ''} · ${item.source || ''}`;
  document.getElementById('note').textContent = item.current_note || '';
  fillCategories(item.category, item.subcategory);
  document.getElementById('comment').value = '';
}
async function save(decision) {
  const item = items[index];
  await fetch('/api/decision', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({
    image_id: item.image_id, image_path: item.image_path, original_category: item.category,
    original_subcategory: item.subcategory, decision,
    category: category.value, subcategory: subcategory.value,
    note: document.getElementById('comment').value, split: item.split, source: item.source
  })});
  index += 1;
  show();
}
document.querySelectorAll('button[data-decision]').forEach(button => button.onclick = () => save(button.dataset.decision));
document.getElementById('prev').onclick = () => { index = Math.max(0, index - 1); show(); };
document.addEventListener('keydown', (event) => {
  const map = {a: 'approve', c: 'correct', u: 'uncertain', r: 'reject'};
  if (map[event.key]) save(map[event.key]);
});
fetch('/api/queue').then(response => response.json()).then(data => { items = data; show(); });
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            page = PAGE.replace("%CATEGORIES%", json.dumps(CATEGORIES))
            self.send(200, page.encode("utf-8"), "text/html; charset=utf-8")
            return
        if parsed.path == "/api/queue":
            self.send(200, json.dumps(pending_queue(), ensure_ascii=False).encode("utf-8"), "application/json")
            return
        if parsed.path.startswith("/media/"):
            relative = unquote(parsed.path[len("/media/"):])
            path = (OUTPUT / relative).resolve()
            if OUTPUT.resolve() not in path.parents and path != OUTPUT.resolve():
                self.send(403, b"no", "text/plain")
                return
            if not path.exists():
                self.send(404, b"missing", "text/plain")
                return
            kind = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
            self.send(200, path.read_bytes(), kind)
            return
        self.send(404, b"not found", "text/plain")

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/decision":
            self.send(404, b"not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        payload["reviewed_at"] = datetime.now(timezone.utc).isoformat()
        payload["reviewer"] = "human"
        payload["human_verified"] = payload.get("decision") in {"approve", "correct", "reject"}
        row = pd.DataFrame([payload])
        if DECISIONS.exists():
            row = pd.concat([pd.read_csv(DECISIONS), row], ignore_index=True)
        row.to_csv(DECISIONS, index=False, encoding="utf-8-sig")
        self.send(200, b'{"ok":true}', "application/json")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Review at http://{HOST}:{PORT}  ({len(pending_queue())} images waiting)")
    server.serve_forever()


if __name__ == "__main__":
    main()
