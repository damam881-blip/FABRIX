#!/usr/bin/env python3
"""Restore the original 12 image references and add demo Products 13–46.

This migration deliberately uses sqlite3 so the active database is changed in
one explicit transaction and no development seed code is executed.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/fabrix.db"
ORIGINAL_DB = ROOT / "data/fabrix.db.backup_existing12_20261219_210444"
REVIEW_DIR = ROOT / "assets/photos/photo-review"
PRODUCT_DIR = ROOT / "assets/photos/products"
MANIFEST = ROOT / "assets/photos/demo-products-13-46-manifest.csv"
CSS = ROOT / "css/local-photos.css"

# Every source below is a different, locally validated image. The selected
# source filenames are retained in the manifest for provenance.
SOURCE_FILES = [
    "product-013-source-wikimedia-5abea1d4e681.bin",
    "product-014-source-16684958.bin",
    "product-015-source-7958718.bin",
    "product-020-source-official-1ee9e4e8494a.bin",
    "product-023-source-wikimedia-83083f14a48e.bin",
    "product-024-source-wikimedia-b76a59080566.bin",
    "product-029-source-official-f9d2b6d03070.bin",
    "product-031-source-wikimedia-3c0005d06393.bin",
    "product-032-source-13638771.bin",
    "product-035-source-wikimedia-db8063019879.bin",
    "product-037-source-wikimedia-9fba09c4b4c2.bin",
    "product-040-source-wikimedia-d369f67b9a1d.bin",
    "product-041-source-wikimedia-7ab2cab5fc88.bin",
    "product-078-source-wikimedia-6eb7d7da148d.bin",
    "product-079-source-wikimedia-819ef9a93281.bin",
    "product-086-source-wikimedia-bbff8a2b9b92.bin",
    "product-087-source-wikimedia-c8508349c0de.bin",
    "product-088-source-official-e23e8d94f59a.bin",
    "product-089-source-13211211.bin",
    "product-051-source-official-77a9f766cf90.bin",
    "product-055-source-wikimedia-3ed898bbfa03.bin",
    "product-056-source-wikimedia-eba2d9b3673b.bin",
    "product-057-source-wikimedia-751e221414b9.bin",
    "product-059-source-wikimedia-749ff940a3a4.bin",
    "product-060-source-wikimedia-b8ff9c4cb088.bin",
    "product-065-source-wikimedia-6388f11670b6.bin",
    "product-068-source-wikimedia-f260099c8c10.bin",
    "product-071-source-wikimedia-4afc757919eb.bin",
    "product-073-source-official-9be4f5941ead.bin",
    "product-074-source-wikimedia-5ad1b995dfbd.bin",
    "product-076-source-wikimedia-afbe6bac6e5d.bin",
    "product-092-source-official-4cc093a24ddd.bin",
    "product-096-source-official-2b4d8be8fc87.bin",
    "product-099-source-wikimedia-3a30fd58805c.bin",
]

DEMO = [
    ("Twisted Arc Silver Earrings", "Jewelry", 68, 7, 4, "Metal", "Modern", "Silver", ["Handmade", "Demo"]),
    ("Solstice Layered Necklace", "Jewelry", 96, 5, 4, "Metal", "Modern", "Silver", ["Small batch", "Demo"]),
    ("Hammered Moon Ring", "Jewelry", 54, 9, 4, "Metal", "Modern", "Silver", ["Handmade", "Demo"]),
    ("Double Arc Ear Cuff", "Jewelry", 38, 12, 4, "Metal", "Modern", "Silver", ["New", "Demo"]),
    ("Minimal Bar Bracelet", "Jewelry", 72, 6, 4, "Metal", "Minimal", "Silver", ["Small batch", "Demo"]),
    ("Ripple Dome Ring", "Jewelry", 61, 8, 4, "Metal", "Organic", "Gold", ["Handmade", "Demo"]),
    ("Textured Petal Studs", "Jewelry", 44, 14, 4, "Metal", "Organic", "Gold", ["New", "Demo"]),
    ("Wildflower Linen Wall Hoop", "Fiber & textile", 57, 6, 5, "Natural fiber", "Rustic", "Multicolor", ["Made to order", "Demo"]),
    ("Meadow Embroidered Cushion", "Home objects", 74, 10, 8, "Natural fiber", "Rustic", "Multicolor", ["Handmade", "Demo"]),
    ("Embroidered Garden Napkin Set", "Fiber & textile", 46, 18, 5, "Natural fiber", "Rustic", "White", ["Set of 2", "Demo"]),
    ("Floral Linen Pillow Cover", "Fiber & textile", 62, 11, 5, "Natural fiber", "Rustic", "Multicolor", ["Handmade", "Demo"]),
    ("Woven Petal Table Mat", "Fiber & textile", 36, 16, 2, "Natural fiber", "Rustic", "Beige", ["Natural fibers", "Demo"]),
    ("Embroidered Herb Tea Towel", "Fiber & textile", 29, 22, 5, "Natural fiber", "Minimal", "White", ["Everyday", "Demo"]),
    ("Chunky Knit Throw", "Fiber & textile", 118, 5, 2, "Wool", "Rustic", "Gray", ["Warm layers", "Demo"]),
    ("Ribbed Cotton Cushion", "Home objects", 48, 13, 5, "Cotton", "Minimal", "Gray", ["Natural fibers", "Demo"]),
    ("Hand-knit Market Tote", "Fiber & textile", 82, 8, 2, "Wool", "Minimal", "Brown", ["Everyday", "Demo"]),
    ("Waffle Knit Cushion Cover", "Home objects", 52, 9, 5, "Cotton", "Minimal", "Beige", ["Handmade", "Demo"]),
    ("Woodland Wool Coasters", "Home objects", 34, 20, 8, "Wool", "Rustic", "Brown", ["Set of 4", "Demo"]),
    ("Chunky Loop Wall Hanging", "Home objects", 88, 4, 8, "Natural fiber", "Rustic", "Beige", ["One of a kind", "Demo"]),
    ("Terracotta Taper Candle Set", "Home objects", 42, 15, 6, "Wax", "Rustic", "Terracotta", ["Set of 3", "Demo"]),
    ("Driftwood Stoneware Mug", "Ceramics", 39, 12, 7, "Clay", "Rustic", "Brown", ["Handmade", "Demo"]),
    ("Pebble Glaze Serving Bowl", "Ceramics", 86, 7, 7, "Clay", "Organic", "Gray", ["Bestseller", "Demo"]),
    ("Soft Arch Ceramic Vase", "Ceramics", 92, 6, 7, "Clay", "Minimal", "White", ["One of a kind", "Demo"]),
    ("Cloud Form Bud Vase", "Ceramics", 47, 10, 7, "Clay", "Minimal", "Beige", ["New", "Demo"]),
    ("Earthline Ceramic Planter", "Ceramics", 68, 8, 7, "Clay", "Rustic", "Brown", ["Indoor garden", "Demo"]),
    ("Pebble Footed Bowl", "Ceramics", 64, 9, 7, "Clay", "Organic", "Gray", ["Handmade", "Demo"]),
    ("Rounded Handle Tea Cup", "Ceramics", 43, 14, 7, "Clay", "Minimal", "Beige", ["Everyday", "Demo"]),
    ("Layered Form Flower Vase", "Ceramics", 105, 4, 7, "Clay", "Organic", "White", ["One of a kind", "Demo"]),
    ("Textured Clay Soap Dish", "Ceramics", 31, 18, 7, "Clay", "Minimal", "Brown", ["New", "Demo"]),
    ("Organic Rim Pasta Bowl", "Ceramics", 59, 11, 7, "Clay", "Organic", "White", ["Handmade", "Demo"]),
    ("Hand-thrown Table Bowl", "Ceramics", 71, 8, 7, "Clay", "Rustic", "Gray", ["Bestseller", "Demo"]),
    ("Geometric Wooden Bookends", "Home objects", 79, 6, 8, "Wood", "Modern", "Brown", ["One of a kind", "Demo"]),
    ("Minimal Oak Desk Organizer", "Home objects", 66, 10, 8, "Wood", "Minimal", "Brown", ["Everyday", "Demo"]),
    ("Carved Wooden Incense Holder", "Home objects", 41, 12, 8, "Wood", "Rustic", "Brown", ["Handmade", "Demo"]),
]

SELLERS = {
    2: "North Loop Knits", 4: "Aster Metalworks", 5: "Field Note Stitchery",
    6: "Kindred Flame", 7: "Morrow Clay Studio", 8: "Thread & Timber",
}


def valid_image(data: bytes) -> bool:
    return (
        data.startswith(b"\xff\xd8\xff")
        or data.startswith(b"\x89PNG\r\n\x1a\n")
        or (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


def slug(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")


def prepare_images() -> list[dict[str, str]]:
    if len(SOURCE_FILES) != 34 or len({hashlib.sha256((REVIEW_DIR / f).read_bytes()).hexdigest() for f in SOURCE_FILES}) != 34:
        raise RuntimeError("the selected source images are not 34 distinct files")
    rows = []
    for offset, source_name in enumerate(SOURCE_FILES):
        source = REVIEW_DIR / source_name
        if not source.is_file():
            raise RuntimeError(f"missing source image: {source_name}")
        data = source.read_bytes()
        if len(data) < 10_000 or not valid_image(data):
            raise RuntimeError(f"source image is not usable: {source_name}")
        product_id = 13 + offset
        target = PRODUCT_DIR / f"demo-product-{product_id:02d}.jpg"
        target.write_bytes(data)
        rows.append({
            "product_id": str(product_id),
            "source_filename": source_name,
            "image_filename": target.name,
            "image_reference": f"/assets/photos/products/{target.name}",
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": str(len(data)),
        })
    return rows


def source_metadata() -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    path = ROOT / "assets/photos/recovered-photo-source-candidates.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            filename = row.get("image_filename", "")
            if filename and filename not in result and row.get("source_recovery_status"):
                result[filename] = row
    return result


def write_manifest(image_rows: list[dict[str, str]]) -> None:
    metadata = source_metadata()
    fields = [
        "product_id", "name", "category", "seller_id", "image_filename",
        "image_reference", "source_filename", "source_page_url",
        "direct_image_url", "photographer", "platform", "license_status",
        "usage_type", "demo_data_status", "visual_match_status", "sha256", "bytes",
    ]
    output = []
    for image, data in zip(image_rows, DEMO):
        name = data[0]
        source = metadata.get(image["source_filename"], {})
        output.append({
            **image,
            "name": name,
            "category": data[1],
            "seller_id": str(data[4]),
            "source_page_url": source.get("source_page_url", ""),
            "direct_image_url": source.get("direct_image_url", ""),
            "photographer": source.get("photographer", ""),
            "platform": source.get("platform", ""),
            "license_status": source.get("license_status", "NOT_VERIFIED"),
            "usage_type": "DEMO_ONLY",
            "demo_data_status": "INVENTED_DEMO_CATALOG_DATA",
            "visual_match_status": "SOURCE_REVIEWED_CANDIDATE",
        })
    with MANIFEST.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output)


def update_css(image_rows: list[dict[str, str]]) -> None:
    current = CSS.read_text(encoding="utf-8")
    marker = "/* Existing-12 recovered real-photo overrides */"
    if marker in current:
        current = current.split(marker, 1)[0].rstrip() + "\n"
    lines = ["/* Demo products 13–46 local-photo overrides */"]
    for row in image_rows:
        product_id = row["product_id"]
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


def restore_and_insert(image_rows: list[dict[str, str]]) -> None:
    if not ORIGINAL_DB.is_file():
        raise RuntimeError(f"missing original database backup: {ORIGINAL_DB}")
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    backup = sqlite3.connect(ORIGINAL_DB)
    backup.row_factory = sqlite3.Row
    try:
        active_rows = con.execute("SELECT * FROM products WHERE id BETWEEN 1 AND 12 ORDER BY id").fetchall()
        original_rows = backup.execute("SELECT * FROM products WHERE id BETWEEN 1 AND 12 ORDER BY id").fetchall()
        if len(active_rows) != 12 or len(original_rows) != 12:
            raise RuntimeError("both active and original databases must contain Products 1–12")
        active_by_id = {row["id"]: row for row in active_rows}
        original_by_id = {row["id"]: row for row in original_rows}
        protected = [key for key in active_rows[0].keys() if key not in {"image", "images", "created_at", "updated_at"}]
        for product_id in range(1, 13):
            for key in protected:
                if active_by_id[product_id][key] != original_by_id[product_id][key]:
                    raise RuntimeError(f"original business field changed for Product {product_id}: {key}")
        existing_ids = {row[0] for row in con.execute("SELECT id FROM products")}
        existing_demo_ids = existing_ids.intersection(range(13, 47))
        if (
            existing_demo_ids
            and existing_demo_ids != set(range(13, 46))
            and existing_demo_ids != set(range(13, 47))
        ):
            raise RuntimeError("unexpected partial demo catalog exists; refusing duplicate insertion")
        insert_offsets = (
            [33] if existing_demo_ids == set(range(13, 46))
            else [] if existing_demo_ids == set(range(13, 47))
            else list(range(34))
        )
        names = {row[0] for row in con.execute("SELECT name FROM products")}
        if len(names.intersection({DEMO[offset][0] for offset in insert_offsets})):
            raise RuntimeError("a demo product name already exists")
        con.execute("BEGIN IMMEDIATE")
        for product_id in range(1, 13):
            con.execute(
                "UPDATE products SET image=?, images=? WHERE id=?",
                (original_by_id[product_id]["image"], original_by_id[product_id]["images"], product_id),
            )
        now = datetime.now(timezone.utc).isoformat()
        for offset in insert_offsets:
            data = DEMO[offset]
            product_id = 13 + offset
            name, category, price, stock, seller_id, material, style, color, tags = data
            image = image_rows[offset]["image_reference"]
            con.execute(
                """INSERT INTO products
                (id,slug,name,artisan,studio,category,price,price_cents,
                 compare_at_price,compare_at_price_cents,currency,image,images,
                 description,details,material,style,color,tag,materials,tags,
                 stock,reserved_stock,rating,reviews_count,featured,status,artisan_id,
                 created_at,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    product_id, slug(name), name, SELLERS[seller_id], SELLERS[seller_id],
                    category, float(price), price * 100, None, None, "USD", image,
                    json.dumps([image]),
                    f"{name} is a thoughtfully made demo piece with a tactile finish and a versatile presence in the home.",
                    json.dumps({"Collection": "FABRIX demo catalog", "Data status": "Invented demo data"}),
                    material, style, color, tags[0], json.dumps([material]), json.dumps(tags),
                    stock, 0, 4.8, 0, 0, "Published", seller_id, now, now,
                ),
            )
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        backup.close()
        con.close()


def main() -> int:
    image_rows = prepare_images()
    write_manifest(image_rows)
    restore_and_insert(image_rows)
    update_css(image_rows)
    print("Restored Products 1–12 and inserted Products 13–46.")
    print(f"Manifest: {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
