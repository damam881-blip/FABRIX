# FABRIX — Review decision reconciliation

## Summary

- Exported decision rows: 56.
- Approved visual candidates: 13.
- NOT_REVIEWED decisions in export: 43.
- Reconciled recovery rows: 158; 102 rows have no downloaded review image and remain `NOT_REVIEWED`.
- Products with at least one approved visual candidate: 11.
- Products with no approved visual candidate: 71.
- Unmatched candidate keys: 0.
- Invalid decision values: 0.

All rows retain `license_status=NOT_VERIFIED`. Visual approval is not final asset approval; every row retains `final_asset_approval_status=NOT_APPROVED`.

## Approved visual candidates

| Candidate key | Product | Product name | Platform | Photographer | Source |
|---|---:|---|---|---|---|
| `14::product-014-source-16684958.bin` | 14 | Solstice Layered Necklace | Pexels | Sandro Tavares | [source](https://www.pexels.com/photo/close-up-of-woman-necklaces-16684958/) |
| `15::product-015-source-7958718.bin` | 15 | Hammered Moon Ring | Pexels | Ron Lach | [source](https://www.pexels.com/photo/close-up-photo-of-a-person-wearing-a-silver-ring-7958718/) |
| `20::product-020-source-official-1ee9e4e8494a.bin` | 20 | Double Arc Ear Cuff | NonPierced | Not stated | [source](https://nonpierced.com/en/products/ear-cuff-dubbel-zilver) |
| `29::product-029-source-official-f9d2b6d03070.bin` | 29 | Textured Petal Studs | Futari | Not stated | [source](https://futari.in/products/bloom-textured-brass-petal-studs) |
| `13::product-013-source-wikimedia-5abea1d4e681.bin` | 13 | Twisted Arc Silver Earrings | Wikimedia Commons | Selena Deckelmann | [source](https://commons.wikimedia.org/wiki/File%3ASilver_Parrot_Earrings.jpg) |
| `14::product-014-source-wikimedia-3e589494b910.bin` | 14 | Solstice Layered Necklace | Wikimedia Commons | Didier Descouens | [source](https://commons.wikimedia.org/wiki/File%3ACollier_MHNT_ETH_2012_23_112.jpg) |
| `15::product-015-source-wikimedia-b76a59080566.bin` | 15 | Hammered Moon Ring | Wikimedia Commons | Unknown | [source](https://commons.wikimedia.org/wiki/File%3ACarnelian_ring_stone_with_gold_band_set_in_a_silver_ring_MET_DP142796.jpg) |
| `17::product-017-source-wikimedia-5abea1d4e681.bin` | 17 | Pebble Drop Earrings | Wikimedia Commons | Selena Deckelmann | [source](https://commons.wikimedia.org/wiki/File%3ASilver_Parrot_Earrings.jpg) |
| `23::product-023-source-wikimedia-83083f14a48e.bin` | 23 | Minimal Bar Bracelet | Wikimedia Commons | Roger Culos | [source](https://commons.wikimedia.org/wiki/File%3ABijouEgyptien_MHNT.ETH.2012.23.52.jpg) |
| `24::product-024-source-wikimedia-b76a59080566.bin` | 24 | Ripple Dome Ring | Wikimedia Commons | Unknown | [source](https://commons.wikimedia.org/wiki/File%3ACarnelian_ring_stone_with_gold_band_set_in_a_silver_ring_MET_DP142796.jpg) |
| `25::product-025-source-wikimedia-5abea1d4e681.bin` | 25 | Geometric Threader Earrings | Wikimedia Commons | Selena Deckelmann | [source](https://commons.wikimedia.org/wiki/File%3ASilver_Parrot_Earrings.jpg) |
| `27::product-027-source-wikimedia-b76a59080566.bin` | 27 | Stacked Pebble Ring | Wikimedia Commons | Unknown | [source](https://commons.wikimedia.org/wiki/File%3ACarnelian_ring_stone_with_gold_band_set_in_a_silver_ring_MET_DP142796.jpg) |
| `28::product-028-source-wikimedia-83083f14a48e.bin` | 28 | Open Form Cuff Bracelet | Wikimedia Commons | Roger Culos | [source](https://commons.wikimedia.org/wiki/File%3ABijouEgyptien_MHNT.ETH.2012.23.52.jpg) |

## Unreviewed candidates

The exported gallery contains 43 NOT_REVIEWED rows. These are the reviewable candidates with downloaded images.

| Candidate key | Product | Product name |
|---|---:|---|
| `32::product-032-source-13638771.bin` | 32 | Meadow Embroidered Cushion |
| `89::product-089-source-13211211.bin` | 89 | Chunky Loop Wall Hanging |
| `51::product-051-source-official-77a9f766cf90.bin` | 51 | Terracotta Taper Candle Set |
| `73::product-073-source-official-9be4f5941ead.bin` | 73 | Textured Clay Soap Dish |
| `88::product-088-source-official-e23e8d94f59a.bin` | 88 | Woodland Wool Coasters |
| `96::product-096-source-official-2b4d8be8fc87.bin` | 96 | Minimal Oak Desk Organizer |
| `92::product-092-source-official-4cc093a24ddd.bin` | 92 | Geometric Wooden Bookends |
| `30::product-030-source-wikimedia-3e589494b910.bin` | 30 | Linear Horizon Necklace |
| `31::product-031-source-wikimedia-3c0005d06393.bin` | 31 | Wildflower Linen Wall Hoop |
| `32::product-032-source-wikimedia-8396623d8e86.bin` | 32 | Meadow Embroidered Cushion |
| `35::product-035-source-wikimedia-db8063019879.bin` | 35 | Embroidered Garden Napkin Set |
| `37::product-037-source-wikimedia-9fba09c4b4c2.bin` | 37 | Floral Linen Pillow Cover |
| `40::product-040-source-wikimedia-d369f67b9a1d.bin` | 40 | Woven Petal Table Mat |
| `41::product-041-source-wikimedia-7ab2cab5fc88.bin` | 41 | Embroidered Herb Tea Towel |
| `44::product-044-source-wikimedia-8de7df005389.bin` | 44 | Amber Glow Beeswax Candle |
| `45::product-045-source-wikimedia-f20dd1ae9440.bin` | 45 | Botanical Pillar Candle |
| `46::product-046-source-wikimedia-b33118682c85.bin` | 46 | Cedarwood Jar Candle |
| `47::product-047-source-wikimedia-08163b2530d0.bin` | 47 | Sculpted Twist Candle |
| `48::product-048-source-wikimedia-15f6182b8679.bin` | 48 | Sandstone Candle Vessel |
| `49::product-049-source-wikimedia-0431f9ba7e53.bin` | 49 | Woodland Wick Candle |
| `55::product-055-source-wikimedia-3ed898bbfa03.bin` | 55 | Driftwood Stoneware Mug |
| `56::product-056-source-wikimedia-eba2d9b3673b.bin` | 56 | Pebble Glaze Serving Bowl |
| `57::product-057-source-wikimedia-751e221414b9.bin` | 57 | Soft Arch Ceramic Vase |
| `59::product-059-source-wikimedia-749ff940a3a4.bin` | 59 | Cloud Form Bud Vase |
| `60::product-060-source-wikimedia-b8ff9c4cb088.bin` | 60 | Earthline Ceramic Planter |
| `62::product-062-source-wikimedia-e7498ecbe30f.bin` | 62 | Sand Dune Espresso Cup |
| `63::product-063-source-wikimedia-4cb921221db6.bin` | 63 | Hand-formed Olive Dish |
| `65::product-065-source-wikimedia-6388f11670b6.bin` | 65 | Pebble Footed Bowl |
| `68::product-068-source-wikimedia-f260099c8c10.bin` | 68 | Rounded Handle Tea Cup |
| `70::product-070-source-wikimedia-44e148ef7ada.bin` | 70 | Natural Clay Utensil Holder |
| `71::product-071-source-wikimedia-4afc757919eb.bin` | 71 | Layered Form Flower Vase |
| `74::product-074-source-wikimedia-5ad1b995dfbd.bin` | 74 | Organic Rim Pasta Bowl |
| `75::product-075-source-wikimedia-d91dc09b4948.bin` | 75 | Miniature Bud Vase Trio |
| `76::product-076-source-wikimedia-afbe6bac6e5d.bin` | 76 | Hand-thrown Table Bowl |
| `78::product-078-source-wikimedia-6eb7d7da148d.bin` | 78 | Chunky Knit Throw |
| `79::product-079-source-wikimedia-819ef9a93281.bin` | 79 | Ribbed Cotton Cushion |
| `81::product-081-source-wikimedia-728d960b3b68.bin` | 81 | Pebble Knit Headband |
| `83::product-083-source-wikimedia-231861bf3aa9.bin` | 83 | Textured Knit Table Runner |
| `86::product-086-source-wikimedia-bbff8a2b9b92.bin` | 86 | Hand-knit Market Tote |
| `87::product-087-source-wikimedia-c8508349c0de.bin` | 87 | Waffle Knit Cushion Cover |
| `89::product-089-source-wikimedia-a7ad58ac31a4.bin` | 89 | Chunky Loop Wall Hanging |
| `95::product-095-source-wikimedia-0601929e17c2.bin` | 95 | Hand-carved Wooden Bowl |
| `99::product-099-source-wikimedia-3a30fd58805c.bin` | 99 | Carved Wooden Incense Holder |

## Candidate records without a downloaded review image

102 recovery records have no image filename, so no gallery decision key exists for them. They remain `NOT_REVIEWED` and were not inferred as rejected.

| Product | Product name | Platform | Source page |
|---:|---|---|---|
| 18 | Crescent Line Pendant | Pexels | [source](https://www.pexels.com/photo/close-up-of-a-pendant-on-a-chain-5740933/) |
| 22 | Sculpted Leaf Earrings | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-silver-jewelries-9430468/) |
| 31 | Wildflower Linen Wall Hoop | Pexels | [source](https://www.pexels.com/photo/handcrafted-floral-embroidery-hoop-art-35360704/) |
| 35 | Embroidered Garden Napkin Set | Pexels | [source](https://www.pexels.com/photo/elegant-table-setting-with-embroidered-napkins-28613062/) |
| 39 | Hand-Stitched Leaf Wall Art | Pexels | [source](https://www.pexels.com/photo/embroidered-leaves-on-a-cloth-and-candles-10816966/) |
| 42 | Botanical Coaster Set | Pexels | [source](https://www.pexels.com/photo/handmade-decoration-with-gifts-13969155/) |
| 44 | Amber Glow Beeswax Candle | Pexels | [source](https://www.pexels.com/photo/a-close-up-shot-of-beeswax-candles-11434947/) |
| 46 | Cedarwood Jar Candle | Pexels | [source](https://www.pexels.com/photo/close-up-photograph-of-a-candle-in-a-jar-6755742/) |
| 49 | Woodland Wick Candle | Pexels | [source](https://www.pexels.com/photo/close-up-of-candle-on-glass-6755757/) |
| 55 | Driftwood Stoneware Mug | Pexels | [source](https://www.pexels.com/photo/pottery-standing-on-a-shelf-in-ceramics-studio-15440780/) |
| 58 | Speckled Breakfast Plate Set | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-white-clay-plates-6611494/) |
| 64 | Ridged Stoneware Pitcher | Pexels | [source](https://www.pexels.com/photo/ceramic-pitcher-and-cup-on-round-wooden-tray-6962814/) |
| 68 | Rounded Handle Tea Cup | Pexels | [source](https://www.pexels.com/photo/elegant-tea-time-with-ceramic-cup-and-teapot-31371950/) |
| 69 | Sculpted Shell Trinket Dish | Pexels | [source](https://www.pexels.com/photo/elegant-ceramic-dish-with-skincare-product-30487796/) |
| 71 | Layered Form Flower Vase | Pexels | [source](https://www.pexels.com/photo/a-vase-with-a-flower-15022309/) |
| 90 | Carved Walnut Serving Tray | Pexels | [source](https://www.pexels.com/photo/rustic-wooden-tray-with-coasters-and-candle-jar-36089265/) |
| 99 | Carved Wooden Incense Holder | Pexels | [source](https://www.pexels.com/photo/burning-on-incense-sticks-6957182/) |
| 31 | Wildflower Linen Wall Hoop | Pexels | [source](https://www.pexels.com/photo/embroidery-hoop-and-fabric-with-pattern-14422198/) |
| 34 | Botanical Thread Wall Hanging | Pexels | [source](https://www.pexels.com/photo/decorative-artistic-embroidery-12977230/) |
| 34 | Botanical Thread Wall Hanging | Pexels | [source](https://www.pexels.com/photo/intricate-embroidery-in-wooden-hoop-design-35241901/) |
| 38 | Meadow Patchwork Tote | Pexels | [source](https://www.pexels.com/photo/close-up-of-knitted-clothing-5603268/) |
| 55 | Driftwood Stoneware Mug | Pexels | [source](https://www.pexels.com/photo/handmade-ceramic-mug-on-table-15440782/) |
| 56 | Pebble Glaze Serving Bowl | Pexels | [source](https://www.pexels.com/photo/handmade-clay-pottery-bowl-on-workshop-table-37042744/) |
| 57 | Soft Arch Ceramic Vase | Pexels | [source](https://www.pexels.com/photo/collection-of-handmade-ceramic-vases-in-workshop-32877675/) |
| 58 | Speckled Breakfast Plate Set | Pexels | [source](https://www.pexels.com/photo/collection-of-handmade-ceramic-tableware-in-workshop-29286723/) |
| 61 | Wavy Edge Dessert Plate | Pexels | [source](https://www.pexels.com/photo/white-round-ceramic-plate-with-brown-vase-and-stones-on-table-6739232/) |
| 64 | Ridged Stoneware Pitcher | Pexels | [source](https://www.pexels.com/photo/ceramic-cups-and-plates-6611421/) |
| 67 | Cloud Glaze Serving Platter | Pexels | [source](https://www.pexels.com/photo/handcrafted-ceramic-bowls-in-artisan-studio-32212371/) |
| 71 | Layered Form Flower Vase | Pexels | [source](https://www.pexels.com/photo/three-vases-on-a-wooden-table-20891778/) |
| 77 | Highland Wool Beanie | Pexels | [source](https://www.pexels.com/photo/ball-of-wool-and-a-knitted-fabric-20009463/) |
| 78 | Chunky Knit Throw | Pexels | [source](https://www.pexels.com/photo/ball-of-yarn-and-a-knitting-needles-on-a-stack-of-handmade-scarves-5603267/) |
| 78 | Chunky Knit Throw | Pexels | [source](https://www.pexels.com/photo/crop-unrecognizable-woman-creating-handmade-knitwear-with-wool-yarn-and-needles-7585238/) |
| 99 | Carved Wooden Incense Holder | Pexels | [source](https://www.pexels.com/photo/incense-materials-on-wooden-tray-6957062/) |
| 60 | Earthline Ceramic Planter | Pexels | [source](https://www.pexels.com/photo/clay-and-stone-flower-pots-17962516/) |
| 65 | Pebble Footed Bowl | Pexels | [source](https://www.pexels.com/photo/handcrafted-ceramic-bowls-in-artisan-studio-32212371/) |
| 77 | Highland Wool Beanie | Pexels | [source](https://www.pexels.com/photo/yellow-and-orange-knitted-beanies-on-white-surface-5881236/) |
| 13 | Twisted Arc Silver Earrings | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-silver-jewelries-9430463/) |
| 31 | Wildflower Linen Wall Hoop | Pexels | [source](https://www.pexels.com/photo/handmade-floral-embroidery-hanging-on-the-wall-11416284/) |
| 44 | Amber Glow Beeswax Candle | Pexels | [source](https://www.pexels.com/photo/close-up-of-handcrafted-beeswax-candles-40720577/) |
| 57 | Soft Arch Ceramic Vase | Pexels | [source](https://www.pexels.com/photo/close-up-photo-of-handcrafted-ceramic-vase-9858450/) |
| 78 | Chunky Knit Throw | Pexels | [source](https://www.pexels.com/photo/wool-knitted-blanket-in-close-up-photography-7717500/) |
| 93 | Natural Edge Wall Shelf | Pexels | [source](https://www.pexels.com/photo/wooden-shelves-mounted-on-the-wall-9565966/) |
| 97 | Wooden Arch Wall Decor | Pexels | [source](https://www.pexels.com/photo/a-wooden-shelf-with-decorations-14176327/) |
| 23 | Minimal Bar Bracelet | Pexels | [source](https://www.pexels.com/photo/top-view-of-silver-bracelets-and-rings-21906835/) |
| 28 | Open Form Cuff Bracelet | Pexels | [source](https://www.pexels.com/photo/elegant-silver-bracelet-and-ring-fashion-shoot-29986273/) |
| 79 | Ribbed Cotton Cushion | Pexels | [source](https://www.pexels.com/photo/canvas-box-on-a-tablecloth-4064082/) |
| 77 | Highland Wool Beanie | Pexels | [source](https://www.pexels.com/photo/cozy-winter-knits-beanie-and-sweaters-on-display-30263573/) |
| 90 | Carved Walnut Serving Tray | Pexels | [source](https://www.pexels.com/photo/wooden-tray-on-the-table-6633448/) |
| 95 | Hand-carved Wooden Bowl | Pexels | [source](https://www.pexels.com/photo/handcrafted-wooden-bowl-and-spoon-on-rustic-table-37097144/) |
| 24 | Ripple Dome Ring | Pexels | [source](https://www.pexels.com/photo/silver-colored-ring-1653227/) |
| 76 | Hand-thrown Table Bowl | Pexels | [source](https://www.pexels.com/photo/handcrafted-ceramic-bowls-in-artisan-studio-32212371/) |
| 82 | Soft Loop Baby Blanket | Pexels | [source](https://www.pexels.com/photo/knitted-sweater-inside-a-woven-bag-5789581/) |
| 91 | Sculpted Oak Candle Holder | Pexels | [source](https://www.pexels.com/photo/vintage-wooden-candle-holders-15983627/) |
| 45 | Botanical Pillar Candle | Pexels | [source](https://www.pexels.com/photo/close-up-of-handcrafted-beeswax-candles-40720577/) |
| 50 | Warm Linen Candle Tin | Pexels | [source](https://www.pexels.com/photo/handmade-soy-wax-candles-6634662/) |
| 62 | Sand Dune Espresso Cup | Pexels | [source](https://www.pexels.com/photo/close-up-of-freshly-brewed-espresso-in-ceramic-cup-34381044/) |
| 59 | Cloud Form Bud Vase | Pexels | [source](https://www.pexels.com/photo/artistic-handmade-ceramic-vase-on-soft-background-28486205/) |
| 50 | Warm Linen Candle Tin | Pexels | [source](https://www.pexels.com/photo/candle-in-a-jar-with-a-blank-label-12336392/) |
| 52 | Lavender Evening Candle | Pexels | [source](https://www.pexels.com/photo/a-candle-near-dried-flowers-6755744/) |
| 62 | Sand Dune Espresso Cup | Pexels | [source](https://www.pexels.com/photo/ceramic-cups-on-marble-table-4466240/) |
| 57 | Soft Arch Ceramic Vase | Pexels | [source](https://www.pexels.com/photo/flower-vase-on-a-table-6707632/) |
| 36 | Wild Stem Fabric Bookmark Set | Pexels | [source](https://www.pexels.com/photo/handmade-book-cover-on-a-desk-8523150/) |
| 37 | Floral Linen Pillow Cover | Pexels | [source](https://www.pexels.com/photo/canvas-box-on-a-tablecloth-4064082/) |
| 83 | Textured Knit Table Runner | Pexels | [source](https://www.pexels.com/photo/rustic-display-of-handmade-linen-and-textiles-33829425/) |
| 48 | Sandstone Candle Vessel | Pexels | [source](https://www.pexels.com/photo/artistic-ceramic-candle-holders-on-wooden-table-28486210/) |
| 74 | Organic Rim Pasta Bowl | Pexels | [source](https://www.pexels.com/photo/ceramic-bowl-and-cups-on-wooden-surface-9733269/) |
| 66 | Matte Clay Dinner Plate | Pexels | [source](https://www.pexels.com/photo/ceramic-bowls-and-ropes-on-brown-wooden-shelf-9736669/) |
| 36 | Wild Stem Fabric Bookmark Set | Pexels | [source](https://www.pexels.com/photo/handmade-botanical-bookmark-with-watercolor-acorns-34334767/) |
| 86 | Hand-knit Market Tote | Pexels | [source](https://www.pexels.com/photo/close-up-photo-of-knitted-tote-bag-9736984/) |
| 98 | Rustic Timber Coaster Set | Pexels | [source](https://www.pexels.com/photo/warm-afternoon-tea-with-handmade-coasters-29889871/) |
| 66 | Matte Clay Dinner Plate | Pexels | [source](https://www.pexels.com/photo/a-close-up-shot-of-saucers-and-bowls-on-a-wooden-shelf-6692128/) |
| 98 | Rustic Timber Coaster Set | Pexels | [source](https://www.pexels.com/photo/rustic-wooden-tray-with-coasters-and-candle-jar-36089265/) |
| 59 | Cloud Form Bud Vase | Pexels | [source](https://www.pexels.com/photo/a-small-vase-with-tiny-white-flowers-16207096/) |
| 48 | Sandstone Candle Vessel | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-candle-holders-on-wooden-tray-6945369/) |
| 91 | Sculpted Oak Candle Holder | Pexels | [source](https://www.pexels.com/photo/decorative-candles-on-wooden-holders-37023119/) |
| 23 | Minimal Bar Bracelet | Pexels | [source](https://www.pexels.com/photo/silver-bangle-on-white-surface-9145355/) |
| 25 | Geometric Threader Earrings | Pexels | [source](https://www.pexels.com/photo/top-view-of-handmade-jewelry-lying-on-wooden-and-ceramic-trays-7679889/) |
| 99 | Carved Wooden Incense Holder | Pexels | [source](https://www.pexels.com/photo/incense-on-wooden-tray-15124258/) |
| 41 | Embroidered Herb Tea Towel | Pexels | [source](https://www.pexels.com/photo/wrinkled-embroidered-napkin-25524045/) |
| 97 | Wooden Arch Wall Decor | Pexels | [source](https://www.pexels.com/photo/minimalistic-home-decorations-8987436/) |
| 16 | Organic Wave Cuff | Pexels | [source](https://www.pexels.com/photo/silver-jewelry-displayed-on-stone-9144540/) |
| 17 | Pebble Drop Earrings | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-silver-jewelries-9430463/) |
| 21 | Sunburst Pendant Necklace | Pexels | [source](https://www.pexels.com/photo/display-of-necklace-9430995/) |
| 19 | Textured Orbit Ring | Pexels | [source](https://www.pexels.com/photo/silver-ring-in-a-studio-16274914/) |
| 27 | Stacked Pebble Ring | Pexels | [source](https://www.pexels.com/photo/silver-rings-on-white-stone-9145359/) |
| 56 | Pebble Glaze Serving Bowl | Pexels | [source](https://www.pexels.com/photo/close-up-of-ceramic-mugs-standing-on-a-wooden-surface-15440831/) |
| 58 | Speckled Breakfast Plate Set | Pexels | [source](https://www.pexels.com/photo/close-up-shot-of-white-ceramic-cups-and-bowls-7674562/) |
| 71 | Layered Form Flower Vase | Pexels | [source](https://www.pexels.com/photo/collection-of-handmade-ceramic-vases-in-workshop-32877675/) |
| 76 | Hand-thrown Table Bowl | Pexels | [source](https://www.pexels.com/photo/handmade-clay-pottery-bowl-on-workshop-table-37042744/) |
| 40 | Woven Petal Table Mat | Pexels | [source](https://www.pexels.com/photo/flowers-in-a-glass-vase-on-a-table-with-a-crocheted-cloth-15586912/) |
| 47 | Sculpted Twist Candle | Pexels | [source](https://www.pexels.com/photo/top-view-shot-of-lighted-candlesticks-on-a-wooden-surface-14641612/) |
| 63 | Hand-formed Olive Dish | Pexels | [source](https://www.pexels.com/photo/close-up-of-traditional-stone-salt-dish-6377300/) |
| 81 | Pebble Knit Headband | Pexels | [source](https://www.pexels.com/photo/portrait-of-woman-posing-with-hairband-16883642/) |
| 84 | Nordic Ribbed Mittens | Pexels | [source](https://www.pexels.com/photo/close-up-of-a-winter-coat-6615665/) |
| 94 | Timber Arc Photo Frame | Pexels | [source](https://www.pexels.com/photo/vintage-wooden-photo-frame-with-polaroids-30173140/) |
| 70 | Natural Clay Utensil Holder | Pexels | [source](https://www.pexels.com/photo/white-and-gray-concrete-utensil-holder-on-white-white-kitchen-countertop-8251825/) |
| 72 | Speckled Stoneware Canister | Pexels | [source](https://www.pexels.com/photo/kitchenware-on-a-counter-top-11385963/) |
| 75 | Miniature Bud Vase Trio | Pexels | [source](https://www.pexels.com/photo/close-up-of-decorative-vases-14608172/) |
| 100 | Layered Wood Display Stand | Pexels | [source](https://www.pexels.com/photo/elegant-presentation-of-mooncakes-on-tiered-stand-36706911/) |
| 30 | Linear Horizon Necklace | Pexels | [source](https://www.pexels.com/photo/display-of-necklace-9430995/) |
| 85 | Cloud Stitch Neck Warmer | GMC Distribution catalogue | [source](https://www.gmcdistribution.com/wp-content/uploads/2024/10/TUVA-PUBLISHING-2024-CATALOGUE.pdf#page=96) |
| 87 | Waffle Knit Cushion Cover | Passion for Linen catalogue | [source](https://cdn.webshopapp.com/shops/161231/files/480090546/catalogue-passion-for-linen-2025-2026.pdf#page=84) |

## Products with at least one approved visual candidate

13, 14, 15, 17, 20, 23, 24, 25, 27, 28, 29

## Products with no approved visual candidate

16, 18, 19, 21, 22, 30, 31, 32, 34, 35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 50, 51, 52, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100

## Shared approved source pages requiring suitability review

| Shared source URL | Approved products |
|---|---|
| [https://commons.wikimedia.org/wiki/File%3ABijouEgyptien_MHNT.ETH.2012.23.52.jpg](https://commons.wikimedia.org/wiki/File%3ABijouEgyptien_MHNT.ETH.2012.23.52.jpg) | 23, 28 |
| [https://commons.wikimedia.org/wiki/File%3ACarnelian_ring_stone_with_gold_band_set_in_a_silver_ring_MET_DP142796.jpg](https://commons.wikimedia.org/wiki/File%3ACarnelian_ring_stone_with_gold_band_set_in_a_silver_ring_MET_DP142796.jpg) | 15, 24, 27 |
| [https://commons.wikimedia.org/wiki/File%3ASilver_Parrot_Earrings.jpg](https://commons.wikimedia.org/wiki/File%3ASilver_Parrot_Earrings.jpg) | 13, 17, 25 |

Known shared-source cases explicitly flagged:

- Silver Parrot Earrings: products 13, 17, 25.
- Carnelian ring: products 15, 24, 27.
- Egyptian jewelry: products 23, 28.

These candidates and decisions were preserved; none was removed or reassigned.

## Validation

- Duplicate recovery keys: 0.
- Duplicate exported decision keys: 0.
- Unmatched keys: None.
- Invalid decisions: None.
- No SQLite, seed data, storefront images, product data, or catalog approval registry was changed by this reconciliation.
