"""Idempotent development seed data for the FABRIX backend."""
from __future__ import annotations

import os
import secrets
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal, init_db
from .models import OrderItem, Product, SellerApplication, SellerOrder, Store, User
from .security import hash_password
from .utils import money_to_cents, slugify, utcnow

INFERRED = {
    1: ("Metal", "Modern", "Silver"),
    2: ("Natural fiber", "Rustic", "Beige"),
    3: ("Natural fiber", "Minimal", "Gray"),
    4: ("Natural fiber", "Rustic", "Beige"),
    5: ("Clay", "Minimal", "Gray"),
    6: ("Wood", "Rustic", "Brown"),
    7: ("Clay", "Minimal", "Beige"),
    8: ("Metal", "Modern", "Silver"),
    9: ("Natural fiber", "Rustic", "Beige"),
    10: ("Wood", "Rustic", "Brown"),
    11: ("Clay", "Minimal", "Gray"),
    12: ("Natural fiber", "Minimal", "White"),
}

CATALOG = [
    (1, "Sculpted arch earrings", "Aster Metalworks", 46, "Jewelry", "Low stock", 3),
    (2, "Ribbed beeswax candle", "Kindred Flame", 32, "Home objects", "New", 16),
    (3, "Hand-knit pebble scarf", "North Loop Knits", 64, "Fiber & textile", "Natural fibers", 10),
    (4, "Botanical linen hoop", "Field Note Stitchery", 52, "Fiber & textile", "Made to order", 8),
    (5, "Cloudline ceramic vase", "Morrow Clay Studio", 78, "Ceramics", "Bestseller", 9),
    (6, "Woven ember wall piece", "Thread & Timber", 124, "Home objects", "One of a kind", 1),
    (7, "Hand-thrown cup set", "Morrow Clay Studio", 58, "Ceramics", "New", 8),
    (8, "Hammered silver pendant", "Aster Metalworks", 42, "Jewelry", "Small batch", 4),
    (9, "Loom-woven cotton runner", "North Loop Knits", 88, "Fiber & textile", "Natural fibers", 5),
    (10, "Carved oak bookend", "Thread & Timber", 72, "Home objects", "One of a kind", 1),
    (11, "Speckled stoneware bowl", "Morrow Clay Studio", 54, "Ceramics", "Bestseller", 11),
    (12, "Soft linen table cloth", "Field Note Stitchery", 95, "Fiber & textile", "Made by hand", 7),
]

EXTRA_PRODUCT_DATA = {
    1: {
        "description": "Hand-shaped silver arch earrings with an organic, sculptural outline.",
        "details": {"Dimensions": "Approx. 4 × 2 cm"},
    },
    2: {
        "description": "A softly scented beeswax candle poured by hand in small batches.",
        "details": {"Dimensions": "Approx. 10 × 6 cm"},
    },
    3: {
        "description": "A hand-knit scarf in a soft natural-fiber blend, made for everyday warmth.",
        "details": {"Dimensions": "Approx. 175 × 28 cm"},
    },
    4: {
        "description": "Botanical linen hoop embroidery, stitched by hand in a small studio.",
        "details": {"Dimensions": "Approx. 20 cm"},
    },
    5: {
        "description": "A softly sculpted stoneware vase, wheel-thrown and finished by hand. Its cloud-white glaze breaks gently over the natural texture, making every piece subtly different.",
        "details": {"Dimensions": "18 × 12 cm", "Origin": "Portland, OR", "Maker": "Mira Chen"},
    },
    6: {
        "description": "A one-of-a-kind woven wall piece combining wood and fiber in warm ember tones.",
        "details": {"Dimensions": "Approx. 35 × 45 cm"},
    },
}

# Products 13–46 are invented demo catalog data paired with reviewed local
# editorial photographs. Sellers are resolved by stable studio names rather
# than database IDs so fresh and existing databases seed consistently.
# Tuple fields: id, name, studio, price, category, stock, material, style,
# color, tags, description, dimensions.
DEMO_CATALOG = [
    (13, "Twisted Arc Silver Earrings", "Aster Metalworks", 68, "Jewelry", 7, "Metal", "Modern", "Silver",
     ("Handmade", "Demo"), "Hand-shaped silver earrings with a twisted, sculptural arc and a softly polished finish.", "Approx. 4 cm drop"),
    (14, "Solstice Layered Necklace", "Aster Metalworks", 96, "Jewelry", 5, "Metal", "Modern", "Silver",
     ("Small batch", "Demo"), "A layered fine-chain necklace with a warm sunlit pendant, finished and assembled by hand.", "Approx. 45 cm chain"),
    (15, "Hammered Moon Ring", "Aster Metalworks", 54, "Jewelry", 9, "Metal", "Modern", "Silver",
     ("Handmade", "Demo"), "A crescent-inspired silver band with a gently hammered surface that catches the light.", "Approx. 8 mm band"),
    (16, "Double Arc Ear Cuff", "Aster Metalworks", 38, "Jewelry", 12, "Metal", "Modern", "Silver",
     ("New", "Demo"), "A sculptural ear cuff formed from two balanced silver arcs for an effortless everyday accent.", "Approx. 2.5 cm"),
    (17, "Minimal Bar Bracelet", "Aster Metalworks", 72, "Jewelry", 6, "Metal", "Minimal", "Silver",
     ("Small batch", "Demo"), "A clean silver bar bracelet with a slender chain and an adjustable hand-finished clasp.", "Approx. 18 cm"),
    (18, "Ripple Dome Ring", "Aster Metalworks", 61, "Jewelry", 8, "Metal", "Organic", "Gold",
     ("Handmade", "Demo"), "A softly domed ring with rippled gold-toned detailing and a comfortable rounded band.", "Approx. 12 mm face"),
    (19, "Textured Petal Studs", "Aster Metalworks", 44, "Jewelry", 14, "Metal", "Organic", "Gold",
     ("New", "Demo"), "Small floral stud earrings with layered petal textures and a soft gold-toned finish.", "Approx. 1.2 cm"),
    (20, "Wildflower Linen Wall Hoop", "Field Note Stitchery", 57, "Fiber & textile", 6, "Natural fiber", "Rustic", "Multicolor",
     ("Made to order", "Demo"), "A hand-stitched wildflower meadow worked in colorful threads on natural linen in a display hoop.", "Approx. 23 cm diameter"),
    (21, "Meadow Embroidered Cushion", "Thread & Timber", 74, "Home objects", 10, "Natural fiber", "Rustic", "Multicolor",
     ("Handmade", "Demo"), "A soft natural-fiber cushion decorated with a hand-embroidered floral meadow across the front.", "Approx. 45 × 45 cm"),
    (22, "Embroidered Garden Napkin Set", "Field Note Stitchery", 46, "Fiber & textile", 18, "Natural fiber", "Rustic", "White",
     ("Set of 2", "Demo"), "A pair of soft washable napkins finished with delicate garden embroidery along the border.", "Approx. 40 × 40 cm each"),
    (23, "Floral Linen Pillow Cover", "Field Note Stitchery", 62, "Fiber & textile", 11, "Natural fiber", "Rustic", "Multicolor",
     ("Handmade", "Demo"), "A breathable linen pillow cover with a hand-stitched floral motif and a hidden envelope closure.", "Approx. 45 × 45 cm"),
    (24, "Woven Petal Table Mat", "North Loop Knits", 36, "Fiber & textile", 16, "Natural fiber", "Rustic", "Beige",
     ("Natural fibers", "Demo"), "A flat-woven table mat with a subtle petal border that brings warm texture to everyday meals.", "Approx. 35 cm diameter"),
    (25, "Embroidered Herb Tea Towel", "Field Note Stitchery", 29, "Fiber & textile", 22, "Natural fiber", "Minimal", "White",
     ("Everyday", "Demo"), "An absorbent cotton tea towel accented with fine herb embroidery and a hanging loop.", "Approx. 45 × 65 cm"),
    (26, "Chunky Knit Throw", "North Loop Knits", 118, "Fiber & textile", 5, "Wool", "Rustic", "Gray",
     ("Warm layers", "Demo"), "A generously sized chunky-knit throw in soft wool, made for slow evenings and layered sofas.", "Approx. 120 × 150 cm"),
    (27, "Ribbed Cotton Cushion", "Field Note Stitchery", 48, "Home objects", 13, "Cotton", "Minimal", "Gray",
     ("Natural fibers", "Demo"), "A softly ribbed cotton cushion cover with a calm neutral palette and tactile woven texture.", "Approx. 45 × 45 cm"),
    (28, "Hand-knit Market Tote", "North Loop Knits", 82, "Fiber & textile", 8, "Wool", "Minimal", "Brown",
     ("Everyday", "Demo"), "A roomy hand-knit market tote with sturdy handles, ideal for groceries, books and studio days.", "Approx. 38 × 35 cm"),
    (29, "Waffle Knit Cushion Cover", "Field Note Stitchery", 52, "Home objects", 9, "Cotton", "Minimal", "Beige",
     ("Handmade", "Demo"), "A lightweight waffle-weave cushion cover with a relaxed drape and warm beige tone.", "Approx. 45 × 45 cm"),
    (30, "Woodland Wool Coasters", "Thread & Timber", 34, "Home objects", 20, "Wool", "Rustic", "Brown",
     ("Set of 4", "Demo"), "Four felted wool coasters in woodland browns to protect tabletops and add cozy texture.", "Approx. 10 cm diameter each"),
    (31, "Chunky Loop Wall Hanging", "Thread & Timber", 88, "Home objects", 4, "Natural fiber", "Rustic", "Beige",
     ("One of a kind", "Demo"), "A sculptural wall hanging of chunky loops and knotted natural fibers on a wooden dowel.", "Approx. 45 × 70 cm"),
    (32, "Terracotta Taper Candle Set", "Kindred Flame", 42, "Home objects", 15, "Wax", "Rustic", "Terracotta",
     ("Set of 3", "Demo"), "Three hand-dipped taper candles in warm terracotta tones for unhurried dinners and quiet evenings.", "Approx. 24 cm tall each"),
    (33, "Driftwood Stoneware Mug", "Morrow Clay Studio", 39, "Ceramics", 12, "Clay", "Rustic", "Brown",
     ("Handmade", "Demo"), "A wheel-thrown stoneware mug finished in a layered brown glaze inspired by driftwood and river stones.", "Approx. 350 ml"),
    (34, "Pebble Glaze Serving Bowl", "Morrow Clay Studio", 86, "Ceramics", 7, "Clay", "Organic", "Gray",
     ("Bestseller", "Demo"), "A broad serving bowl with a softly mottled pebble glaze, shaped for shared salads and seasonal fruit.", "Approx. 26 cm diameter"),
    (35, "Soft Arch Ceramic Vase", "Morrow Clay Studio", 92, "Ceramics", 6, "Clay", "Minimal", "White",
     ("One of a kind", "Demo"), "A sculptural white vase with a gentle arching silhouette and a smooth satin glaze.", "Approx. 24 cm tall"),
    (36, "Cloud Form Bud Vase", "Morrow Clay Studio", 47, "Ceramics", 10, "Clay", "Minimal", "Beige",
     ("New", "Demo"), "A small rounded bud vase with a cloud-soft profile and a warm beige glaze for single stems.", "Approx. 12 cm tall"),
    (37, "Earthline Ceramic Planter", "Morrow Clay Studio", 68, "Ceramics", 8, "Clay", "Rustic", "Brown",
     ("Indoor garden", "Demo"), "A hand-thrown planter with an earthy brown glaze and a discreet drainage hole for indoor greenery.", "Approx. 16 cm diameter"),
    (38, "Pebble Footed Bowl", "Morrow Clay Studio", 64, "Ceramics", 9, "Clay", "Organic", "Gray",
     ("Handmade", "Demo"), "A footed ceramic bowl with a rounded pebble form, ideal for keys, fruit or a small serving.", "Approx. 18 cm diameter"),
    (39, "Rounded Handle Tea Cup", "Morrow Clay Studio", 43, "Ceramics", 14, "Clay", "Minimal", "Beige",
     ("Everyday", "Demo"), "A hand-thrown tea cup with a generous rounded handle and a soft beige glaze for daily rituals.", "Approx. 280 ml"),
    (40, "Layered Form Flower Vase", "Morrow Clay Studio", 105, "Ceramics", 4, "Clay", "Organic", "White",
     ("One of a kind", "Demo"), "A layered sculptural vase with overlapping curled forms and a chalk-white matte finish.", "Approx. 27 cm tall"),
    (41, "Textured Clay Soap Dish", "Morrow Clay Studio", 31, "Ceramics", 18, "Clay", "Minimal", "Brown",
     ("New", "Demo"), "A small hand-built soap dish with a gently textured surface and raised edge to keep bars dry.", "Approx. 13 × 9 cm"),
    (42, "Organic Rim Pasta Bowl", "Morrow Clay Studio", 59, "Ceramics", 11, "Clay", "Organic", "White",
     ("Handmade", "Demo"), "A wide shallow pasta bowl with a softly uneven rim and a bright speckled white glaze.", "Approx. 23 cm diameter"),
    (43, "Hand-thrown Table Bowl", "Morrow Clay Studio", 71, "Ceramics", 8, "Clay", "Rustic", "Gray",
     ("Bestseller", "Demo"), "A generous hand-thrown table bowl with a rustic gray glaze, made for family-style serving.", "Approx. 24 cm diameter"),
    (44, "Geometric Wooden Bookends", "Thread & Timber", 79, "Home objects", 6, "Wood", "Modern", "Brown",
     ("One of a kind", "Demo"), "A pair of geometric wooden bookends shaped from warm hardwood and finished with natural oil.", "Approx. 12 × 15 cm each"),
    (45, "Minimal Oak Desk Organizer", "Thread & Timber", 66, "Home objects", 10, "Wood", "Minimal", "Brown",
     ("Everyday", "Demo"), "A compact oak desk organizer with dedicated slots for pens, notes and small desk essentials.", "Approx. 24 × 12 cm"),
    (46, "Carved Wooden Incense Holder", "Thread & Timber", 41, "Home objects", 12, "Wood", "Rustic", "Brown",
     ("Handmade", "Demo"), "A hand-carved wooden incense holder with a slim groove and catch tray for ash.", "Approx. 28 cm long"),
]

CURATED_FEATURED = {5, 6, 1, 2, 3, 4}


def _seed_users(db: Session) -> None:
    if os.getenv("FABRIX_SEED_DEMO_USERS", "1") != "1":
        return
    now = utcnow()
    accounts = [
        ("buyer@example.com", "Demo12345", "FABRIX Buyer", "customer", None, False),
        ("artisan@example.com", "Demo12345", "Nora Ellis", "artisan", "North Loop Knits", True),
        ("admin@example.com", "Admin12345", "FABRIX Admin", "admin", None, False),
    ]
    for email, password, name, role, studio, can_sell in accounts:
        if db.scalar(select(User).where(User.email == email)):
            continue
        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name=name,
            role=role,
            can_shop=True,
            can_sell=can_sell,
            studio_name=studio,
            studio_story="Textile studio focused on slow, considered knitting and weaving." if studio else None,
        )
        db.add(user)
        db.flush()
        if studio:
            db.add(
                Store(
                    user_id=user.id,
                    name=studio,
                    story=user.studio_story or "",
                    craft="Textiles",
                    state="Approved",
                    notes="Seeded artisan studio.",
                    submitted_at=now,
                    approved_at=now,
                )
            )
            db.add(
                SellerApplication(
                    user_id=user.id,
                    studio_name=studio,
                    craft="Textiles",
                    story=user.studio_story or "",
                    status="approved",
                    reviewed_at=now,
                )
            )


def _product_specs() -> list[dict]:
    specs: list[dict] = []
    for product_id, name, maker, price, category, tag, stock in CATALOG:
        material, style, color = INFERRED.get(product_id, (None, None, None))
        extra = dict(EXTRA_PRODUCT_DATA.get(product_id, {}))
        image = f"/assets/photos/products/product-{product_id:02d}.jpg"
        specs.append({
            "id": product_id,
            "name": name,
            "maker": maker,
            "price": price,
            "category": category,
            "tag": tag,
            "stock": stock,
            "material": material,
            "style": style,
            "color": color,
            "tags": [tag, "Handmade"] if tag else ["Handmade"],
            "description": extra.get("description"),
            "details": extra.get("details", {}),
            "image": image,
            "rating": 4.9,
            "featured": product_id in CURATED_FEATURED,
        })
    for (
        product_id,
        name,
        maker,
        price,
        category,
        stock,
        material,
        style,
        color,
        tags,
        description,
        dimensions,
    ) in DEMO_CATALOG:
        image = f"/assets/photos/products/demo-product-{product_id:02d}.jpg"
        specs.append({
            "id": product_id,
            "name": name,
            "maker": maker,
            "price": price,
            "category": category,
            "tag": tags[0],
            "stock": stock,
            "material": material,
            "style": style,
            "color": color,
            "tags": list(tags),
            "description": description,
            "details": {
                "Dimensions": dimensions,
                "Collection": "FABRIX demo catalog",
                "Data status": "Invented demo data",
            },
            "image": image,
            "rating": 4.8,
            "featured": False,
        })
    return specs


def _seed_products(db: Session) -> None:
    specs = _product_specs()
    makers = sorted({spec["maker"] for spec in specs})
    owners: dict[str, User] = {}
    for maker in makers:
        owner = db.scalar(select(User).where(User.studio_name == maker))
        if owner is None:
            email = f"catalog-{slugify(maker)}@seed.invalid"
            owner = db.scalar(select(User).where(User.email == email))
        if owner is None:
            owner = User(
                email=email,
                password_hash=hash_password(secrets.token_urlsafe(32)),
                full_name=f"{maker} catalog owner",
                role="artisan",
                can_shop=True,
                can_sell=True,
                studio_name=maker,
                studio_story=f"Catalog store for {maker}.",
            )
            db.add(owner)
            db.flush()
        owner.can_sell = True
        owners[maker] = owner
        store = db.scalar(select(Store).where(Store.user_id == owner.id))
        if store is None:
            db.add(
                Store(
                    user_id=owner.id,
                    name=maker,
                    story=owner.studio_story or "",
                    craft="Textiles" if "Knits" in maker or "Stitchery" in maker else "Handmade",
                    state="Approved",
                    notes="Seeded catalog store.",
                    submitted_at=utcnow(),
                    approved_at=utcnow(),
                )
            )
    db.flush()

    existing_ids = set(db.scalars(select(Product.id)).all())
    existing_slugs = set(db.scalars(select(Product.slug)).all())
    for spec in specs:
        slug = slugify(spec["name"])
        if spec["id"] in existing_ids or slug in existing_slugs:
            continue
        owner = owners[spec["maker"]]
        db.add(
            Product(
                id=spec["id"],
                artisan_id=owner.id,
                slug=slug,
                name=spec["name"],
                artisan=spec["maker"],
                studio=spec["maker"],
                category=spec["category"],
                price=float(spec["price"]),
                price_cents=money_to_cents(spec["price"]),
                image=spec["image"],
                images=[spec["image"]],
                description=spec["description"],
                details=spec["details"],
                material=spec["material"],
                style=spec["style"],
                color=spec["color"],
                tag=spec["tag"],
                materials=[spec["material"]] if spec["material"] else [],
                tags=spec["tags"],
                stock=spec["stock"],
                rating=spec["rating"],
                reviews_count=0,
                featured=spec["featured"],
                status="Published",
            )
        )
        existing_ids.add(spec["id"])
        existing_slugs.add(slug)
    db.flush()


def seed_database() -> None:
    init_db()
    db = SessionLocal()
    try:
        _seed_users(db)
        _seed_products(db)
        for seller_order in db.scalars(select(SellerOrder)).all():
            if seller_order.seller_user_id is not None:
                continue
            item = db.scalar(
                select(OrderItem).where(OrderItem.seller_order_id == seller_order.id)
            )
            if item and item.product_id:
                product = db.get(Product, item.product_id)
                if product and product.artisan_id:
                    seller_order.seller_user_id = product.artisan_id
        for product in db.scalars(select(Product)).all():
            product.price_cents = money_to_cents(product.price)
            product.compare_at_price_cents = (
                money_to_cents(product.compare_at_price)
                if product.compare_at_price is not None
                else None
            )
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
    print("FABRIX development data seeded.")
