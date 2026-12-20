# FABRIX Products 1?46 Restoration and Demo Expansion

## Database safety

- Fresh backup: `data/fabrix.db.backup_restore12_add34_20261219_212334`
- Products 1?12 restored from the existing backup by updating only `image` and `images`.
- Products 13?46 inserted transactionally with valid seller IDs.
- No seed script was run; no users, stores, orders, or other records were deleted.

## Demo products

| ID | Name | Category | Seller ID | Image |
|---:|---|---|---:|---|
| 13 | Twisted Arc Silver Earrings | Jewelry | 4 | `/assets/photos/products/demo-product-13.jpg` |
| 14 | Solstice Layered Necklace | Jewelry | 4 | `/assets/photos/products/demo-product-14.jpg` |
| 15 | Hammered Moon Ring | Jewelry | 4 | `/assets/photos/products/demo-product-15.jpg` |
| 16 | Double Arc Ear Cuff | Jewelry | 4 | `/assets/photos/products/demo-product-16.jpg` |
| 17 | Minimal Bar Bracelet | Jewelry | 4 | `/assets/photos/products/demo-product-17.jpg` |
| 18 | Ripple Dome Ring | Jewelry | 4 | `/assets/photos/products/demo-product-18.jpg` |
| 19 | Textured Petal Studs | Jewelry | 4 | `/assets/photos/products/demo-product-19.jpg` |
| 20 | Wildflower Linen Wall Hoop | Fiber & textile | 5 | `/assets/photos/products/demo-product-20.jpg` |
| 21 | Meadow Embroidered Cushion | Home objects | 8 | `/assets/photos/products/demo-product-21.jpg` |
| 22 | Embroidered Garden Napkin Set | Fiber & textile | 5 | `/assets/photos/products/demo-product-22.jpg` |
| 23 | Floral Linen Pillow Cover | Fiber & textile | 5 | `/assets/photos/products/demo-product-23.jpg` |
| 24 | Woven Petal Table Mat | Fiber & textile | 2 | `/assets/photos/products/demo-product-24.jpg` |
| 25 | Embroidered Herb Tea Towel | Fiber & textile | 5 | `/assets/photos/products/demo-product-25.jpg` |
| 26 | Chunky Knit Throw | Fiber & textile | 2 | `/assets/photos/products/demo-product-26.jpg` |
| 27 | Ribbed Cotton Cushion | Home objects | 5 | `/assets/photos/products/demo-product-27.jpg` |
| 28 | Hand-knit Market Tote | Fiber & textile | 2 | `/assets/photos/products/demo-product-28.jpg` |
| 29 | Waffle Knit Cushion Cover | Home objects | 5 | `/assets/photos/products/demo-product-29.jpg` |
| 30 | Woodland Wool Coasters | Home objects | 8 | `/assets/photos/products/demo-product-30.jpg` |
| 31 | Chunky Loop Wall Hanging | Home objects | 8 | `/assets/photos/products/demo-product-31.jpg` |
| 32 | Terracotta Taper Candle Set | Home objects | 6 | `/assets/photos/products/demo-product-32.jpg` |
| 33 | Driftwood Stoneware Mug | Ceramics | 7 | `/assets/photos/products/demo-product-33.jpg` |
| 34 | Pebble Glaze Serving Bowl | Ceramics | 7 | `/assets/photos/products/demo-product-34.jpg` |
| 35 | Soft Arch Ceramic Vase | Ceramics | 7 | `/assets/photos/products/demo-product-35.jpg` |
| 36 | Cloud Form Bud Vase | Ceramics | 7 | `/assets/photos/products/demo-product-36.jpg` |
| 37 | Earthline Ceramic Planter | Ceramics | 7 | `/assets/photos/products/demo-product-37.jpg` |
| 38 | Pebble Footed Bowl | Ceramics | 7 | `/assets/photos/products/demo-product-38.jpg` |
| 39 | Rounded Handle Tea Cup | Ceramics | 7 | `/assets/photos/products/demo-product-39.jpg` |
| 40 | Layered Form Flower Vase | Ceramics | 7 | `/assets/photos/products/demo-product-40.jpg` |
| 41 | Textured Clay Soap Dish | Ceramics | 7 | `/assets/photos/products/demo-product-41.jpg` |
| 42 | Organic Rim Pasta Bowl | Ceramics | 7 | `/assets/photos/products/demo-product-42.jpg` |
| 43 | Hand-thrown Table Bowl | Ceramics | 7 | `/assets/photos/products/demo-product-43.jpg` |
| 44 | Geometric Wooden Bookends | Home objects | 8 | `/assets/photos/products/demo-product-44.jpg` |
| 45 | Minimal Oak Desk Organizer | Home objects | 8 | `/assets/photos/products/demo-product-45.jpg` |
| 46 | Carved Wooden Incense Holder | Home objects | 8 | `/assets/photos/products/demo-product-46.jpg` |

## Validation

- Final catalog: **46 products**, IDs 1?46.
- Original 12 business fields match `data/fabrix.db.backup_existing12_20261219_210444`; original image references restored.
- Demo image manifest: `assets/photos/demo-products-13-46-manifest.csv`.
- 34 demo image files are locally present, valid, and SHA-256 distinct.
- Foreign-key check: 0 violations.
- Recommendation endpoint tested for IDs 1, 5, 13, 20, 32, and 46: source excluded, no duplicates, descending scores, valid image references, and cross-catalog results.
- Product listing and detail pages verified through the running API; Product 46 renders `demo-product-46.jpg` and similar products.
- Automated tests: **44 passed**.

## Limitations

- Demo product names, descriptions, prices, stock, attributes, and seller assignments are explicitly invented demo data.
- Source license values remain `NOT_VERIFIED`; no production reuse clearance is claimed.
- The 34 sources remain candidate imagery and should receive final human visual/licensing review before commercial publication.
