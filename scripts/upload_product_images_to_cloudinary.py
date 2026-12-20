"""Upload the 46 FABRIX product images to Cloudinary and sync their URLs.

The workflow is intentionally split into three explicit phases:

* ``dry-run`` validates credentials, local files, database references and
  existing Cloudinary assets without uploading or changing the database.
* ``upload`` uploads missing assets with deterministic public IDs, verifies all
  46 assets and writes the manifest. It never updates the database.
* ``sync`` re-verifies the manifest and remote assets, then transactionally
  updates only ``products.cloudinary_url`` and ``products.cloudinary_public_id``.

Secrets are read from the existing ``.env`` via python-dotenv and are never
printed. The Cloudinary SDK is configured explicitly with HTTPS delivery.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config import CLOUDINARY_PRODUCT_FOLDER  # noqa: E402

EXPECTED_PRODUCT_COUNT = 46
PRODUCTS_DIR_REL = Path("assets") / "photos" / "products"
MANIFEST_REL = Path("assets") / "photos" / "cloudinary-upload-manifest.json"
ENV_KEYS = (
    ("cloud_name", "CLOUDINARY_CLOUD_NAME"),
    ("api_key", "CLOUDINARY_API_KEY"),
    ("api_secret", "CLOUDINARY_API_SECRET"),
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
VALID_MANIFEST_STATUSES = {"uploaded", "skipped"}


class WorkflowError(RuntimeError):
    """A safe, reportable workflow failure without secret material."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_credentials(env: dict[str, str] | None = None) -> dict[str, str]:
    """Read and validate all three Cloudinary credentials from the environment."""
    source = os.environ if env is None else env
    credentials = {
        key: str(source.get(env_name, "")).strip()
        for key, env_name in ENV_KEYS
    }
    missing = [env_name for key, env_name in ENV_KEYS if not credentials.get(key)]
    if missing:
        raise WorkflowError(
            "Cloudinary configuration is missing required environment variables: "
            + ", ".join(missing)
        )
    return credentials


def resolve_database_path(
    database_url: str | None = None, base_dir: Path | None = None
) -> Path:
    """Resolve the SQLite database path from an explicit URL or the environment."""
    base = (base_dir or ROOT).resolve()
    url = database_url or os.getenv("FABRIX_DATABASE_URL") or (
        f"sqlite:///{(base / 'data' / 'fabrix.db').as_posix()}"
    )
    if url.startswith("sqlite:///"):
        raw_path = url[len("sqlite:///") :]
    elif url.startswith("sqlite://"):
        raw_path = url[len("sqlite://") :]
    else:
        raise WorkflowError("Only SQLite database URLs are supported by this workflow")
    path = Path(raw_path)
    if not path.is_absolute():
        path = (base / path).resolve()
    return path


def _connect_sqlite(path: Path, *, readonly: bool = False) -> sqlite3.Connection:
    if not path.is_file():
        raise WorkflowError(f"Database file not found: {path}")
    # Read-only phases never issue writes; a normal connection avoids Windows
    # SQLite URI path quirks while preserving the no-change contract.
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def _table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _load_products(connection: sqlite3.Connection) -> list[dict[str, Any]]:
    columns = _table_columns(connection, "products")
    required = {"id", "slug", "image", "images"}
    if not required.issubset(columns):
        raise WorkflowError("Products table is missing required local image fields")
    select_columns = ["id", "slug", "image", "images"]
    if "cloudinary_url" in columns:
        select_columns.append("cloudinary_url")
    if "cloudinary_public_id" in columns:
        select_columns.append("cloudinary_public_id")
    rows = [
        dict(row)
        for row in connection.execute(
            f"SELECT {', '.join(select_columns)} FROM products ORDER BY id"
        )
    ]
    if len(rows) != EXPECTED_PRODUCT_COUNT:
        raise WorkflowError(
            f"Expected {EXPECTED_PRODUCT_COUNT} products, found {len(rows)}"
        )
    ids = [int(row["id"]) for row in rows]
    if len(set(ids)) != len(ids):
        raise WorkflowError("Duplicate product IDs found in products table")
    return rows


def _slug_component(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", str(value).strip().lower())
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned or "product"


def expected_public_id(product: dict[str, Any]) -> str:
    """Deterministic public ID, e.g. fabrix/products/product-001-..."""
    return (
        f"{CLOUDINARY_PRODUCT_FOLDER}/product-{int(product['id']):03d}-"
        f"{_slug_component(product['slug'])}"
    )


def _local_image_path(
    product: dict[str, Any], base_dir: Path, products_dir: Path
) -> tuple[str, Path, str]:
    db_image = str(product.get("image") or "").strip()
    if not db_image:
        raise WorkflowError(f"Product {product['id']} has no local image reference")
    if not db_image.startswith("/assets/"):
        raise WorkflowError(
            f"Product {product['id']} image reference is not a local /assets/ path"
        )
    relative = db_image.lstrip("/")
    path = (base_dir / relative).resolve()
    try:
        path.relative_to(products_dir)
    except ValueError as exc:
        raise WorkflowError(
            f"Product {product['id']} image reference is outside the product photo folder"
        ) from exc
    if not path.is_file():
        raise WorkflowError(
            f"Product {product['id']} local image is missing: {db_image}"
        )
    raw = path.read_bytes()
    if len(raw) < 4 or not raw.startswith(b"\xff\xd8\xff"):
        raise WorkflowError(
            f"Product {product['id']} local image is not a valid JPEG: {db_image}"
        )
    sha256 = hashlib.sha256(raw).hexdigest()
    try:
        images = json.loads(product.get("images") or "[]")
    except (TypeError, ValueError) as exc:
        raise WorkflowError(
            f"Product {product['id']} has an invalid images field"
        ) from exc
    if not isinstance(images, list):
        raise WorkflowError(f"Product {product['id']} images field is not a list")
    if images and db_image not in images:
        raise WorkflowError(
            f"Product {product['id']} image is not referenced by its images list"
        )
    return db_image, path, sha256


def load_and_validate_sources(
    connection: sqlite3.Connection,
    *,
    base_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Validate the 46 database references, files and unique SHA-256 hashes."""
    base = (base_dir or ROOT).resolve()
    products_dir = (base / PRODUCTS_DIR_REL).resolve()
    products = _load_products(connection)
    entries: list[dict[str, Any]] = []
    seen_paths: set[Path] = set()
    seen_hashes: dict[str, int] = {}
    seen_public_ids: set[str] = set()
    for product in products:
        local_path, path, sha256 = _local_image_path(product, base, products_dir)
        if path in seen_paths:
            raise WorkflowError(
                f"Duplicate local image reference for product {product['id']}"
            )
        seen_paths.add(path)
        if sha256 in seen_hashes:
            raise WorkflowError(
                "Duplicate local image content detected for products "
                f"{seen_hashes[sha256]} and {product['id']}"
            )
        seen_hashes[sha256] = int(product["id"])
        public_id = expected_public_id(product)
        if public_id in seen_public_ids:
            raise WorkflowError(f"Duplicate Cloudinary public ID: {public_id}")
        seen_public_ids.add(public_id)
        entries.append(
            {
                "product_id": int(product["id"]),
                "slug": str(product["slug"]),
                "local_path": local_path,
                "source_path": path,
                "sha256": sha256,
                "public_id": public_id,
            }
        )
    return entries


def _is_https_url(value: Any) -> bool:
    if not isinstance(value, str) or not value.startswith("https://"):
        return False
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def extract_sha256(resource: dict[str, Any] | None) -> str | None:
    """Extract the source SHA-256 metadata from a Cloudinary resource response."""
    if not isinstance(resource, dict):
        return None
    candidates: list[Any] = []

    def add_from_mapping(mapping: Any) -> None:
        if not isinstance(mapping, dict):
            return
        candidates.append(mapping.get("sha256"))
        for nested_key in ("custom", "context"):
            nested = mapping.get(nested_key)
            if isinstance(nested, dict):
                candidates.append(nested.get("sha256"))
            elif isinstance(nested, str):
                add_from_string(nested)

    def add_from_string(value: str) -> None:
        text = value.strip()
        if not text:
            return
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                add_from_mapping(parsed)
                return
        for part in text.split("|"):
            if "=" in part:
                key, candidate = part.split("=", 1)
                if key.strip() == "sha256":
                    candidates.append(candidate.strip())

    context = resource.get("context")
    if isinstance(context, dict):
        add_from_mapping(context)
    elif isinstance(context, str):
        add_from_string(context)
    metadata = resource.get("metadata")
    if isinstance(metadata, dict):
        add_from_mapping(metadata)
    for candidate in candidates:
        if isinstance(candidate, str):
            normalized = candidate.strip().lower()
            if SHA256_RE.fullmatch(normalized):
                return normalized
    return None


class CloudinaryGateway:
    """Small wrapper around the official Cloudinary Python SDK."""

    def __init__(self, credentials: dict[str, str]) -> None:
        try:
            import cloudinary
            import cloudinary.api
            import cloudinary.exceptions
            import cloudinary.uploader
        except ImportError as exc:  # pragma: no cover - dependency is pinned
            raise WorkflowError("Cloudinary Python SDK is not installed") from exc
        self._cloudinary = cloudinary
        self._api = cloudinary.api
        self._uploader = cloudinary.uploader
        self._exceptions = cloudinary.exceptions
        cloudinary.config(
            cloud_name=credentials["cloud_name"],
            api_key=credentials["api_key"],
            api_secret=credentials["api_secret"],
            secure=True,
        )

    def ping(self) -> Any:
        try:
            response = self._api.ping()
        except Exception as exc:
            raise WorkflowError(
                f"Cloudinary authentication failed ({exc.__class__.__name__})"
            ) from exc
        if isinstance(response, dict) and response.get("status") not in (None, "ok"):
            raise WorkflowError("Cloudinary authentication failed")
        return response

    def get_resource(self, public_id: str) -> dict[str, Any] | None:
        try:
            resource = self._api.resource(
                public_id, resource_type="image", type="upload"
            )
        except self._exceptions.NotFound:
            return None
        except Exception as exc:
            raise WorkflowError(
                f"Cloudinary asset lookup failed for {public_id} "
                f"({exc.__class__.__name__})"
            ) from exc
        if not isinstance(resource, dict):
            raise WorkflowError(f"Unexpected Cloudinary response for {public_id}")
        return resource

    def upload(
        self, source_path: Path, public_id: str, sha256: str, product_id: int
    ) -> dict[str, Any]:
        try:
            response = self._uploader.upload(
                str(source_path),
                public_id=public_id,
                resource_type="image",
                type="upload",
                overwrite=False,
                unique_filename=False,
                use_filename=False,
                context={"sha256": sha256, "product_id": str(product_id)},
            )
        except Exception as exc:
            raise WorkflowError(
                f"Cloudinary upload failed for {public_id} "
                f"({exc.__class__.__name__})"
            ) from exc
        if not isinstance(response, dict):
            raise WorkflowError(f"Unexpected Cloudinary upload response for {public_id}")
        return response


def _authenticate(gateway: Any, output: Callable[[str], None]) -> None:
    try:
        gateway.ping()
    except WorkflowError:
        output("Cloudinary authentication: FAILED")
        raise
    except Exception as exc:
        output("Cloudinary authentication: FAILED")
        raise WorkflowError(
            f"Cloudinary authentication failed ({exc.__class__.__name__})"
        ) from exc
    output("Cloudinary authentication: SUCCESS")


def _remote_state(
    gateway: Any, entry: dict[str, Any]
) -> tuple[str, dict[str, Any] | None]:
    """Classify a remote asset as missing, matching or conflict."""
    resource = gateway.get_resource(entry["public_id"])
    if resource is None:
        return "missing", None
    if resource.get("public_id") not in (None, entry["public_id"]):
        return "conflict", resource
    remote_sha = extract_sha256(resource)
    if remote_sha != entry["sha256"]:
        return "conflict", resource
    if not _is_https_url(resource.get("secure_url")):
        return "conflict", resource
    return "matching", resource


def _inspect_remote_assets(
    gateway: Any, entries: list[dict[str, Any]]
) -> dict[str, Any]:
    missing: list[dict[str, Any]] = []
    matching: list[tuple[dict[str, Any], dict[str, Any]]] = []
    conflicts: list[dict[str, Any]] = []
    for entry in entries:
        state, resource = _remote_state(gateway, entry)
        if state == "missing":
            missing.append(entry)
        elif state == "matching":
            matching.append((entry, resource))  # type: ignore[arg-type]
        else:
            conflicts.append(entry)
    return {"missing": missing, "matching": matching, "conflicts": conflicts}


def _verify_all_remote(
    gateway: Any, entries: list[dict[str, Any]]
) -> dict[int, dict[str, Any]]:
    verified: dict[int, dict[str, Any]] = {}
    for entry in entries:
        state, resource = _remote_state(gateway, entry)
        if state != "matching" or resource is None:
            raise WorkflowError(
                f"Cloudinary asset verification failed for product {entry['product_id']} "
                f"({state})"
            )
        verified[entry["product_id"]] = resource
    return verified


def _manifest_payload(
    entries: list[dict[str, Any]],
    verified: dict[int, dict[str, Any]],
    statuses: dict[int, str],
) -> dict[str, Any]:
    items = []
    for entry in entries:
        resource = verified[entry["product_id"]]
        items.append(
            {
                "product_id": entry["product_id"],
                "slug": entry["slug"],
                "local_path": entry["local_path"],
                "sha256": entry["sha256"],
                "public_id": entry["public_id"],
                "secure_url": resource.get("secure_url"),
                "upload_status": statuses[entry["product_id"]],
            }
        )
    return {
        "schema_version": 1,
        "folder": CLOUDINARY_PRODUCT_FOLDER,
        "generated_at": _utc_now(),
        "total": len(items),
        "items": items,
    }


def _write_manifest(manifest_path: Path, payload: dict[str, Any]) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = manifest_path.with_name(f"{manifest_path.name}.tmp")
    temp_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temp_path.replace(manifest_path)


def _load_manifest(manifest_path: Path) -> list[dict[str, Any]]:
    if not manifest_path.is_file():
        raise WorkflowError(f"Upload manifest not found: {manifest_path}")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise WorkflowError("Upload manifest could not be read") from exc
    if not isinstance(payload, dict):
        raise WorkflowError("Upload manifest has an invalid format")
    items = payload.get("items")
    if not isinstance(items, list) or len(items) != EXPECTED_PRODUCT_COUNT:
        raise WorkflowError(
            f"Upload manifest must contain {EXPECTED_PRODUCT_COUNT} items"
        )
    return items


def _validate_manifest_against_sources(
    manifest_items: list[dict[str, Any]], entries: list[dict[str, Any]]
) -> dict[int, dict[str, Any]]:
    by_product: dict[int, dict[str, Any]] = {}
    for item in manifest_items:
        if not isinstance(item, dict):
            raise WorkflowError("Upload manifest contains an invalid item")
        try:
            product_id = int(item["product_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise WorkflowError("Upload manifest contains an invalid product ID") from exc
        if product_id in by_product:
            raise WorkflowError(f"Upload manifest has duplicate product ID {product_id}")
        by_product[product_id] = item
    expected_ids = {entry["product_id"] for entry in entries}
    if set(by_product) != expected_ids:
        raise WorkflowError("Upload manifest product IDs do not match the database")
    for entry in entries:
        item = by_product[entry["product_id"]]
        if item.get("upload_status") not in VALID_MANIFEST_STATUSES:
            raise WorkflowError(
                f"Product {entry['product_id']} is not uploaded or verified in the manifest"
            )
        if item.get("local_path") != entry["local_path"]:
            raise WorkflowError(
                f"Product {entry['product_id']} manifest local path does not match the database"
            )
        if item.get("sha256") != entry["sha256"]:
            raise WorkflowError(
                f"Product {entry['product_id']} manifest SHA-256 does not match the local image"
            )
        if item.get("public_id") != entry["public_id"]:
            raise WorkflowError(
                f"Product {entry['product_id']} manifest public ID is invalid"
            )
        if not _is_https_url(item.get("secure_url")):
            raise WorkflowError(
                f"Product {entry['product_id']} manifest secure URL is not HTTPS"
            )
    return by_product


def _database_counts(connection: sqlite3.Connection) -> dict[str, int]:
    tables = [
        "products",
        "users",
        "stores",
        "favorites",
        "cart_items",
        "orders",
        "recommendation_events",
    ]
    existing = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    return {
        table: int(connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in tables
        if table in existing
    }


def _sync_database(
    db_path: Path,
    entries: list[dict[str, Any]],
    manifest_by_product: dict[int, dict[str, Any]],
    verified: dict[int, dict[str, Any]],
) -> dict[str, int]:
    connection = _connect_sqlite(db_path)
    connection.isolation_level = None
    try:
        columns = _table_columns(connection, "products")
        if not {"cloudinary_url", "cloudinary_public_id"}.issubset(columns):
            raise WorkflowError(
                "Products table is missing Cloudinary columns; run the additive migration first"
            )
        connection.execute("BEGIN IMMEDIATE")
        try:
            for entry in entries:
                product_id = entry["product_id"]
                manifest_item = manifest_by_product[product_id]
                resource = verified[product_id]
                secure_url = resource.get("secure_url")
                if secure_url != manifest_item.get("secure_url"):
                    raise WorkflowError(
                        f"Product {product_id} manifest URL does not match the verified asset"
                    )
                cursor = connection.execute(
                    "UPDATE products SET cloudinary_url = ?, cloudinary_public_id = ? "
                    "WHERE id = ?",
                    (secure_url, entry["public_id"], product_id),
                )
                if cursor.rowcount != 1:
                    raise WorkflowError(
                        f"Product {product_id} could not be updated exactly once"
                    )
            # Verify the final mapping inside the transaction before commit.
            rows = connection.execute(
                "SELECT id, cloudinary_url, cloudinary_public_id FROM products ORDER BY id"
            ).fetchall()
            if len(rows) != EXPECTED_PRODUCT_COUNT:
                raise WorkflowError("Unexpected product count during database sync")
            for row in rows:
                product_id = int(row["id"])
                if (
                    row["cloudinary_url"] != manifest_by_product[product_id]["secure_url"]
                    or row["cloudinary_public_id"] != manifest_by_product[product_id]["public_id"]
                ):
                    raise WorkflowError(
                        f"Product {product_id} Cloudinary mapping verification failed"
                    )
            connection.execute("COMMIT")
        except Exception as exc:
            try:
                connection.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            if isinstance(exc, WorkflowError):
                raise
            raise WorkflowError(
                f"Database sync failed ({exc.__class__.__name__})"
            ) from exc
        return _database_counts(connection)
    finally:
        connection.close()


def run_phase(
    phase: str,
    *,
    database_url: str | None = None,
    manifest_path: Path | None = None,
    base_dir: Path | None = None,
    gateway: Any | None = None,
    output: Callable[[str], None] = print,
) -> dict[str, Any]:
    """Run one workflow phase and return a safe summary dictionary."""
    if phase not in {"dry-run", "upload", "sync"}:
        raise WorkflowError("Phase must be one of: dry-run, upload, sync")
    base = (base_dir or ROOT).resolve()
    db_path = resolve_database_path(database_url, base)
    manifest_file = (
        manifest_path
        if manifest_path is not None
        else base / MANIFEST_REL
    )
    if gateway is None:
        credentials = load_credentials()
        output("Cloudinary configuration: OK (3/3 variables present)")
        gateway = CloudinaryGateway(credentials)
    _authenticate(gateway, output)

    connection = _connect_sqlite(db_path, readonly=phase != "sync")
    try:
        entries = load_and_validate_sources(connection, base_dir=base)
    finally:
        connection.close()
    output(f"Products validated: {len(entries)}")
    output(f"Unique SHA-256 hashes: {len({entry['sha256'] for entry in entries})}")

    if phase == "dry-run":
        state = _inspect_remote_assets(gateway, entries)
        conflicts = state["conflicts"]
        output(f"Existing matching assets: {len(state['matching'])}")
        output(f"Missing uploads: {len(state['missing'])}")
        output(f"Conflicts: {len(conflicts)}")
        if conflicts:
            ids = ", ".join(str(entry["product_id"]) for entry in conflicts)
            raise WorkflowError(
                f"Existing Cloudinary assets do not match local SHA-256 metadata for products: {ids}"
            )
        return {
            "phase": phase,
            "validated": len(entries),
            "existing_matching": len(state["matching"]),
            "missing": len(state["missing"]),
            "conflicts": 0,
        }

    if phase == "upload":
        preflight = _inspect_remote_assets(gateway, entries)
        if preflight["conflicts"]:
            ids = ", ".join(str(entry["product_id"]) for entry in preflight["conflicts"])
            raise WorkflowError(
                f"Existing Cloudinary assets do not match local SHA-256 metadata for products: {ids}"
            )
        statuses: dict[int, str] = {}
        matching_ids = {entry["product_id"] for entry, _ in preflight["matching"]}
        uploaded = 0
        skipped = 0
        for entry in entries:
            product_id = entry["product_id"]
            if product_id in matching_ids:
                statuses[product_id] = "skipped"
                skipped += 1
                continue
            try:
                gateway.upload(
                    entry["source_path"],
                    entry["public_id"],
                    entry["sha256"],
                    product_id,
                )
            except WorkflowError:
                output(f"Failed: 1 (product {product_id})")
                raise
            statuses[product_id] = "uploaded"
            uploaded += 1
        verified = _verify_all_remote(gateway, entries)
        payload = _manifest_payload(entries, verified, statuses)
        _write_manifest(manifest_file, payload)
        output(f"Uploaded: {uploaded}")
        output(f"Skipped (matching SHA-256): {skipped}")
        output("Failed: 0")
        output(f"Verified assets: {len(verified)}")
        output(f"Manifest: {manifest_file.as_posix()}")
        return {
            "phase": phase,
            "validated": len(entries),
            "uploaded": uploaded,
            "skipped": skipped,
            "failed": 0,
            "verified": len(verified),
            "manifest": manifest_file.as_posix(),
        }

    # Phase C: sync database only after every mapping is re-verified.
    manifest_items = _load_manifest(manifest_file)
    manifest_by_product = _validate_manifest_against_sources(manifest_items, entries)
    verified = _verify_all_remote(gateway, entries)
    for entry in entries:
        product_id = entry["product_id"]
        manifest_url = manifest_by_product[product_id].get("secure_url")
        if verified[product_id].get("secure_url") != manifest_url:
            raise WorkflowError(
                f"Product {product_id} verified URL does not match the manifest"
            )
    counts = _sync_database(db_path, entries, manifest_by_product, verified)
    output(f"Verified assets: {len(verified)}")
    output(f"Database updated: {len(entries)} products")
    output(
        "Preserved rows: "
        + ", ".join(f"{table}={count}" for table, count in counts.items())
    )
    return {
        "phase": phase,
        "verified": len(verified),
        "updated": len(entries),
        "counts": counts,
        "manifest": manifest_file.as_posix(),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Validate, upload and sync FABRIX product images to Cloudinary "
            "in separate dry-run/upload/sync phases."
        )
    )
    parser.add_argument(
        "--phase",
        choices=("dry-run", "upload", "sync"),
        default="dry-run",
        help="Workflow phase to run (default: dry-run).",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Optional SQLite database URL override (for testing on a database copy).",
    )
    parser.add_argument(
        "--manifest",
        default=None,
        help="Optional upload manifest path override.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_phase(
            args.phase,
            database_url=args.database_url,
            manifest_path=Path(args.manifest) if args.manifest else None,
        )
    except WorkflowError as exc:
        print(f"Workflow stopped: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
