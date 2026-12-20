#!/usr/bin/env python3
"""Reconcile exported gallery decisions with the recovery candidate CSV."""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECOVERY = ROOT / "assets/photos/recovered-photo-source-candidates.csv"
DECISIONS = ROOT / "assets/photos/photo-review/fabrix-photo-review-decisions.csv"
RECONCILED = ROOT / "assets/photos/photo-review/reconciled-review-decisions.csv"
REPORT = ROOT / "assets/photos/photo-review/review-reconciliation-report.md"
REJECTED_PRODUCTS = {"26", "33", "43", "53", "54", "80"}
DECISION_MAP = {
    "approved": "APPROVED_VISUAL_MATCH",
    "rejected": "REJECTED",
    "better": "NEEDS_BETTER_IMAGE",
    "not_reviewed": "NOT_REVIEWED",
    "NOT_REVIEWED": "NOT_REVIEWED",
}


def key_for(row: dict[str, str]) -> str:
    return f"{row['product_id']}::{row.get('image_filename', '').strip()}"


def esc(value: str) -> str:
    return (value or "").replace("|", "\\|").replace("\n", " ")


def main() -> int:
    with RECOVERY.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        recovery_rows = list(reader)
        recovery_fields = list(reader.fieldnames or [])
    with DECISIONS.open(encoding="utf-8-sig", newline="") as stream:
        decision_rows = list(csv.DictReader(stream))

    recovery_by_key = {}
    duplicate_recovery_keys = []
    for row in recovery_rows:
        candidate_key = key_for(row)
        if row.get("image_filename", "").strip():
            if candidate_key in recovery_by_key:
                duplicate_recovery_keys.append(candidate_key)
            recovery_by_key[candidate_key] = row

    decisions_by_key = {}
    duplicate_decision_keys = []
    invalid_keys = []
    invalid_decisions = []
    for row in decision_rows:
        candidate_key = row.get("candidate_key", "").strip()
        decision = row.get("decision", "").strip()
        if candidate_key in decisions_by_key:
            duplicate_decision_keys.append(candidate_key)
        decisions_by_key[candidate_key] = row
        if candidate_key not in recovery_by_key:
            invalid_keys.append(candidate_key)
        if decision not in DECISION_MAP:
            invalid_decisions.append(f"{candidate_key}: {decision}")

    matched = set()
    for row in recovery_rows:
        candidate_key = key_for(row)
        exported = decisions_by_key.get(candidate_key)
        normalized = DECISION_MAP.get(exported.get("decision", "").strip(), "NOT_REVIEWED") if exported else "NOT_REVIEWED"
        row["visual_review_decision"] = normalized
        # This is intentionally separate from visual review and remains pending
        # for every row, including visually approved candidates.
        row["final_asset_approval_status"] = "NOT_APPROVED"
        row["license_status"] = "NOT_VERIFIED"
        if exported:
            matched.add(candidate_key)

    for field in ("visual_review_decision", "final_asset_approval_status"):
        if field not in recovery_fields:
            recovery_fields.append(field)
    with RECOVERY.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=recovery_fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(recovery_rows)

    reconciled_fields = [
        "candidate_key", "product_id", "product_name", "decision",
        "visual_review_decision", "final_asset_approval_status",
        "photographer", "platform", "source_page_url", "direct_image_url",
        "license_status", "original_visual_match_status", "image_filename",
    ]
    with RECONCILED.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=reconciled_fields)
        writer.writeheader()
        for exported in decision_rows:
            source = recovery_by_key.get(exported["candidate_key"], {})
            normalized = DECISION_MAP.get(exported.get("decision", "").strip(), "NOT_REVIEWED")
            writer.writerow({
                "candidate_key": exported["candidate_key"],
                "product_id": source.get("product_id", exported.get("product_id", "")),
                "product_name": source.get("product_name", exported.get("product_name", "")),
                "decision": exported.get("decision", ""),
                "visual_review_decision": normalized,
                "final_asset_approval_status": "NOT_APPROVED",
                "photographer": source.get("photographer", exported.get("photographer", "")),
                "platform": source.get("platform", exported.get("platform", "")),
                "source_page_url": source.get("source_page_url", exported.get("source_page_url", "")),
                "direct_image_url": source.get("direct_image_url", ""),
                "license_status": "NOT_VERIFIED",
                "original_visual_match_status": source.get("original_visual_match_status", "NEEDS_VISUAL_MATCH"),
                "image_filename": source.get("image_filename", exported.get("image_filename", "")),
            })

    approved = [row for row in recovery_rows if row["visual_review_decision"] == "APPROVED_VISUAL_MATCH"]
    exported_unreviewed = [row for row in decision_rows if DECISION_MAP.get(row.get("decision", "")) == "NOT_REVIEWED"]
    all_unreviewed = [row for row in recovery_rows
                      if row.get("image_filename", "").strip()
                      and row["visual_review_decision"] == "NOT_REVIEWED"]
    no_review_image = [row for row in recovery_rows if not row.get("image_filename", "").strip()]
    approved_products = sorted({row["product_id"] for row in approved}, key=int)
    all_products = sorted({row["product_id"] for row in recovery_rows}, key=int)
    no_approved_products = [pid for pid in all_products if pid not in approved_products and pid not in REJECTED_PRODUCTS]

    shared: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in approved:
        shared[row["source_page_url"]].append(row)
    shared = {url: rows for url, rows in shared.items() if len({r["product_id"] for r in rows}) > 1}

    report = [
        "# FABRIX — Review decision reconciliation",
        "",
        "## Summary",
        "",
        f"- Exported decision rows: {len(decision_rows)}.",
        f"- Approved visual candidates: {len(approved)}.",
        f"- NOT_REVIEWED decisions in export: {len(exported_unreviewed)}.",
        f"- Reconciled recovery rows: {len(recovery_rows)}; {len(no_review_image)} rows have no downloaded review image and remain `NOT_REVIEWED`.",
        f"- Products with at least one approved visual candidate: {len(approved_products)}.",
        f"- Products with no approved visual candidate: {len(no_approved_products)}.",
        f"- Unmatched candidate keys: {len(invalid_keys)}.",
        f"- Invalid decision values: {len(invalid_decisions)}.",
        "",
        "All rows retain `license_status=NOT_VERIFIED`. Visual approval is not final asset approval; every row retains `final_asset_approval_status=NOT_APPROVED`.",
        "",
        "## Approved visual candidates",
        "",
        "| Candidate key | Product | Product name | Platform | Photographer | Source |",
        "|---|---:|---|---|---|---|",
    ]
    for row in approved:
        report.append(f"| `{esc(key_for(row))}` | {row['product_id']} | {esc(row['product_name'])} | {esc(row['platform'])} | {esc(row['photographer'])} | [source]({row['source_page_url']}) |")

    report += ["", "## Unreviewed candidates", "", f"The exported gallery contains {len(exported_unreviewed)} NOT_REVIEWED rows. These are the reviewable candidates with downloaded images.", "", "| Candidate key | Product | Product name |", "|---|---:|---|"]
    for row in all_unreviewed:
        report.append(f"| `{esc(key_for(row))}` | {row['product_id']} | {esc(row['product_name'])} |")
    report += ["", "## Candidate records without a downloaded review image", "", f"{len(no_review_image)} recovery records have no image filename, so no gallery decision key exists for them. They remain `NOT_REVIEWED` and were not inferred as rejected.", "", "| Product | Product name | Platform | Source page |", "|---:|---|---|---|"]
    for row in no_review_image:
        report.append(f"| {row['product_id']} | {esc(row['product_name'])} | {esc(row['platform'])} | [source]({row['source_page_url']}) |")

    report += ["", "## Products with at least one approved visual candidate", ""]
    report.append(", ".join(approved_products) or "None")
    report += ["", "## Products with no approved visual candidate", ""]
    report.append(", ".join(no_approved_products) or "None")
    report += ["", "## Shared approved source pages requiring suitability review", ""]
    if shared:
        report.append("| Shared source URL | Approved products |")
        report.append("|---|---|")
        for url, rows in sorted(shared.items()):
            products = ", ".join(sorted({r["product_id"] for r in rows}, key=int))
            report.append(f"| [{url}]({url}) | {products} |")
    else:
        report.append("None.")
    report += [
        "",
        "Known shared-source cases explicitly flagged:",
        "",
        "- Silver Parrot Earrings: products 13, 17, 25.",
        "- Carnelian ring: products 15, 24, 27.",
        "- Egyptian jewelry: products 23, 28.",
        "",
        "These candidates and decisions were preserved; none was removed or reassigned.",
        "",
        "## Validation",
        "",
        f"- Duplicate recovery keys: {len(duplicate_recovery_keys)}.",
        f"- Duplicate exported decision keys: {len(duplicate_decision_keys)}.",
        f"- Unmatched keys: {', '.join(invalid_keys) if invalid_keys else 'None'}.",
        f"- Invalid decisions: {', '.join(invalid_decisions) if invalid_decisions else 'None'}.",
        "- No SQLite, seed data, storefront images, product data, or catalog approval registry was changed by this reconciliation.",
    ]
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Reconciled {len(decision_rows)} exported decisions against {len(recovery_rows)} recovery rows.")
    print(f"Approved={len(approved)} NOT_REVIEWED(export)={len(exported_unreviewed)} products={len(approved_products)}")
    print(f"Unmatched={len(invalid_keys)} invalid={len(invalid_decisions)} shared={len(shared)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
