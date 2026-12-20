#!/usr/bin/env python3
"""Recover image candidates from existing official source-page records.

Only URLs actually exposed by the official HTML page's metadata are used.
PDF catalogue records are logged when they do not expose a direct image URL;
the PDF itself is never mislabeled as an image.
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
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "assets/photos/recovered-photo-source-candidates.csv"
REVIEW_DIR = ROOT / "assets/photos/photo-review"
FAILURE_PATH = ROOT / "assets/photos/official-source-failures.txt"
REJECTED = {"26", "33", "43", "53", "54", "80"}
UA = "FABRIX-official-source-review/1.0 (educational catalog review)"
FIELDS = [
    "product_id", "product_name", "photographer", "platform", "source_page_url",
    "source_description", "source_recovery_status", "original_visual_match_status",
    "license_status", "direct_image_url", "direct_image_url_status", "image_filename",
]


def image_kind(data: bytes, content_type: str) -> str | None:
    mime = content_type.split(";", 1)[0].strip().lower()
    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    return mime if mime in signatures and signatures[mime] else None


def get(session: requests.Session, url: str, retries: int) -> tuple[bytes, str, str]:
    last = ""
    for attempt in range(retries + 1):
        try:
            response = session.get(url, timeout=(15, 45), headers={"User-Agent": UA})
            response.raise_for_status()
            kind = image_kind(response.content, response.headers.get("Content-Type", ""))
            if not kind:
                raise ValueError(f"not a verified image Content-Type={response.headers.get('Content-Type')!r}")
            if not 1024 < len(response.content) <= 12_000_000:
                raise ValueError(f"unexpected image size {len(response.content)}")
            return response.content, kind, response.url
        except Exception as exc:
            last = str(exc)[:240]
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(last)


def page_image(soup: BeautifulSoup, page_url: str) -> tuple[str, str]:
    for selector in ("meta[property='og:image']", "meta[name='twitter:image']"):
        tag = soup.select_one(selector)
        if tag and tag.get("content"):
            return urljoin(page_url, html.unescape(tag["content"])), "page image metadata"
    for script in soup.select("script[type='application/ld+json']"):
        try:
            value = json.loads(script.string or script.get_text())
        except Exception:
            continue
        values = value if isinstance(value, list) else [value]
        for item in values:
            image = item.get("image") if isinstance(item, dict) else None
            image = image[0] if isinstance(image, list) and image else image
            if isinstance(image, dict):
                image = image.get("url")
            if isinstance(image, str) and image.startswith(("http://", "https://")):
                return image, "JSON-LD product image"
    raise RuntimeError("official page exposes no direct image URL in metadata")


def creator(soup: BeautifulSoup) -> str:
    for selector in ("meta[name='author']", "meta[property='article:author']"):
        tag = soup.select_one(selector)
        if tag and tag.get("content"):
            return tag["content"].strip()
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retries", type=int, default=2)
    args = parser.parse_args()
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows, fields = list(reader), list(reader.fieldnames or FIELDS)
    for field in FIELDS:
        if field not in fields:
            fields.append(field)
    session = requests.Session()
    failures = {}
    added = 0
    downloaded = 0
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for row in list(rows):
        if row.get("product_id") in REJECTED or row.get("direct_image_url", "").strip():
            continue
        platform = row.get("platform", "")
        source_url = row.get("source_page_url", "").strip()
        if not source_url or platform in {"Pexels", "Wikimedia Commons"}:
            continue
        try:
            page = session.get(source_url, timeout=(15, 45), headers={"User-Agent": UA})
            page.raise_for_status()
            if "application/pdf" in page.headers.get("Content-Type", "").lower() or source_url.lower().endswith(".pdf"):
                raise RuntimeError("source is a PDF catalogue; no direct image URL was exposed")
            soup = BeautifulSoup(page.text, "html.parser")
            direct, method = page_image(soup, source_url)
            data, kind, final_url = get(session, direct, args.retries)
            filename = f"product-{int(row['product_id']):03d}-source-official-{hashlib.sha1(source_url.encode()).hexdigest()[:12]}.bin"
            target = REVIEW_DIR / filename
            if not target.exists():
                target.write_bytes(data)
                downloaded += 1
            row.update({
                "photographer": row.get("photographer", "").strip() or creator(soup) or platform,
                "source_description": row.get("source_description", "").strip() or method,
                "source_recovery_status": "OFFICIAL_SOURCE_CANDIDATE",
                "original_visual_match_status": "NEEDS_VISUAL_MATCH",
                "license_status": "NOT_VERIFIED",
                "direct_image_url": final_url,
                "direct_image_url_status": "VERIFIED_FROM_OFFICIAL_PAGE_METADATA",
                "image_filename": filename,
            })
            added += 1
            print(f"[{row['product_id']}] SAVED {filename} ({len(data)//1024} KB, {kind})")
        except Exception as exc:
            failures[row["product_id"]] = f"{platform}: {str(exc)[:240]}"
            print(f"[{row['product_id']}] SKIPPED: {failures[row['product_id']]}")
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    if failures:
        FAILURE_PATH.write_text("\n".join(f"Product {pid}: {reason}" for pid, reason in failures.items()) + "\n",
                                encoding="utf-8")
    print(f"Official batch complete: {added} candidates, {downloaded} downloads, {len(failures)} failures.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
