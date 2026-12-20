#!/usr/bin/env python3
"""Find and download cautious Wikimedia Commons photo candidates.

The script uses Wikimedia's public REST search and imageinfo API, never
constructs upload URLs, and only edits the candidate CSV, progress log, and
photo-review directory. It is resumable by product and leaves every candidate
unapproved.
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
from urllib.parse import quote, urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "assets/photos/recovered-photo-source-candidates.csv"
REVIEW_DIR = ROOT / "assets/photos/photo-review"
PROGRESS_PATH = ROOT / "assets/photos/alternative-source-progress.json"
FAILURE_PATH = ROOT / "assets/photos/alternative-source-failures.txt"
REJECTED = {"26", "33", "43", "53", "54", "80"}
UA = "FABRIX-alternative-photo-research/1.0 (educational catalog review)"
FIELDS = [
    "product_id", "product_name", "photographer", "platform", "source_page_url",
    "source_description", "source_recovery_status",
    "original_visual_match_status", "license_status", "direct_image_url",
    "direct_image_url_status", "image_filename",
]


def image_kind(data: bytes, content_type: str) -> str | None:
    ctype = content_type.split(";", 1)[0].strip().lower()
    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    return ctype if ctype in signatures and signatures[ctype] else None


def fetch(session: requests.Session, url: str, retries: int = 2) -> tuple[bytes, str]:
    last = ""
    for attempt in range(retries + 1):
        try:
            response = session.get(url, timeout=(15, 45), headers={"User-Agent": UA})
            if response.status_code == 429:
                wait = int(response.headers.get("Retry-After", "5") or 5)
                time.sleep(min(30, wait * (attempt + 1)))
                last = "Wikimedia rate limit (HTTP 429)"
                continue
            response.raise_for_status()
            kind = image_kind(response.content, response.headers.get("Content-Type", ""))
            if not kind:
                raise ValueError(f"unverified image Content-Type={response.headers.get('Content-Type')!r}")
            if not 1024 < len(response.content) <= 12_000_000:
                raise ValueError(f"unexpected image size {len(response.content)}")
            return response.content, kind
        except Exception as exc:
            last = str(exc)[:240]
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(last)


def terms_for(name: str) -> list[str]:
    """Use concrete product/material terms, not broad generic searches."""
    lower = name.lower()
    groups = [
        (("earring",), "silver earrings"),
        (("necklace",), "silver necklace"),
        (("ring",), "silver ring"),
        (("pendant",), "silver pendant"),
        (("bracelet", "bangle"), "silver bracelet"),
        (("candle",), "handmade candle"),
        (("vase",), "ceramic vase"),
        (("bowl",), "ceramic bowl"),
        (("cup", "mug"), "ceramic cup"),
        (("ceramic",), "handmade ceramic"),
        (("scarf", "knit", "knitted"), "knitted scarf"),
        (("cushion",), "embroidered cushion"),
        (("napkin",), "linen embroidered napkin"),
        (("linen", "table cloth", "tablecloth"), "linen textile"),
        (("embroidery", "embroidered", "hoop"), "embroidery hoop"),
        (("coaster",), "handmade coaster"),
        (("incense",), "incense holder"),
        (("bookmark",), "handmade bookmark"),
        (("wood", "oak", "bookend"), "wooden bookend"),
        (("shelf",), "wooden shelf decor"),
        (("textile", "runner", "woven", "wall piece"), "woven textile"),
    ]
    for needles, query in groups:
        if any(word in lower for word in needles):
            return [query]
    # A precise name is safer than a generic category fallback.
    return [name]


def meaningful_tokens(query: str) -> set[str]:
    stop = {"handmade", "close", "up", "photo", "photograph", "set", "with",
            "on", "and", "the", "a", "of", "for", "decor", "decorative"}
    return {x for x in re.findall(r"[a-z]+", query.lower()) if len(x) > 3 and x not in stop}


def search_commons(session: requests.Session, query: str, retries: int) -> list[dict]:
    url = "https://commons.wikimedia.org/w/rest.php/v1/search/page"
    last = ""
    for attempt in range(retries + 1):
        try:
            response = session.get(url, params={"q": query, "limit": 8},
                                   timeout=(15, 30), headers={"User-Agent": UA})
            if response.status_code == 429:
                wait = int(response.headers.get("Retry-After", "5") or 5)
                time.sleep(min(30, wait * (attempt + 1)))
                last = "Wikimedia rate limit (HTTP 429)"
                continue
            response.raise_for_status()
            return response.json().get("pages", [])
        except Exception as exc:
            last = str(exc)[:240]
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(last)


def imageinfo(session: requests.Session, key: str, retries: int) -> dict:
    url = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action": "query", "titles": key, "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1200,
        "format": "json",
    }
    last = ""
    for attempt in range(retries + 1):
        try:
            response = session.get(url, params=params, timeout=(15, 30),
                                   headers={"User-Agent": UA})
            if response.status_code == 429:
                wait = int(response.headers.get("Retry-After", "5") or 5)
                time.sleep(min(30, wait * (attempt + 1)))
                last = "Wikimedia rate limit (HTTP 429)"
                continue
            response.raise_for_status()
            pages = response.json().get("query", {}).get("pages", {})
            page = next(iter(pages.values()), {})
            info = (page.get("imageinfo") or [{}])[0]
            direct = info.get("thumburl") or info.get("url")
            if not direct or not str(info.get("mime", "")).startswith("image/"):
                raise ValueError("Commons imageinfo has no supported direct image URL")
            metadata = info.get("extmetadata") or {}
            return {
                "direct": direct,
                "source": f"https://commons.wikimedia.org/wiki/{quote(key.replace(' ', '_'))}",
                "title": page.get("title", key),
                "mime": info.get("mime", ""),
                "artist": (metadata.get("Artist") or {}).get("value", ""),
                "description": (metadata.get("ImageDescription") or {}).get("value", ""),
            }
        except Exception as exc:
            last = str(exc)[:240]
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(last)


def source_id(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def target_for(product_id: str, source_url: str) -> Path:
    return REVIEW_DIR / f"product-{int(product_id):03d}-source-wikimedia-{source_id(source_url)}.bin"


def clean_metadata(value: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(value or "")).strip()[:500]


def write_csv(rows: list[dict[str, str]], fields: list[str]) -> None:
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def build_gallery(rows: list[dict[str, str]]) -> None:
    # Keep every recovery run on the decision-preserving gallery builder.
    from build_photo_review_gallery import main as build_review_gallery
    build_review_gallery()
    return

    cards = []
    for row in rows:
        filename = row.get("image_filename", "").strip()
        if not filename and row.get("direct_image_url", "").strip():
            legacy = sorted(REVIEW_DIR.glob(f"product-{int(row['product_id']):03d}-source-*.bin"))
            if len(legacy) == 1:
                filename = legacy[0].name
        if not filename:
            continue
        path = REVIEW_DIR / filename
        if not path.exists():
            continue
        cards.append(
            "<article><img loading='lazy' src='" + html.escape(filename) + "'>"
            "<h2>Product " + html.escape(row["product_id"]) + " — "
            + html.escape(row["product_name"]) + "</h2><dl>"
            "<dt>Photographer/creator</dt><dd>" + html.escape(row.get("photographer", "")) +
            "</dd><dt>Platform</dt><dd>" + html.escape(row.get("platform", "")) +
            "</dd><dt>Source</dt><dd><a href='" + html.escape(row.get("source_page_url", ""))
            + "'>Open source page</a></dd><dt>Visual status</dt><dd>"
            + html.escape(row.get("original_visual_match_status", "NEEDS_VISUAL_MATCH"))
            + "</dd><dt>License</dt><dd>" + html.escape(row.get("license_status", "NOT_VERIFIED"))
            + "</dd></dl></article>"
        )
    page = """<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>FABRIX photo review candidates</title><style>body{font:14px system-ui;margin:24px;background:#f4f4f4;color:#222}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}
article{background:#fff;padding:12px;border-radius:8px}img{width:100%;height:260px;object-fit:contain;background:#eee}
h2{font-size:16px}dt{font-weight:700;margin-top:7px}dd{margin:2px 0;overflow-wrap:anywhere}a{color:#765}</style></head>
<body><h1>FABRIX — Photo review candidates</h1><p>All images are candidates only. Visual match and license remain unverified.</p>
<main>""" + "".join(cards) + "</main></body></html>"
    (REVIEW_DIR / "index.html").write_text(page, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10, help="products per resumable batch")
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--reset-progress", action="store_true")
    args = parser.parse_args()
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows, fields = list(reader), list(reader.fieldnames or FIELDS)
    for field in FIELDS:
        if field not in fields:
            fields.append(field)
    # Backfill the four existing review files without changing their statuses.
    for row in rows:
        if not row.get("image_filename", "").strip() and row.get("direct_image_url", "").strip():
            legacy = sorted(REVIEW_DIR.glob(f"product-{int(row['product_id']):03d}-source-*.bin"))
            if len(legacy) == 1:
                row["image_filename"] = legacy[0].name
    if args.reset_progress:
        progress = {"attempted_products": {}, "candidate_pages": 0, "direct_urls": 0, "downloads": 0}
    elif PROGRESS_PATH.exists():
        progress = json.loads(PROGRESS_PATH.read_text(encoding="utf-8"))
    else:
        progress = {"attempted_products": {}, "candidate_pages": 0, "direct_urls": 0, "downloads": 0}
    attempted = progress.setdefault("attempted_products", {})
    product_rows = {}
    for row in rows:
        product_rows.setdefault(row["product_id"], []).append(row)
    used_sources = {r.get("source_page_url", "").strip() for r in rows
                    if r.get("platform") == "Wikimedia Commons"}
    todo = [pid for pid in sorted(product_rows, key=int)
            if pid not in REJECTED
            and (pid not in attempted or attempted.get(pid, {}).get("result") == "failed")
            and not any(r.get("platform") == "Wikimedia Commons" for r in product_rows[pid])]
    batch = todo[:max(1, args.limit)]
    if not batch:
        print("No unprocessed approved products remain for Wikimedia Commons.")
        build_gallery(rows)
        return 0
    session = requests.Session()
    failures = {}
    added = 0
    downloaded = 0
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for index, pid in enumerate(batch, 1):
        row = product_rows[pid][0]
        queries = terms_for(row["product_name"])
        print(f"[{index}/{len(batch)}] Product {pid}: {row['product_name']} -> {queries[0]}")
        found = None
        try:
            pages = search_commons(session, queries[0], args.retries)
            wanted = meaningful_tokens(queries[0])
            for page in pages:
                title = (page.get("title") or "").lower()
                excerpt = re.sub("<[^>]+>", " ", page.get("excerpt") or "").lower()
                if not wanted.intersection(meaningful_tokens(title + " " + excerpt)):
                    continue
                if not title.startswith("file:"):
                    continue
                try:
                    info = imageinfo(session, page["key"], args.retries)
                    data, kind = fetch(session, info["direct"], args.retries)
                except Exception:
                    # Search results can include categories or unavailable
                    # files; try the next relevant result.
                    continue
                if info["source"] in used_sources:
                    continue
                found = (info, data, kind)
                break
            if not found:
                failures[pid] = f"no relevant Wikimedia image result for query: {queries[0]}"
                print("  NO RELEVANT RESULT")
            else:
                info, data, kind = found
                source_url = info["source"]
                filename = target_for(pid, source_url).name
                target = REVIEW_DIR / filename
                if not target.exists():
                    target.write_bytes(data)
                    downloaded += 1
                    print(f"  SAVED {filename} ({len(data)//1024} KB, {kind})")
                else:
                    print(f"  RESUMED {filename}")
                rows.append({
                    "product_id": pid, "product_name": row["product_name"],
                    "photographer": clean_metadata(info["artist"]) or "Unknown",
                    "platform": "Wikimedia Commons", "source_page_url": source_url,
                    "source_description": clean_metadata(info["description"]) or info["title"],
                    "source_recovery_status": "ALTERNATIVE_CANDIDATE",
                    "original_visual_match_status": "NEEDS_VISUAL_MATCH",
                    "license_status": "NOT_VERIFIED", "direct_image_url": info["direct"],
                    "direct_image_url_status": "VERIFIED_FROM_WIKIMEDIA_IMAGEINFO",
                    "image_filename": filename,
                })
                used_sources.add(source_url)
                added += 1
        except Exception as exc:
            failures[pid] = str(exc)[:240]
            print(f"  FAILED: {failures[pid]}")
        attempted[pid] = {"query": queries[0],
                          "result": "candidate" if found else "no_result"}
        progress["candidate_pages"] = progress.get("candidate_pages", 0) + (1 if found else 0)
        progress["direct_urls"] = progress.get("direct_urls", 0) + (1 if found else 0)
        progress["downloads"] = progress.get("downloads", 0) + (1 if found else 0)
        PROGRESS_PATH.write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8")
        if args.delay and index < len(batch):
            time.sleep(args.delay)
    write_csv(rows, fields)
    build_gallery(rows)
    if failures:
        FAILURE_PATH.write_text("\n".join(f"Product {pid}: {reason}" for pid, reason in failures.items()) + "\n",
                                encoding="utf-8")
    print(f"Batch complete: {len(batch)} processed, {added} candidates, {downloaded} downloads, {len(failures)} failures.")
    print(f"Remaining products: {len(todo) - len(batch)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
