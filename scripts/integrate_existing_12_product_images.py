#!/usr/bin/env python3
"""Integrate prepared images into the existing 12-product catalog only."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/fabrix.db"
MANIFEST = ROOT / "assets/photos/existing-12-product-image-manifest.csv"
CSS = ROOT / "css/local-photos.css"
PRODUCT_DIR = ROOT / "assets/photos/products"
IDS = set(range(1, 13))


def read_manifest() -> list[dict[str, str]]:
    with MANIFEST.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if {int(row["product_id"]) for row in rows} != IDS or len(rows) != 12:
        raise RuntimeError("manifest must contain exactly Product IDs 1–12")
    for row in rows:
        image = PRODUCT_DIR / row["image_filename"]
        if row["download_status"] != "DOWNLOADED_AND_VALIDATED" or not image.exists():
            raise RuntimeError(f"missing validated image for Product {row['product_id']}")
    return rows


def update_manifest_metadata(rows: list[dict[str, str]]) -> None:
    fields = list(rows[0])
    for field in ("owner_bulk_use_approval", "approval_scope", "attribution_text"):
        if field not in fields:
            fields.append(field)
    for row in rows:
        row["owner_bulk_use_approval"] = "NOT_PROVIDED"
        row["approval_scope"] = "NOT_PROVIDED"
        row["attribution_text"] = (
            f"{row['photographer'] or 'Creator not stated'} — {row['platform']}; "
            f"source: {row['candidate_source_page']}"
        )
    with MANIFEST.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def append_css_overrides(rows: list[dict[str, str]]) -> None:
    marker = "/* Existing-12 recovered real-photo overrides */"
    current = CSS.read_text(encoding="utf-8")
    if marker in current:
        current = current.split(marker, 1)[0].rstrip() + "\n"
    lines = [marker]
    for row in rows:
        product_id = int(row["product_id"])
        rel = f"../assets/photos/products/{row['image_filename']}"
        lines.append(
            f'.product-visual[href="product.html?id={product_id}"],'
            f'.drawer-thumb[data-product-id="{product_id}"],'
            f'.cart-thumb[data-product-id="{product_id}"],'
            f'.saved-thumb[data-product-id="{product_id}"]'
            f'{{background-image:url("{rel}")!important;background-size:cover!important;background-position:center!important;}}'
        )
        lines.append(
            f'body[data-product-id="{product_id}"] .detail-visual,'
            f'body[data-product-id="{product_id}"] .detail-thumbnails .thumb'
            f'{{background-image:url("{rel}")!important;background-size:cover!important;background-position:center!important;}}'
        )
    CSS.write_text(current.rstrip() + "\n" + "\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    rows = read_manifest()
    update_manifest_metadata(rows)
    snapshot_path = ROOT / "assets/photos/existing-12-pre-integration-snapshot.json"
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    try:
        before = [dict(row) for row in connection.execute(
            "SELECT id,name,slug,artisan_id,category,price,price_cents,stock,"
            "reserved_stock,image,images,description,details,material,style,color,"
            "tags FROM products ORDER BY id"
        )]
        if [row["id"] for row in before] != list(range(1, 13)):
            raise RuntimeError("active database does not contain exactly Product IDs 1–12")
        snapshot_path.write_text(json.dumps({
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "products": before,
        }, ensure_ascii=False, indent=2), encoding="utf-8")

        connection.execute("BEGIN IMMEDIATE")
        for row in rows:
            product_id = int(row["product_id"])
            new_path = f"/assets/photos/products/{row['image_filename']}"
            old = json.loads(before[product_id - 1]["images"])
            images = [new_path] + [item for item in old if item != new_path]
            cursor = connection.execute(
                "UPDATE products SET image = ?, images = ? WHERE id = ?",
                (new_path, json.dumps(images), product_id),
            )
            if cursor.rowcount != 1:
                raise RuntimeError(f"Product {product_id} update affected {cursor.rowcount} rows")
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    append_css_overrides(rows)
    print("Integrated 12 existing products using only image/images fields.")
    print("Updated IDs:", ",".join(str(row["product_id"]) for row in rows))
    print("Snapshot:", snapshot_path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
