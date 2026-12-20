#!/usr/bin/env python3
"""Find and download verified Wikimedia photo candidates for products 1–12."""
from __future__ import annotations

import csv
import hashlib
import html
import re
import time
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "assets/photos/products"
MANIFEST = ROOT / "assets/photos/existing-12-product-image-manifest.csv"
UA = "FABRIX-existing-catalog-photo-recovery/1.0 (local demo)"
QUERIES = {
    1: "silver earrings",
    2: "beeswax candle",
    3: "knitted scarf clothing",
    4: "embroidery hoop",
    5: "ceramic vase",
    6: "woven wall hanging",
    7: "ceramic cup",
    8: "silver pendant",
    9: "table runner textile",
    10: "bookend wood",
    11: "ceramic bowl",
    12: "linen tablecloth",
}
REQUIRED_TITLE_TERMS = {
    1: ("earring",), 2: ("candle",), 3: ("scarf",), 4: ("embroidery", "hoop"),
    5: ("vase",), 6: ("hanging",), 7: ("cup",), 8: ("jewelry", "pendant"),
    9: ("runner",), 10: ("bookend", "bookends"), 11: ("bowl",), 12: ("linen", "tablecloth"),
}
PRODUCTS = {
    1: ("Sculpted arch earrings", "/assets/photos/products/product-01.jpg"),
    2: ("Ribbed beeswax candle", "/assets/photos/products/product-02.jpg"),
    3: ("Hand-knit pebble scarf", "/assets/photos/products/product-03.jpg"),
    4: ("Botanical linen hoop", "/assets/photos/products/product-04.jpg"),
    5: ("Cloudline ceramic vase", "/assets/photos/products/product-05.jpg"),
    6: ("Woven ember wall piece", "/assets/photos/products/product-06.jpg"),
    7: ("Hand-thrown cup set", "/assets/photos/products/product-07.jpg"),
    8: ("Hammered silver pendant", "/assets/photos/products/product-08.jpg"),
    9: ("Loom-woven cotton runner", "/assets/photos/products/product-09.jpg"),
    10: ("Carved oak bookend", "/assets/photos/products/product-10.jpg"),
    11: ("Speckled stoneware bowl", "/assets/photos/products/product-11.jpg"),
    12: ("Soft linen table cloth", "/assets/photos/products/product-12.jpg"),
}


def kind(data: bytes, content_type: str) -> str | None:
    mime = content_type.split(";", 1)[0].lower().strip()
    signatures = {
        "image/jpeg": data.startswith(b"\xff\xd8\xff"),
        "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP",
    }
    return mime if signatures.get(mime) else None


def request(session: requests.Session, url: str, *, params=None, retries=2):
    last = None
    for attempt in range(retries + 1):
        try:
            response = session.get(url, params=params, timeout=(15, 45),
                                   headers={"User-Agent": UA})
            if response.status_code == 429:
                time.sleep(6 * (attempt + 1))
                continue
            response.raise_for_status()
            return response
        except Exception as exc:
            last = exc
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(str(last)[:240])


def find_image(session: requests.Session, query: str, used: set[str],
               required_terms: tuple[str, ...]) -> dict:
    search = request(session, "https://commons.wikimedia.org/w/rest.php/v1/search/page",
                     params={"q": query, "limit": 12})
    wanted = {x for x in re.findall(r"[a-z]+", query.lower()) if len(x) > 3}
    for page in search.json().get("pages", []):
        title = (page.get("title") or "").lower()
        excerpt = re.sub("<[^>]+>", " ", page.get("excerpt") or "").lower()
        if not title.startswith("file:") or not wanted.intersection(
                {x for x in re.findall(r"[a-z]+", title + " " + excerpt) if len(x) > 3}):
            continue
        title_words = set(re.findall(r"[a-z]+", title))
        if not any(term in title_words for term in required_terms):
            continue
        if page["key"] in used:
            continue
        response = request(session, "https://commons.wikimedia.org/w/api.php", params={
            "action": "query", "titles": page["key"], "prop": "imageinfo",
            "iiprop": "url|mime|extmetadata", "iiurlwidth": 1200, "format": "json",
        })
        pages = response.json().get("query", {}).get("pages", {})
        info_page = next(iter(pages.values()), {})
        info = (info_page.get("imageinfo") or [{}])[0]
        direct = info.get("thumburl") or info.get("url")
        if not direct or not str(info.get("mime", "")).startswith("image/"):
            continue
        metadata = info.get("extmetadata") or {}
        source = f"https://commons.wikimedia.org/wiki/{quote(page['key'].replace(' ', '_'))}"
        return {
            "source_page": source,
            "direct": direct,
            "photographer": html.unescape((metadata.get("Artist") or {}).get("value", "")),
            "license": html.unescape((metadata.get("LicenseShortName") or {}).get("value", "")),
            "title": info_page.get("title", page["title"]),
            "source_description": html.unescape((metadata.get("ImageDescription") or {}).get("value", "")),
            "key": page["key"],
        }
    raise RuntimeError(f"no relevant accessible Wikimedia image for query: {query}")


def main() -> int:
    session = requests.Session()
    DEST.mkdir(parents=True, exist_ok=True)
    used: set[str] = set()
    rows = []
    for product_id in range(1, 13):
        name, current = PRODUCTS[product_id]
        target = DEST / f"product-{product_id:02d}-real.jpg"
        row = {
            "product_id": product_id, "product_name": name,
            "current_image_reference": current, "required_image_count": 1,
            "candidate_source_page": "", "direct_image_url": "",
            "photographer": "", "platform": "Wikimedia Commons",
            "license_information": "", "license_status": "NOT_VERIFIED",
            "download_status": "FAILED", "visual_match_status": "NEEDS_VISUAL_MATCH",
            "image_filename": target.name, "failure_reason": "",
        }
        try:
            info = find_image(session, QUERIES[product_id], used,
                              REQUIRED_TITLE_TERMS[product_id])
            used.add(info["key"])
            response = request(session, info["direct"])
            image_type = kind(response.content, response.headers.get("Content-Type", ""))
            if image_type not in {"image/jpeg", "image/png", "image/webp"}:
                raise RuntimeError("direct response failed Content-Type/signature validation")
            if len(response.content) < 1024 or len(response.content) > 12_000_000:
                raise RuntimeError("direct response has an unexpected size")
            target.write_bytes(response.content)
            row.update({
                "candidate_source_page": info["source_page"],
                "direct_image_url": info["direct"],
                "photographer": re.sub("<[^>]+>", "", info["photographer"]).strip(),
                "license_information": re.sub("<[^>]+>", "", info["license"]).strip(),
                "download_status": "DOWNLOADED_AND_VALIDATED",
                "failure_reason": "",
            })
            print(f"[{product_id:02d}] OK {target.name} {len(response.content)//1024} KB")
        except Exception as exc:
            row["failure_reason"] = str(exc)[:240]
            print(f"[{product_id:02d}] FAILED {row['failure_reason']}")
        rows.append(row)
        time.sleep(2)
    fields = list(rows[0])
    with MANIFEST.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    ok = sum(row["download_status"] == "DOWNLOADED_AND_VALIDATED" for row in rows)
    print(f"Manifest: {MANIFEST.relative_to(ROOT)}; downloaded {ok}/12")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
