# FABRIX ? Combined catalog photo recovery report

## Final counts

- Candidate records: 158 across 82 approved products.
- New accessible source pages processed: 52 (45 Wikimedia Commons, 7 official HTML pages).
- New direct image URLs recovered: 52.
- New images downloaded successfully: 52.
- Existing Pexels direct URLs/images preserved: 4.
- Total direct URLs in the candidate CSV: 56.
- Products represented in the review gallery: 52 / 82.
- Products still missing a review image: 30.
- Products with multiple candidate records: 56.

## Missing products

`16, 18, 19, 21, 22, 34, 36, 38, 39, 42, 50, 52, 58, 61, 64, 66, 67, 69, 72, 77, 82, 84, 85, 90, 91, 93, 94, 97, 98, 100`

## Source processing

- The 91 previously blocked Pexels pages were not retried.
- Wikimedia Commons REST search and official `imageinfo` responses were processed in resumable batches of 10. Direct URLs came from Wikimedia responses; no CDN URL was guessed.
- The 9 existing non-Pexels records were inspected. Seven official HTML product pages exposed usable image metadata and were downloaded. The two catalogue PDFs (products 85 and 87) exposed no direct image URL and were skipped rather than treating a PDF as a photo.
- Unsplash and Pixabay page checks returned HTTP 403 in this environment. No protection was bypassed and no candidate was fabricated from them.
- Wikimedia products with no relevant result: 37. Details are in `assets/photos/alternative-source-failures.txt`.
- Official source failures: `assets/photos/official-source-failures.txt`.
- Rejected products `26`, `33`, `43`, `53`, `54`, and `80` were excluded throughout.

## Review output

- Gallery: `assets/photos/photo-review/index.html`
- Review image files: 56 total, all passed image decoding/signature validation.
- Alternative progress: `assets/photos/alternative-source-progress.json`

## Safety and verification

- Every candidate remains `original_visual_match_status=NEEDS_VISUAL_MATCH`.
- Every candidate remains `license_status=NOT_VERIFIED`.
- `catalog-photo-sources.json` was not promoted or marked approved.
- SQLite database was not modified; `seed.py` was not run.
- Existing storefront images under `assets/photos/products/` were not replaced.
- Tests: **43 passed**.
- Asset verification: **FABRIX OK: 16 pages; 12/12 locally downloaded photos**.

Review the gallery manually before approving any visual match or licensing information.
