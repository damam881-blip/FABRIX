"""Mocked Cloudinary workflow, migration and manifest tests (no live network)."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "upload_product_images_to_cloudinary.py"
SPEC = importlib.util.spec_from_file_location("fabrix_upload_script", SCRIPT_PATH)
upload_script = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(upload_script)


class FakeGateway:
    def __init__(
        self,
        assets: dict[str, dict] | None = None,
        *,
        fail_ping: bool = False,
        fail_upload_product: int | None = None,
    ) -> None:
        self.assets = assets if assets is not None else {}
        self.fail_ping = fail_ping
        self.fail_upload_product = fail_upload_product
        self.ping_calls = 0
        self.get_calls: list[str] = []
        self.upload_calls: list[tuple[int, str, str]] = []

    def ping(self):
        self.ping_calls += 1
        if self.fail_ping:
            raise RuntimeError("simulated auth failure with secret-do-not-print")
        return {"status": "ok"}

    def get_resource(self, public_id: str):
        self.get_calls.append(public_id)
        return self.assets.get(public_id)

    def upload(self, source_path: Path, public_id: str, sha256: str, product_id: int):
        self.upload_calls.append((product_id, public_id, sha256))
        if self.fail_upload_product == product_id:
            raise upload_script.WorkflowError("simulated upload failure")
        resource = {
            "public_id": public_id,
            "secure_url": f"https://res.cloudinary.com/test/image/upload/{public_id}.jpg",
            "context": {
                "custom": {"sha256": sha256, "product_id": str(product_id)}
            },
        }
        self.assets[public_id] = resource
        return dict(resource)


def make_workspace(tmp_path: Path) -> tuple[Path, Path]:
    base = tmp_path
    products_dir = base / "assets" / "photos" / "products"
    products_dir.mkdir(parents=True)
    db_path = base / "fabrix.db"
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE products (
            id INTEGER PRIMARY KEY,
            slug TEXT NOT NULL,
            image TEXT,
            images TEXT NOT NULL,
            cloudinary_url TEXT,
            cloudinary_public_id TEXT
        );
        CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT);
        CREATE TABLE stores (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE favorites (id INTEGER PRIMARY KEY, user_id INTEGER, product_id INTEGER);
        CREATE TABLE cart_items (id INTEGER PRIMARY KEY, user_id INTEGER, product_id INTEGER, quantity INTEGER);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, order_number TEXT);
        CREATE TABLE recommendation_events (id INTEGER PRIMARY KEY, event_id TEXT);
        INSERT INTO users(id, email) VALUES (1, 'buyer@example.com');
        INSERT INTO stores(id, name) VALUES (1, 'Test Studio');
        INSERT INTO favorites(id, user_id, product_id) VALUES (1, 1, 5);
        INSERT INTO cart_items(id, user_id, product_id, quantity) VALUES (1, 1, 5, 2);
        INSERT INTO orders(id, order_number) VALUES (1, 'TEST-ORDER-1');
        INSERT INTO recommendation_events(id, event_id) VALUES (1, 'test-event-1');
        """
    )
    for product_id in range(1, 47):
        filename = f"test-product-{product_id:02d}.jpg"
        path = products_dir / filename
        path.write_bytes(
            b"\xff\xd8\xff"
            + f"unique-test-image-{product_id:02d}".encode("ascii")
            + b"\xff\xd9"
        )
        local_path = f"/assets/photos/products/{filename}"
        con.execute(
            "INSERT INTO products(id, slug, image, images) VALUES (?, ?, ?, ?)",
            (
                product_id,
                f"test-product-{product_id}",
                local_path,
                json.dumps([local_path]),
            ),
        )
    con.commit()
    con.close()
    return base, db_path


def db_url(path: Path) -> str:
    return f"sqlite:///{path.as_posix()}"


def read_product_rows(db_path: Path):
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    rows = [
        dict(row)
        for row in con.execute(
            "SELECT id, slug, image, images, cloudinary_url, cloudinary_public_id "
            "FROM products ORDER BY id"
        )
    ]
    con.close()
    return rows


def test_dry_run_validates_without_upload_or_database_changes(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    before_bytes = db_path.read_bytes()
    fake = FakeGateway()
    messages: list[str] = []

    summary = upload_script.run_phase(
        "dry-run",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=messages.append,
    )

    assert summary == {
        "phase": "dry-run",
        "validated": 46,
        "existing_matching": 0,
        "missing": 46,
        "conflicts": 0,
    }
    assert "Cloudinary authentication: SUCCESS" in messages
    assert fake.upload_calls == []
    assert not manifest.exists()
    assert db_path.read_bytes() == before_bytes
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))


def test_upload_is_idempotent_and_manifest_has_no_credentials(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "assets" / "photos" / "cloudinary-upload-manifest.json"
    fake = FakeGateway()

    first = upload_script.run_phase(
        "upload",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=lambda _message: None,
    )
    assert first["uploaded"] == 46
    assert first["skipped"] == 0
    assert first["verified"] == 46
    assert len(fake.upload_calls) == 46
    assert len(set(public_id for _, public_id, _ in fake.upload_calls)) == 46
    assert all(
        public_id.startswith("fabrix/products/product-")
        for _, public_id, _ in fake.upload_calls
    )

    payload = json.loads(manifest.read_text(encoding="utf-8"))
    assert payload["folder"] == "fabrix/products"
    assert payload["total"] == 46
    assert len(payload["items"]) == 46
    assert all(item["upload_status"] == "uploaded" for item in payload["items"])
    assert all(item["secure_url"].startswith("https://") for item in payload["items"])
    assert all(item["sha256"] for item in payload["items"])
    manifest_text = manifest.read_text(encoding="utf-8")
    assert "api_key" not in manifest_text
    assert "api_secret" not in manifest_text
    assert "cloudinary://" not in manifest_text
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))

    fake.upload_calls.clear()
    second = upload_script.run_phase(
        "upload",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=lambda _message: None,
    )
    assert second["uploaded"] == 0
    assert second["skipped"] == 46
    assert fake.upload_calls == []
    payload_second = json.loads(manifest.read_text(encoding="utf-8"))
    assert all(item["upload_status"] == "skipped" for item in payload_second["items"])


def test_existing_asset_with_different_hash_stops_without_overwrite(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    product_one = dict(
        con.execute("SELECT id, slug FROM products WHERE id = 1").fetchone()
    )
    con.close()
    public_id = upload_script.expected_public_id(product_one)
    fake = FakeGateway(
        {
            public_id: {
                "public_id": public_id,
                "secure_url": f"https://res.cloudinary.com/test/image/upload/{public_id}.jpg",
                "context": {"custom": {"sha256": "0" * 64}},
            }
        }
    )

    with pytest.raises(upload_script.WorkflowError, match="do not match local SHA-256"):
        upload_script.run_phase(
            "dry-run",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=lambda _message: None,
        )
    with pytest.raises(upload_script.WorkflowError, match="do not match local SHA-256"):
        upload_script.run_phase(
            "upload",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=lambda _message: None,
        )
    assert fake.upload_calls == []
    assert not manifest.exists()
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))


def test_auth_failure_stops_before_upload_or_manifest(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    fake = FakeGateway(fail_ping=True)
    messages: list[str] = []

    with pytest.raises(upload_script.WorkflowError, match="authentication failed"):
        upload_script.run_phase(
            "upload",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=messages.append,
        )
    assert "Cloudinary authentication: FAILED" in messages
    assert fake.upload_calls == []
    assert not manifest.exists()
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))


def test_missing_credentials_are_reported_by_name_only():
    with pytest.raises(upload_script.WorkflowError) as exc_info:
        upload_script.load_credentials({})
    message = str(exc_info.value)
    assert "CLOUDINARY_CLOUD_NAME" in message
    assert "CLOUDINARY_API_KEY" in message
    assert "CLOUDINARY_API_SECRET" in message


def test_sync_updates_only_cloudinary_columns_and_preserves_other_data(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    fake = FakeGateway()
    upload_script.run_phase(
        "upload",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=lambda _message: None,
    )
    before = read_product_rows(db_path)
    con = sqlite3.connect(db_path)
    before_counts = {
        table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("users", "stores", "favorites", "cart_items", "orders", "recommendation_events")
    }
    con.close()

    summary = upload_script.run_phase(
        "sync",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=lambda _message: None,
    )
    assert summary["verified"] == 46
    assert summary["updated"] == 46
    after = read_product_rows(db_path)
    assert len(after) == 46
    for old, new in zip(before, after):
        assert new["cloudinary_url"].startswith("https://")
        assert new["cloudinary_public_id"].startswith("fabrix/products/product-")
        assert new["id"] == old["id"]
        assert new["slug"] == old["slug"]
        assert new["image"] == old["image"]
        assert new["images"] == old["images"]
    con = sqlite3.connect(db_path)
    after_counts = {
        table: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in before_counts
    }
    assert after_counts == before_counts
    assert con.execute("SELECT email FROM users WHERE id = 1").fetchone()[0] == "buyer@example.com"
    assert con.execute("SELECT quantity FROM cart_items WHERE id = 1").fetchone()[0] == 2
    con.close()


def test_sync_rolls_back_transaction_on_missing_or_invalid_mapping(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    fake = FakeGateway()
    upload_script.run_phase(
        "upload",
        database_url=db_url(db_path),
        manifest_path=manifest,
        base_dir=base,
        gateway=fake,
        output=lambda _message: None,
    )
    # Simulate a failure halfway through the transactional update.
    con = sqlite3.connect(db_path)
    con.execute(
        "CREATE TRIGGER block_last BEFORE UPDATE ON products "
        "WHEN NEW.id = 46 BEGIN SELECT RAISE(ABORT, 'blocked for test'); END"
    )
    con.commit()
    con.close()
    with pytest.raises(upload_script.WorkflowError, match="Database sync failed"):
        upload_script.run_phase(
            "sync",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=lambda _message: None,
        )
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))
    assert all(row["cloudinary_public_id"] is None for row in read_product_rows(db_path))

    # Invalid manifest URL is rejected before any update.
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    payload["items"][0]["secure_url"] = "http://insecure.example/image.jpg"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    con = sqlite3.connect(db_path)
    con.execute("DROP TRIGGER block_last")
    con.commit()
    con.close()
    with pytest.raises(upload_script.WorkflowError, match="not HTTPS"):
        upload_script.run_phase(
            "sync",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=lambda _message: None,
        )
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))


def test_manifest_validation_requires_all_46_items(tmp_path: Path):
    base, db_path = make_workspace(tmp_path)
    manifest = base / "manifest.json"
    manifest.write_text(json.dumps({"items": []}), encoding="utf-8")
    fake = FakeGateway()
    with pytest.raises(upload_script.WorkflowError, match="must contain 46 items"):
        upload_script.run_phase(
            "sync",
            database_url=db_url(db_path),
            manifest_path=manifest,
            base_dir=base,
            gateway=fake,
            output=lambda _message: None,
        )
    assert all(row["cloudinary_url"] is None for row in read_product_rows(db_path))


def test_extract_sha256_supports_context_and_metadata_shapes():
    sha = "a" * 64
    assert upload_script.extract_sha256({"context": {"custom": {"sha256": sha}}}) == sha
    assert upload_script.extract_sha256({"context": f"sha256={sha}|product_id=1"}) == sha
    assert upload_script.extract_sha256({"metadata": {"sha256": sha}}) == sha
    assert upload_script.extract_sha256({}) is None


def test_additive_migration_helper_is_idempotent_and_preserves_rows(tmp_path: Path):
    from sqlalchemy import create_engine, inspect, text

    from backend.db import ensure_product_cloudinary_columns

    engine = create_engine(f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE products (id INTEGER PRIMARY KEY, slug TEXT, image TEXT, images TEXT)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO products(id, slug, image, images) VALUES "
                "(1, 'legacy', '/assets/photos/products/product-01.jpg', '[]')"
            )
        )
        added_first = ensure_product_cloudinary_columns(connection)
    with engine.begin() as connection:
        added_second = ensure_product_cloudinary_columns(connection)
        columns = {column["name"] for column in inspect(connection).get_columns("products")}
        row = connection.execute(
            text(
                "SELECT slug, image, images, cloudinary_url, cloudinary_public_id "
                "FROM products WHERE id = 1"
            )
        ).one()
    assert added_first == ["cloudinary_url", "cloudinary_public_id"]
    assert added_second == []
    assert {"cloudinary_url", "cloudinary_public_id"}.issubset(columns)
    assert tuple(row) == (
        "legacy",
        "/assets/photos/products/product-01.jpg",
        "[]",
        None,
        None,
    )
