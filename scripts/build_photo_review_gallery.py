#!/usr/bin/env python3
"""Build the local, decision-persistent FABRIX photo review gallery."""
from __future__ import annotations

import csv
import html
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "assets/photos/recovered-photo-source-candidates.csv"
REVIEW_DIR = ROOT / "assets/photos/photo-review"
OUTPUT = REVIEW_DIR / "index.html"


def main() -> int:
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    rows = [row for row in rows if row.get("image_filename", "").strip()]
    missing = [row["image_filename"] for row in rows
               if not (REVIEW_DIR / row["image_filename"]).exists()]
    if missing:
        raise SystemExit(f"Missing review files: {', '.join(missing)}")

    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        row["candidate_key"] = f"{row['product_id']}::{row['image_filename']}"
        groups[row["product_id"]].append(row)
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    group_markup = []
    for product_id in sorted(groups, key=int):
        product_name = groups[product_id][0]["product_name"]
        cards = []
        for row in groups[product_id]:
            key = html.escape(row["candidate_key"], quote=True)
            filename = html.escape(row["image_filename"], quote=True)
            source = html.escape(row.get("source_page_url", ""), quote=True)
            cards.append(f"""
<article class="candidate" data-key="{key}" data-product="{html.escape(product_id)}">
  <img class="candidate-image" loading="lazy" src="{filename}" alt="Candidate for Product {html.escape(product_id)}">
  <div class="candidate-body">
    <div class="candidate-heading"><strong>Candidate</strong><code>{filename}</code></div>
    <dl>
      <dt>Photographer/creator</dt><dd>{html.escape(row.get("photographer", "") or "Not stated")}</dd>
      <dt>Platform</dt><dd>{html.escape(row.get("platform", ""))}</dd>
      <dt>Source page</dt><dd><a href="{source}" target="_blank" rel="noopener">Open source</a></dd>
      <dt>License</dt><dd>{html.escape(row.get("license_status", "NOT_VERIFIED"))}</dd>
    </dl>
    <div class="decision" role="group" aria-label="Review decision for Product {html.escape(product_id)}">
      <button type="button" data-decision="approved">APPROVE VISUAL MATCH</button>
      <button type="button" data-decision="rejected">REJECT</button>
      <button type="button" data-decision="better">NEEDS BETTER IMAGE</button>
    </div>
    <p class="saved-state" aria-live="polite">Not reviewed</p>
  </div>
</article>""")
        group_markup.append(f"""
<section class="product-group" data-product-group="{html.escape(product_id)}">
  <header class="product-header">
    <div><h2>Product {html.escape(product_id)} — {html.escape(product_name)}</h2>
    <p class="product-summary" data-summary-for="{html.escape(product_id)}"></p></div>
  </header>
  <div class="candidate-grid">{''.join(cards)}</div>
</section>""")

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FABRIX — Photo review decisions</title>
<style>
:root {{ color-scheme: light; --ink:#24211e; --muted:#706b65; --line:#ded8d0; --paper:#fff;
  --accent:#765548; --green:#28754b; --red:#a43d3d; --amber:#9b6817; }}
* {{ box-sizing:border-box }} body {{ margin:0; background:#f5f2ee; color:var(--ink);
  font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif }}
.toolbar {{ position:sticky; top:0; z-index:10; padding:18px 24px; background:#fff;
  border-bottom:1px solid var(--line); box-shadow:0 2px 12px #0000000d }}
.toolbar h1 {{ margin:0 0 5px; font-size:23px }} .notice {{ color:var(--muted); margin:0 0 14px }}
.controls {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center }}
select, .export {{ border:1px solid #bdb5ac; border-radius:6px; background:#fff; padding:9px 11px;
  font:inherit; cursor:pointer }} .export {{ background:var(--accent); color:#fff; border-color:var(--accent) }}
.overview {{ margin:12px 0 0; color:var(--muted) }} .overview strong {{ color:var(--ink) }}
main {{ max-width:1500px; margin:0 auto; padding:22px 24px 60px }}
.product-group {{ margin:0 0 28px; background:#ebe6e0; border:1px solid var(--line); border-radius:10px;
  overflow:hidden }} .product-header {{ padding:14px 16px; background:#fff; border-bottom:1px solid var(--line) }}
.product-header h2 {{ margin:0; font-size:18px }} .product-summary {{ color:var(--muted); margin:3px 0 0 }}
.candidate-grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(285px,1fr)); gap:14px; padding:14px }}
.candidate {{ background:var(--paper); border:2px solid transparent; border-radius:8px; overflow:hidden;
  box-shadow:0 1px 4px #0000000b }} .candidate[data-status="approved"] {{ border-color:var(--green) }}
.candidate[data-status="rejected"] {{ border-color:var(--red); opacity:.78 }}
.candidate[data-status="better"] {{ border-color:var(--amber) }}
.candidate-image {{ display:block; width:100%; height:270px; object-fit:contain; background:#eee9e3 }}
.candidate-body {{ padding:12px }} .candidate-heading {{ display:flex; justify-content:space-between;
  gap:8px; align-items:center; color:var(--muted); font-size:12px }} code {{ overflow-wrap:anywhere }}
dl {{ display:grid; grid-template-columns:115px 1fr; gap:3px 8px; margin:11px 0; font-size:13px }}
dt {{ font-weight:700 }} dd {{ margin:0; overflow-wrap:anywhere }} a {{ color:var(--accent) }}
.decision {{ display:grid; grid-template-columns:1fr; gap:6px }} button {{ border:1px solid #bbb;
  background:#fff; border-radius:5px; padding:8px 7px; font-size:12px; font-weight:700; cursor:pointer }}
button:hover {{ filter:brightness(.96) }} button[data-decision="approved"] {{ color:var(--green) }}
button[data-decision="rejected"] {{ color:var(--red) }} button[data-decision="better"] {{ color:var(--amber) }}
button.selected {{ color:#fff!important }} button[data-decision="approved"].selected {{ background:var(--green) }}
button[data-decision="rejected"].selected {{ background:var(--red) }}
button[data-decision="better"].selected {{ background:var(--amber) }}
.saved-state {{ color:var(--muted); font-size:12px; margin:8px 0 0 }} .empty {{ text-align:center;
  padding:50px; color:var(--muted); display:none }}
@media (max-width:650px) {{ .toolbar,main {{ padding-left:12px; padding-right:12px }} .candidate-grid {{ padding:9px }} }}
</style></head>
<body><header class="toolbar">
  <h1>FABRIX — Photo review decisions</h1>
  <p class="notice">Candidate images only. No decision changes product data, storefront images, licensing, or catalog approval.</p>
  <div class="controls">
    <label for="filter">Filter:</label>
    <select id="filter" aria-label="Filter candidates">
      <option value="all">All products</option><option value="not-reviewed">Not reviewed</option>
      <option value="approved">Approved visual match</option><option value="rejected">Rejected</option>
      <option value="better">Needs better image</option>
    </select>
    <button class="export" id="export" type="button">Export Decisions CSV</button>
  </div>
  <p class="overview" id="overview"></p>
</header>
<main id="gallery">{''.join(group_markup)}</main><p class="empty" id="empty">No candidates match this filter.</p>
<script>
const CANDIDATES = {data};
const STORAGE_KEY = "fabrix-photo-review-decisions-v1";
const labels = {{approved:"Approved visual match", rejected:"Rejected", better:"Needs better image"}};
let decisions = {{}};
try {{ decisions = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}"); }} catch (_) {{ decisions = {{}}; }}
const cards = [...document.querySelectorAll(".candidate")];
const groups = [...document.querySelectorAll(".product-group")];
const filter = document.querySelector("#filter");
function save() {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(decisions)); }}
function cardDecision(card) {{ return decisions[card.dataset.key] || ""; }}
function applyCard(card) {{
  const value = cardDecision(card);
  card.dataset.status = value;
  card.querySelectorAll("button[data-decision]").forEach(button =>
    button.classList.toggle("selected", button.dataset.decision === value));
  card.querySelector(".saved-state").textContent = value ? labels[value] : "Not reviewed";
}}
function update() {{
  const wanted = filter.value;
  let visible = 0, reviewed = 0, approved = 0, rejected = 0, better = 0;
  cards.forEach(card => {{
    const value = cardDecision(card);
    if (value) {{ reviewed++; if (value==="approved") approved++; if (value==="rejected") rejected++; if (value==="better") better++; }}
    const show = wanted === "all" || (wanted === "not-reviewed" ? !value : value === wanted);
    card.hidden = !show; if (show) visible++;
    applyCard(card);
  }});
  groups.forEach(group => {{
    const members = cards.filter(card => card.dataset.product === group.dataset.productGroup);
    const shown = members.some(card => !card.hidden);
    group.hidden = !shown;
    const counts = {{total:members.length, reviewed:members.filter(card => cardDecision(card)).length,
      approved:members.filter(card => cardDecision(card)==="approved").length,
      rejected:members.filter(card => cardDecision(card)==="rejected").length,
      better:members.filter(card => cardDecision(card)==="better").length}};
    group.querySelector(".product-summary").textContent =
      `${{counts.total}} candidate${{counts.total===1?"":"s"}} · ${{counts.reviewed}} reviewed · ${{counts.approved}} approved · ${{counts.rejected}} rejected · ${{counts.better}} need better image`;
  }});
  document.querySelector("#overview").innerHTML =
    `<strong>${{CANDIDATES.length}}</strong> candidates · <strong>${{new Set(CANDIDATES.map(x=>x.product_id)).size}}</strong> products · ` +
    `<strong>${{reviewed}}</strong> reviewed · <strong>${{approved}}</strong> approved · <strong>${{rejected}}</strong> rejected · <strong>${{better}}</strong> need better image`;
  document.querySelector("#empty").style.display = visible ? "none" : "block";
}}
cards.forEach(card => card.querySelectorAll("button[data-decision]").forEach(button => button.addEventListener("click", () => {{
  const key = card.dataset.key;
  decisions[key] = button.dataset.decision;
  save(); update();
}})));
filter.addEventListener("change", update);
document.querySelector("#export").addEventListener("click", () => {{
  const columns = ["product_id","product_name","candidate_key","decision","photographer","platform","source_page_url","license_status","image_filename"];
  const lines = [columns.join(",")];
  CANDIDATES.forEach(row => {{
    const values = [row.product_id,row.product_name,row.candidate_key,decisions[row.candidate_key] || "NOT_REVIEWED",
      row.photographer,row.platform,row.source_page_url,row.license_status,row.image_filename];
    lines.push(values.map(value => `"${{String(value ?? "").replaceAll('"','""')}}"`).join(","));
  }});
  const blob = new Blob(["\ufeff" + lines.join("\\r\\n")], {{type:"text/csv;charset=utf-8"}});
  const url = URL.createObjectURL(blob); const link = document.createElement("a");
  link.href = url; link.download = "fabrix-photo-review-decisions.csv"; link.click(); URL.revokeObjectURL(url);
}});
update();
</script></body></html>"""
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUTPUT} with {len(rows)} images in {len(groups)} product groups.")


if __name__ == "__main__":
    main()
