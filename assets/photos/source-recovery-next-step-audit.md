# FABRIX — Source Recovery Audit and Download Readiness

## Current verified package state

- Baseline package: `FABRIX_P3_26_source_recovery.zip`
- Approved demo-placeholder products: 82
- Rejected products: 6
- Candidate source-page records: 113
- Approved products with at least one candidate page: 82 / 82
- Approved products still without a candidate page: None
- Candidate records from Pexels: 104
- Candidate records from other source platforms: 9
- Existing original catalog photos remain unchanged.

## Important distinction

A candidate source-page URL is **not** a direct image URL and does not prove that the page image is the exact approved visual. All candidate records remain `RECOVERED_CANDIDATE`, `NEEDS_VISUAL_MATCH`, and `NOT_VERIFIED` for licensing. They must not be represented as final product-photo approvals.

The current `catalog-photo-sources.json` contains 82 visually approved placeholder records, but its `source_page_url` and `direct_image_url` fields are still empty for those records. The 113 candidate records are kept separately in `recovered-photo-source-candidates.csv`; they have not been promoted into the download registry.

## Downloader behavior confirmed from source

`scripts/download_catalog_placeholders.py` downloads only records in `catalog-photo-sources.json` where:
1. `visual_status` is `APPROVED`;
2. `direct_image_url` is non-empty;
3. the response is a valid JPEG, PNG, or WebP image and is no larger than 8 MB.

It skips empty `direct_image_url` values. It does not resolve product-page URLs into image URLs. Therefore, running it against the current registry would not download these 82 candidate photos.

## Pexels direct-image retrieval

Official Pexels API documentation states that photo responses include `src.original`, which is the direct original-image URL, along with photographer and photo-page metadata. The API requires an API key in the `Authorization` header. The current Pexels API landing page indicates that new API-key issuance is paused. See:
- https://www.pexels.com/api/documentation/
- https://www.pexels.com/api/

No API key was present in the supplied project package, and no direct image URLs have been fabricated.

## Safe next actions

1. Visually inspect candidate source pages against the already approved placeholder references, and choose one source per product.
2. For Pexels candidates, obtain `src.original` through an already-issued API key if one is available; otherwise resolve each selected page's actual image URL from its page source without guessing URL patterns.
3. Record the exact direct image URL, photographer, source page, attribution, and license status in `catalog-photo-sources.json`.
4. Download only after a candidate is visually selected. Keep the six rejected products excluded.
5. Run the downloader in dry-run mode first, then download, then run asset and application checks.
6. Do not modify `data/fabrix.db`; this photo workflow must remain independent of catalog/database seeding.

## Integrity / scope

This audit package adds this report only. It does not download images, change product records, modify the database, alter the existing 12 original photos, or promote any candidate to final approval.
