#!/usr/bin/env python3
"""Recover Pexels download URLs and save independent review copies.

This workflow only edits the candidate CSV and assets/photos/photo-review.
It never promotes a candidate, edits the catalog registry, CSS, products, or
the SQLite database.  Direct URLs already present in the CSV are downloaded
too, so the workflow is resumable.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "assets" / "photos" / "recovered-photo-source-candidates.csv"
REVIEW_DIR = ROOT / "assets" / "photos" / "photo-review"
FAILURE_LOG = ROOT / "assets" / "photos" / "pexels-recovery-failures.txt"
REJECTED = {"26", "33", "43", "53", "54", "80"}
FIELDS = [
    "product_id", "product_name", "photographer", "platform", "source_page_url",
    "source_description", "source_recovery_status",
    "original_visual_match_status", "license_status", "direct_image_url",
    "direct_image_url_status",
]


def is_pexels_image_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and parsed.hostname == "images.pexels.com"


def image_kind(data: bytes, content_type: str) -> str | None:
    """Require both an image Content-Type and a matching file signature."""
    ctype = content_type.split(";", 1)[0].strip().lower()
    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    return ctype if ctype in signatures and signatures[ctype] else None


def source_id(row: dict[str, str]) -> str:
    """Stable ID per candidate, never based on Product ID alone."""
    url = (row.get("source_page_url") or "").strip()
    match = re.search(r"-(\d+)(?:/)?$", urlparse(url).path)
    raw = match.group(1) if match else hashlib.sha1(url.encode()).hexdigest()[:10]
    return re.sub(r"[^A-Za-z0-9_-]", "-", raw)[:32]


def target_for(row: dict[str, str]) -> Path:
    return REVIEW_DIR / f"product-{int(row['product_id']):03d}-source-{source_id(row)}.bin"


def write_csv(rows: list[dict[str, str]], fields: list[str]) -> None:
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fetch_image(session, url: str, retries: int) -> tuple[bytes, str]:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = session.get(
                url, timeout=(15, 45),
                headers={"User-Agent": "FABRIX photo review downloader/1.0"},
            )
            response.raise_for_status()
            data = response.content
            kind = image_kind(data, response.headers.get("Content-Type", ""))
            if not kind:
                raise ValueError(
                    f"not a verified image (Content-Type={response.headers.get('Content-Type', '')!r})"
                )
            if len(data) < 1024 or len(data) > 12_000_000:
                raise ValueError(f"unexpected image size: {len(data)} bytes")
            return data, kind
        except Exception as exc:  # network errors are intentionally retried only a few times
            last = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(str(last)[:240])


def recover_pages(rows: list[dict[str, str]], limit: int, headed: bool,
                  delay: float, retries: int) -> tuple[dict[str, str], dict[str, str]]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError("missing Playwright; install with: py -m pip install playwright")

    pending, seen = [], set()
    for row in rows:
        url = (row.get("source_page_url") or "").strip()
        if (row.get("product_id") not in REJECTED
                and row.get("platform", "").strip().lower() == "pexels"
                and url and not row.get("direct_image_url", "").strip()
                and url not in seen):
            pending.append(url)
            seen.add(url)
    if limit > 0:
        pending = pending[:limit]

    recovered, failures = {}, {}
    if not pending:
        return recovered, failures
    print(f"Pexels pages queued: {len(pending)}")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not headed)
        context = browser.new_context(
            accept_downloads=True,
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 Chrome/120 Safari/537.36"),
        )
        for index, source_url in enumerate(pending, 1):
            page = context.new_page()
            captured: list[str] = []
            page.on("response", lambda response: captured.append(response.url)
                    if is_pexels_image_url(response.url) else None)
            try:
                print(f"[{index}/{len(pending)}] {source_url}")
                response = page.goto(source_url, wait_until="domcontentloaded", timeout=45_000)
                if response and response.status >= 400:
                    raise RuntimeError(f"source page returned HTTP {response.status}")
                page.wait_for_timeout(1500)
                body = (page.locator("body").inner_text(timeout=5000) or "").lower()
                if any(word in body for word in ("captcha", "verify you are human", "access denied")):
                    raise RuntimeError("CAPTCHA or access block detected; page logged and skipped")
                links = page.locator("a").evaluate_all(
                    "els => els.map(a => ({text:(a.innerText||a.getAttribute('aria-label')||'').trim(), href:a.href}))"
                )
                exact = ""
                download_links = [item for item in links
                                  if "download" in item.get("text", "").lower()
                                  and item.get("href")]
                if download_links:
                    chosen = next((x for x in download_links
                                   if "free" in x["text"].lower()), download_links[0])
                    # When Pexels exposes the actual download href, use that
                    # observed href directly. Otherwise click the control and
                    # capture the resulting image response.
                    if is_pexels_image_url(chosen["href"]):
                        exact = chosen["href"]
                    else:
                        page.locator("a").filter(
                            has_text=re.compile("download", re.I)
                        ).first.click(timeout=10_000, no_wait_after=True)
                else:
                    buttons = page.get_by_role("button", name=re.compile("download", re.I))
                    if not buttons.count():
                        raise RuntimeError("Pexels download control not found")
                    buttons.first.click(timeout=10_000)
                page.wait_for_timeout(1500)
                exact = exact or next(
                    (url for url in reversed(captured) if is_pexels_image_url(url)), ""
                )
                if not exact:
                    raise RuntimeError("download action did not expose an images.pexels.com URL")
                recovered[source_url] = exact
                print("  RECOVERED exact URL from page download action")
            except Exception as exc:
                failures[source_url] = str(exc)[:240]
                print(f"  FAILED: {failures[source_url]}")
            finally:
                page.close()
            if delay and index < len(pending):
                time.sleep(max(0, delay))
        browser.close()
    return recovered, failures


def build_gallery(rows: list[dict[str, str]], downloaded: dict[str, tuple[Path, str]]) -> None:
    cards = []
    for row in rows:
        key = source_id(row)
        item = downloaded.get(f"{row.get('product_id')}:{key}")
        if not item:
            continue
        path, _kind = item
        rel = path.name
        cards.append(
            "<article><img loading='lazy' src='" + html.escape(rel) + "'>"
            "<h2>Product " + html.escape(row["product_id"]) + " — "
            + html.escape(row["product_name"]) + "</h2><dl>"
            "<dt>Photographer</dt><dd>" + html.escape(row.get("photographer", "")) +
            "</dd><dt>Source</dt><dd><a href='" + html.escape(row["source_page_url"])
            + "'>Pexels page</a></dd><dt>Candidate status</dt><dd>"
            + html.escape(row.get("original_visual_match_status", "NEEDS_VISUAL_MATCH"))
            + "</dd><dt>License</dt><dd>"
            + html.escape(row.get("license_status", "NOT_VERIFIED")) + "</dd></dl></article>"
        )
    page = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>FABRIX photo review candidates</title>
<style>body{font:14px system-ui;margin:24px;background:#f4f4f4;color:#222}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
article{background:#fff;padding:12px;border-radius:8px}img{width:100%;height:260px;object-fit:contain;background:#eee}
h2{font-size:16px}dt{font-weight:700;margin-top:7px}dd{margin:2px 0;overflow-wrap:anywhere}a{color:#765}</style>
</head><body><h1>FABRIX — Photo review candidates</h1>
<p>Candidate images only. Visual match and license remain unverified; do not approve from download success.</p>
<main>""" + "".join(cards) + "</main></body></html>"
    (REVIEW_DIR / "index.html").write_text(page, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0,
                        help="unresolved Pexels pages to process (0 = all)")
    parser.add_argument("--download", action="store_true",
                        help="download all direct URLs plus URLs recovered this run")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()
    if not CSV_PATH.exists():
        print(f"Candidate CSV not found: {CSV_PATH}")
        return 2
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        fields = list(reader.fieldnames or FIELDS)
    for field in FIELDS:
        if field not in fields:
            fields.append(field)

    try:
        recovered, failures = recover_pages(rows, args.limit, args.headed, args.delay, args.retries)
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 2
    changed = 0
    for row in rows:
        url = (row.get("source_page_url") or "").strip()
        if url in recovered:
            row["direct_image_url"] = recovered[url]
            row["direct_image_url_status"] = "VERIFIED_FROM_PEXELS_DOWNLOAD_LINK"
            row["source_recovery_status"] = "RECOVERED_CANDIDATE"
            row["original_visual_match_status"] = "NEEDS_VISUAL_MATCH"
            row["license_status"] = "NOT_VERIFIED"
            changed += 1
    if changed:
        write_csv(rows, fields)

    downloaded: dict[str, tuple[Path, str]] = {}
    download_errors = {}
    if args.download:
        try:
            import requests
        except ImportError:
            print("ERROR: requests is required for downloads: py -m pip install requests")
            return 2
        REVIEW_DIR.mkdir(parents=True, exist_ok=True)
        for row in rows:
            if row.get("product_id") in REJECTED:
                continue
            url = (row.get("direct_image_url") or "").strip()
            if not is_pexels_image_url(url):
                continue
            target = target_for(row)
            try:
                if target.exists():
                    data = target.read_bytes()
                    kind = image_kind(data, {"image/jpeg": "image/jpeg",
                                             ".png": "image/png"}.get(target.suffix, "image/jpeg"))
                    if kind:
                        downloaded[f"{row['product_id']}:{source_id(row)}"] = (target, kind)
                        continue
                data, kind = fetch_image(requests, url, args.retries)
                target.write_bytes(data)
                downloaded[f"{row['product_id']}:{source_id(row)}"] = (target, kind)
                print(f"  SAVED {target.name} ({len(data)//1024} KB, {kind})")
            except Exception as exc:
                download_errors[f"{row['product_id']} {url}"] = str(exc)[:240]
                print(f"  DOWNLOAD FAILED product {row['product_id']}: {download_errors[f'{row['product_id']} {url}']}")
        build_gallery(rows, downloaded)

    all_failures = {**failures, **download_errors}
    if all_failures:
        FAILURE_LOG.write_text("\n".join(f"{url}\n  {error}" for url, error in all_failures.items()) + "\n",
                               encoding="utf-8")
    print("\nSummary")
    print(f"  Pages attempted: {args.limit if args.limit > 0 else 'all unresolved'}")
    print(f"  Exact URLs recovered this run: {len(recovered)}")
    print(f"  Candidate rows updated: {changed}")
    print(f"  Review images downloaded or resumed: {len(downloaded)}")
    print(f"  Pages/downloads failed: {len(all_failures)}")
    if args.download:
        print(f"  Gallery: {REVIEW_DIR.relative_to(ROOT) / 'index.html'}")
    if all_failures:
        print(f"  Failure log: {FAILURE_LOG.relative_to(ROOT)}")
    print("  NOTE: all candidates remain NEEDS_VISUAL_MATCH / NOT_VERIFIED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
