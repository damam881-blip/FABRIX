"""End-to-end smoke tests for the FABRIX backend."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

DB_PATH = Path(tempfile.gettempdir()) / "fabrix_test_api.db"
if DB_PATH.exists():
    DB_PATH.unlink()
os.environ["FABRIX_DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ["FABRIX_SECRET_KEY"] = "test-secret-key"
os.environ["FABRIX_SEED_DEMO_USERS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

ADDRESS = {
    "full_name": "Test Buyer",
    "email": "buyer@example.com",
    "phone": "555-0100",
    "line1": "12 Test Street",
    "city": "Portland",
    "region": "OR",
    "postal_code": "97201",
    "country": "US",
}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def token_for(client: TestClient, email: str, password: str) -> str:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_frontend_pages_and_catalog(client: TestClient):
    assert client.get("/health").json()["status"] == "ok"
    for path in ("/", "/index.html", "/recommendations.html"):
        response = client.get(path)
        assert response.status_code == 200, (path, response.text[:200])
        assert "<html" in response.text.lower()
    products = client.get("/api/v1/products", params={"page_size": 100}).json()
    assert products["total"] == 46
    assert [p["id"] for p in products["items"][:3]] == [5, 6, 1]
    assert sorted(p["id"] for p in products["items"]) == list(range(1, 47))


def test_catalog_filters_are_bounded_and_database_backed(client: TestClient):
    from sqlalchemy import event
    from backend.db import engine

    statements: list[str] = []

    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = client.get(
            "/api/v1/products",
            params={
                "q": "scarf",
                "category": "Textiles",
                "min_price": 10,
                "max_price": 100,
                "in_stock": "true",
                "page": 1,
                "page_size": 2,
            },
        )
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert response.status_code == 200
    payload = response.json()
    assert payload["page_size"] == 2
    assert payload["total"] >= len(payload["items"])
    assert len(statements) <= 4
    assert any("products" in statement.lower() and "where" in statement.lower() for statement in statements)


def test_content_recommendations_exclude_source_and_are_ordered(client: TestClient):
    response = client.get("/api/v1/recommendations", params={"product_id": 5, "limit": 5})
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert all(item["id"] != 5 for item in items)
    assert len({item["id"] for item in items}) == len(items)
    scores = [item["score"] for item in items]
    assert scores == sorted(scores, reverse=True)
    assert all(isinstance(item["image"], str) and item["image"].startswith("/assets/") for item in items)
    product_seven = next(item for item in items if item["id"] == 7)
    assert product_seven["score"] == 6.598
    assert product_seven["reason"] == "Similar to this product"


def test_seed_accounts_login(client: TestClient):
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    admin = token_for(client, "admin@example.com", "Admin12345")
    assert buyer and artisan and admin


def test_register_and_cart_requires_auth(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newbuyer@example.com",
            "password": "Password123",
            "full_name": "New Buyer",
            "role": "customer",
        },
    )
    assert response.status_code == 201
    assert client.get("/api/v1/cart").status_code == 401
    token = response.json()["access_token"]
    assert client.get("/api/v1/cart", headers=auth(token)).status_code == 200


def test_favorites_and_cart(client: TestClient):
    token = token_for(client, "buyer@example.com", "Demo12345")
    toggled = client.post("/api/v1/favorites/toggle/3", headers=auth(token))
    assert toggled.status_code == 200
    assert 3 in toggled.json()["ids"]
    cart = client.post(
        "/api/v1/cart/add", headers=auth(token), json={"product_id": 3, "quantity": 2}
    )
    assert cart.status_code == 200
    assert cart.json()["count"] == 2


def test_checkout_fulfillment_review_and_idempotency(client: TestClient):
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    admin = token_for(client, "admin@example.com", "Admin12345")

    client.post("/api/v1/cart/add", headers=auth(buyer), json={"product_id": 3, "quantity": 2})
    reservation = client.post(
        "/api/v1/reservations",
        headers=auth(buyer),
        json={"product_id": 3, "quantity": 1},
    )
    assert reservation.status_code == 201

    payload = {
        "address": ADDRESS,
        "payment_method": "sandbox",
        "idempotency_key": "test-checkout-001",
        "reservation_tokens": [reservation.json()["token"]],
    }
    first = client.post("/api/v1/orders/checkout", headers=auth(buyer), json=payload)
    assert first.status_code == 201, first.text
    order = first.json()
    assert order["total"] > 0
    assert len(order["seller_orders"]) >= 1

    retry = client.post("/api/v1/orders/checkout", headers=auth(buyer), json=payload)
    assert retry.json()["order_number"] == order["order_number"]

    child = next(
        child for child in order["seller_orders"] if child["seller_name"] == "North Loop Knits"
    )
    item = next(item for item in order["items"] if item["name"] == "Hand-knit pebble scarf")

    blocked = client.post(
        "/api/v1/reviews",
        headers=auth(buyer),
        json={"order_item_id": item["id"], "rating": 5, "message": "Lovely scarf"},
    )
    assert blocked.status_code == 400

    assert (
        client.patch(
            f"/api/v1/orders/seller/{child['seller_order_number']}/status?next_status=Processing",
            headers=auth(artisan),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/orders/seller/{child['seller_order_number']}/status?next_status=Shipped",
            headers=auth(artisan),
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/orders/seller/{child['seller_order_number']}/status?next_status=Delivered",
            headers=auth(admin),
        ).status_code
        == 200
    )

    review = client.post(
        "/api/v1/reviews",
        headers=auth(buyer),
        json={"order_item_id": item["id"], "rating": 5, "message": "Lovely scarf"},
    )
    assert review.status_code == 201, review.text
    reviews = client.get("/api/v1/reviews/product/3").json()
    assert reviews["total"] >= 1
    assert reviews["average"] == 5.0


def test_store_lifecycle_and_admin_stats(client: TestClient):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "maker@example.com",
            "password": "Password123",
            "full_name": "New Maker",
            "role": "customer",
        },
    )
    token = registered.json()["access_token"]
    created = client.post(
        "/api/v1/seller/store",
        headers=auth(token),
        json={"name": "Maker Studio", "story": "A small textile studio."},
    )
    assert created.status_code == 201, created.text
    submitted = client.post("/api/v1/seller/store/submit", headers=auth(token))
    assert submitted.json()["state"] == "Pending"

    admin = token_for(client, "admin@example.com", "Admin12345")
    store_id = created.json()["id"]
    approved = client.patch(
        f"/api/v1/admin/stores/{store_id}",
        headers=auth(admin),
        json={"decision": "Approved", "reason": "Story verified"},
    )
    assert approved.status_code == 200, approved.text
    stats = client.get("/api/v1/admin/stats", headers=auth(admin)).json()
    assert stats["users"] >= 4
    assert stats["pending_stores"] == 0


def test_recommendations_respect_events(client: TestClient):
    token = token_for(client, "buyer@example.com", "Demo12345")
    event = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 3, "event_id": "test-event-001", "event_type": "favorite"},
    )
    assert event.status_code == 201
    repeat = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 3, "event_id": "test-event-001", "event_type": "favorite"},
    )
    assert repeat.status_code == 201
    conflict = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 2, "event_id": "test-event-001", "event_type": "view"},
    )
    assert conflict.status_code == 409
    items = client.get("/api/v1/recommendations?limit=3", headers=auth(token)).json()["items"]
    assert len(items) == 3
    assert all(item["score"] >= 0 for item in items)


def test_public_registration_cannot_create_admin(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-admin@example.com",
            "password": "Password123",
            "full_name": "Not Admin",
            "role": "admin",
        },
    )
    assert response.status_code == 422
    assert client.post("/api/v1/auth/logout").status_code == 401
    long_utf8_password = "é" * 40
    assert client.post(
        "/api/v1/auth/register",
        json={
            "email": "too-long-utf8@example.com",
            "password": long_utf8_password,
            "full_name": "UTF8 Password",
            "role": "customer",
        },
    ).status_code == 422


def test_login_bruteforce_throttling(client: TestClient):
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "bruteforce@example.com", "password": "wrong-password"},
        )
        assert response.status_code == 401
    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "bruteforce@example.com", "password": "wrong-password"},
    )
    assert limited.status_code == 429


def test_checkout_idempotency_is_user_scoped_and_payload_bound(client: TestClient):
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "idempotency-other@example.com",
            "password": "Password123",
            "full_name": "Other Buyer",
            "role": "customer",
        },
    ).json()["access_token"]
    payload = {
        "address": ADDRESS,
        "items": [{"product_id": 2, "quantity": 1}],
        "idempotency_key": "scoped-idempotency-key",
    }
    first = client.post("/api/v1/orders/checkout", headers=auth(buyer), json=payload)
    assert first.status_code == 201, first.text
    other_payload = dict(payload)
    other_payload["address"] = {**ADDRESS, "email": "idempotency-other@example.com"}
    second = client.post("/api/v1/orders/checkout", headers=auth(other), json=other_payload)
    assert second.status_code == 201, second.text
    assert second.json()["order_number"] != first.json()["order_number"]
    assert second.json()["customer_email"] == "idempotency-other@example.com"

    changed = dict(payload)
    changed["items"] = [{"product_id": 2, "quantity": 2}]
    conflict = client.post("/api/v1/orders/checkout", headers=auth(buyer), json=changed)
    assert conflict.status_code == 409


def test_seller_cannot_manipulate_protected_product_metadata(client: TestClient):
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    response = client.patch(
        "/api/v1/products/3",
        headers=auth(artisan),
        json={"featured": True, "rating": 1, "reviews_count": 999},
    )
    assert response.status_code == 403


def test_recommendation_purchase_events_are_server_only(client: TestClient):
    token = token_for(client, "buyer@example.com", "Demo12345")
    response = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 2, "event_type": "PURCHASE"},
    )
    assert response.status_code == 422


def test_artisan_cannot_review_own_product(client: TestClient):
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    admin = token_for(client, "admin@example.com", "Admin12345")
    payload = {
        "address": {
            **ADDRESS,
            "full_name": "Nora Ellis",
            "email": "artisan@example.com",
        },
        "items": [{"product_id": 3, "quantity": 1}],
        "idempotency_key": "artisan-self-review-order",
    }
    order = client.post(
        "/api/v1/orders/checkout", headers=auth(artisan), json=payload
    )
    assert order.status_code == 201, order.text
    child = order.json()["seller_orders"][0]["seller_order_number"]
    assert client.patch(
        f"/api/v1/orders/seller/{child}/status?next_status=Processing",
        headers=auth(artisan),
    ).status_code == 200
    assert client.patch(
        f"/api/v1/orders/seller/{child}/status?next_status=Shipped",
        headers=auth(artisan),
    ).status_code == 200
    assert client.patch(
        f"/api/v1/orders/seller/{child}/status?next_status=Delivered",
        headers=auth(admin),
    ).status_code == 200
    item_id = order.json()["items"][0]["id"]
    review = client.post(
        "/api/v1/reviews",
        headers=auth(artisan),
        json={"order_item_id": item_id, "rating": 5, "message": "Self review"},
    )
    assert review.status_code == 403


def test_suspended_store_products_are_not_purchasable(client: TestClient):
    admin = token_for(client, "admin@example.com", "Admin12345")
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    stores = client.get("/api/v1/admin/stores", headers=auth(admin)).json()
    north_loop = next(store for store in stores if store["name"] == "North Loop Knits")
    suspended = client.patch(
        f"/api/v1/admin/stores/{north_loop['id']}",
        headers=auth(admin),
        json={"decision": "Suspended", "reason": "Security regression test"},
    )
    assert suspended.status_code == 200, suspended.text
    assert client.post(
        "/api/v1/cart/add",
        headers=auth(buyer),
        json={"product_id": 3, "quantity": 1},
    ).status_code == 404
    assert all(
        item["id"] != 3
        for item in client.get("/api/v1/recommendations", headers=auth(buyer)).json()["items"]
    )
    # Artisan workspaces remain readable while a store is suspended; restricted
    # operations such as fulfillment remain server-blocked.
    assert client.get("/api/v1/products/mine", headers=auth(token_for(client, "artisan@example.com", "Demo12345"))).status_code == 200
    assert client.get("/api/v1/orders/seller/orders", headers=auth(token_for(client, "artisan@example.com", "Demo12345"))).status_code == 403
    restored = client.patch(
        f"/api/v1/admin/stores/{north_loop['id']}",
        headers=auth(admin),
        json={"decision": "Approved", "reason": "Restore seeded verification state"},
    )
    assert restored.status_code == 200


def test_cart_sync_and_favorites_require_current_product_eligibility(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import Product

    db = SessionLocal()
    product = db.get(Product, 3)
    original_status = product.status
    product.status = "Unpublished"
    db.commit()
    db.close()
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    try:
        sync = client.post(
            "/api/v1/cart/sync",
            headers=auth(buyer),
            json={"items": [{"product_id": 3, "quantity": 1}]},
        )
        assert sync.status_code == 200
        assert all(item["product_id"] != 3 for item in sync.json()["items"])
        assert client.post("/api/v1/favorites/3", headers=auth(buyer)).status_code == 404
    finally:
        db = SessionLocal()
        db.get(Product, 3).status = original_status
        db.commit()
        db.close()


def test_recommendation_events_respect_consent_and_attribution(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import RecommendationEvent, User

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "buyer@example.com").one()
        user.consent = False
        db.commit()
    finally:
        db.close()

    buyer = token_for(client, "buyer@example.com", "Demo12345")
    no_consent = client.post(
        "/api/v1/recommendations/events",
        headers=auth(buyer),
        json={"product_id": 2, "event_id": "no-consent-event", "event_type": "favorite"},
    )
    assert no_consent.status_code == 201
    assert "not recorded" in no_consent.json()["message"]

    anonymous_favorite = client.post(
        "/api/v1/recommendations/events",
        json={"product_id": 2, "event_type": "favorite"},
    )
    assert anonymous_favorite.status_code == 401

    db = SessionLocal()
    try:
        assert db.query(RecommendationEvent).filter(
            RecommendationEvent.event_id == "no-consent-event"
        ).count() == 0
    finally:
        db.close()


def test_impression_acknowledgment_and_privacy_controls(client: TestClient):
    impression = client.post(
        "/api/v1/recommendations/events",
        json={
            "product_id": 2,
            "event_id": "impression-ack-001",
            "event_type": "impression",
            "recommendation_request_id": "req-001",
            "position": 2,
        },
    )
    assert impression.status_code == 201
    duplicate = client.post(
        "/api/v1/recommendations/events",
        json={
            "product_id": 2,
            "event_id": "impression-ack-001",
            "event_type": "impression",
            "recommendation_request_id": "req-001",
            "position": 2,
        },
    )
    assert duplicate.status_code == 201
    missing_context = client.post(
        "/api/v1/recommendations/events",
        json={"product_id": 2, "event_type": "impression"},
    )
    assert missing_context.status_code == 422

    admin = token_for(client, "admin@example.com", "Admin12345")
    snapshot = client.post("/api/v1/admin/recommendations/snapshots", headers=auth(admin))
    assert snapshot.status_code == 201, snapshot.text
    assert snapshot.json()["included_count"] >= 1
    cleanup = client.post(
        "/api/v1/admin/recommendations/retention-cleanup?retention_days=90",
        headers=auth(admin),
    )
    assert cleanup.status_code == 200

    buyer = token_for(client, "buyer@example.com", "Demo12345")
    privacy = client.delete("/api/v1/users/me/recommendation-data", headers=auth(buyer))
    assert privacy.status_code == 200


def test_invalid_upload_is_rejected_without_product_mutation(client: TestClient):
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    before_response = client.get("/api/v1/products/3")
    assert before_response.status_code == 200
    before = before_response.json()["images"]
    response = client.post(
        "/api/v1/products/3/images",
        headers=auth(artisan),
        files={"file": ("fake.jpg", b"not-an-image", "image/jpeg")},
    )
    assert response.status_code == 400
    assert client.get("/api/v1/products/3").json()["images"] == before


def _register_recommendation_user(client: TestClient, email: str, *, consent: bool = True, personalization: bool = True) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123",
            "full_name": "Recommendation Test User",
            "role": "customer",
            "consent": consent,
            "personalization": personalization,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def test_personalization_requires_both_consent_and_personalization(client: TestClient):
    token = _register_recommendation_user(
        client, "recommendation-gate@example.com", consent=True, personalization=False
    )
    blocked = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 3, "event_id": "gate-blocked", "event_type": "favorite"},
    )
    assert blocked.status_code == 201
    assert "not recorded" in blocked.json()["message"]

    enabled = client.patch(
        "/api/v1/users/me",
        headers=auth(token),
        json={"personalization": True},
    )
    assert enabled.status_code == 200
    recorded = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 3, "event_id": "gate-recorded", "event_type": "favorite"},
    )
    assert recorded.json()["message"] == "Event recorded"

    disabled = client.patch(
        "/api/v1/users/me",
        headers=auth(token),
        json={"consent": False},
    )
    assert disabled.status_code == 200
    ignored = client.get("/api/v1/recommendations", headers=auth(token)).json()
    guest = client.get("/api/v1/recommendations").json()
    assert ignored == guest

    deleted = client.delete("/api/v1/users/me/recommendation-data", headers=auth(token))
    assert deleted.status_code == 200
    reenabled = client.patch(
        "/api/v1/users/me",
        headers=auth(token),
        json={"consent": True, "personalization": True},
    )
    assert reenabled.status_code == 200
    assert client.get("/api/v1/recommendations", headers=auth(token)).json() == guest


def test_recommendation_event_weights_and_dismissal(client: TestClient):
    token = _register_recommendation_user(client, "recommendation-events@example.com")
    events = [
        ("weight-view", "view"),
        ("weight-favorite", "favorite"),
        ("weight-cart", "cart"),
    ]
    for event_id, event_type in events:
        response = client.post(
            "/api/v1/recommendations/events",
            headers=auth(token),
            json={"product_id": 3, "event_id": event_id, "event_type": event_type},
        )
        assert response.status_code == 201

    dismissed = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 2, "event_id": "weight-dismiss", "event_type": "dismiss"},
    )
    assert dismissed.status_code == 201
    assert all(
        item["id"] != 2
        for item in client.get("/api/v1/recommendations", headers=auth(token)).json()["items"]
    )

    from backend.db import SessionLocal
    from backend.models import RecommendationEvent

    db = SessionLocal()
    try:
        weights = {
            row.event_id: row.weight
            for row in db.query(RecommendationEvent)
            .filter(RecommendationEvent.event_id.in_([x[0] for x in events] + ["weight-dismiss"]))
            .all()
        }
    finally:
        db.close()
    assert weights == {
        "weight-view": 0.5,
        "weight-favorite": 3.0,
        "weight-cart": 2.0,
        "weight-dismiss": -4.0,
    }


def test_recommendation_user_history_is_isolated(client: TestClient):
    first = _register_recommendation_user(client, "recommendation-first@example.com")
    second = _register_recommendation_user(client, "recommendation-second@example.com")
    response = client.post(
        "/api/v1/recommendations/events",
        headers=auth(first),
        json={"product_id": 3, "event_id": "first-favorite", "event_type": "favorite"},
    )
    assert response.status_code == 201
    first_items = client.get("/api/v1/recommendations", headers=auth(first)).json()["items"]
    second_items = client.get("/api/v1/recommendations", headers=auth(second)).json()["items"]
    guest_items = client.get("/api/v1/recommendations").json()["items"]
    assert second_items == guest_items
    assert first_items != guest_items


def test_recommendation_invalid_and_ineligible_products(client: TestClient):
    token = _register_recommendation_user(client, "recommendation-invalid@example.com")
    invalid = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 9999, "event_type": "view"},
    )
    assert invalid.status_code == 404
    malformed = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={"product_id": 3, "event_type": "not-an-event"},
    )
    assert malformed.status_code == 422

    from backend.db import SessionLocal
    from backend.models import Product

    db = SessionLocal()
    product = db.get(Product, 3)
    original_stock, original_status = product.stock, product.status
    product.stock = 0
    db.commit()
    try:
        assert all(
            item["id"] != 3
            for item in client.get("/api/v1/recommendations").json()["items"]
        )
    finally:
        product.stock = original_stock
        product.status = original_status
        db.commit()
        db.close()


def test_unpublished_products_are_excluded(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import Product

    db = SessionLocal()
    product = db.get(Product, 3)
    original_status = product.status
    product.status = "Unpublished"
    db.commit()
    try:
        assert all(
            item["id"] != 3
            for item in client.get("/api/v1/recommendations").json()["items"]
        )
    finally:
        product.status = original_status
        db.commit()
        db.close()


def test_non_interest_events_do_not_personalize_results(client: TestClient):
    token = _register_recommendation_user(client, "recommendation-non-interest@example.com")
    impression = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={
            "product_id": 3,
            "event_id": "non-interest-impression",
            "event_type": "impression",
            "recommendation_request_id": "request-non-interest",
        },
    )
    removal = client.post(
        "/api/v1/recommendations/events",
        headers=auth(token),
        json={
            "product_id": 3,
            "event_id": "non-interest-removal",
            "event_type": "favorite_remove",
        },
    )
    assert impression.status_code == 201
    assert removal.status_code == 201
    assert client.get("/api/v1/recommendations", headers=auth(token)).json() == client.get(
        "/api/v1/recommendations"
    ).json()


def test_recommendation_event_history_query_is_bounded(client: TestClient):
    from sqlalchemy import event
    from backend.db import engine

    token = _register_recommendation_user(client, "recommendation-history-limit@example.com")
    statements: list[str] = []

    def capture(_connection, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement.lower())

    event.listen(engine, "before_cursor_execute", capture)
    try:
        response = client.get("/api/v1/recommendations", headers=auth(token))
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert response.status_code == 200
    assert any(
        "recommendation_events" in statement and "limit" in statement
        for statement in statements
    )


def test_managed_upload_replacement_removes_only_obsolete_asset(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import UploadAsset

    artisan = token_for(client, "artisan@example.com", "Demo12345")
    png_one = b"\x89PNG\r\n\x1a\n" + b"first"
    png_two = b"\x89PNG\r\n\x1a\n" + b"second"
    first = client.post(
        "/api/v1/products/3/images",
        headers=auth(artisan),
        files={"file": ("one.png", png_one, "image/png")},
    )
    assert first.status_code == 200, first.text
    db = SessionLocal()
    first_asset = db.query(UploadAsset).order_by(UploadAsset.id.desc()).first()
    first_path = first_asset.path
    db.close()
    second = client.post(
        "/api/v1/products/3/images?replace=true",
        headers=auth(artisan),
        files={"file": ("two.png", png_two, "image/png")},
    )
    assert second.status_code == 200, second.text
    db = SessionLocal()
    try:
        assets = db.query(UploadAsset).filter(UploadAsset.product_id == 3).all()
        assert len(assets) == 1
        assert assets[0].path != first_path
    finally:
        db.close()


def test_sqlite_foreign_keys_are_enabled():
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    from backend.db import engine

    with engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO products(slug, name, artisan, category, price, stock, "
                    "reserved_stock, images, details, materials, tags, status) "
                    "VALUES ('invalid-integrity-test', 'Invalid', 'Test', 'Test', -1, 1, 0, '[]', '{}', '[]', '[]', 'Draft')"
                )
            )
    except IntegrityError:
        pass
    else:
        raise AssertionError("negative product prices must be rejected by SQLite")


def test_sandbox_cancellation_refund_and_inventory_are_idempotent(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import Payment, Product, Refund

    buyer = token_for(client, "buyer@example.com", "Demo12345")
    db = SessionLocal()
    before_stock = db.get(Product, 2).stock
    db.close()
    order_response = client.post(
        "/api/v1/orders/checkout",
        headers=auth(buyer),
        json={
            "address": ADDRESS,
            "items": [{"product_id": 2, "quantity": 1}],
            "idempotency_key": "sandbox-cancel-refund-test",
        },
    )
    assert order_response.status_code == 201, order_response.text
    order = order_response.json()
    child = order["seller_orders"][0]["seller_order_number"]
    db = SessionLocal()
    after_checkout = db.get(Product, 2).stock
    db.close()
    assert after_checkout == before_stock - 1

    cancelled = client.post(
        f"/api/v1/orders/seller/{child}/cancel", headers=auth(buyer)
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "Cancelled"
    assert client.post(
        f"/api/v1/orders/seller/{child}/cancel", headers=auth(buyer)
    ).status_code == 400

    db = SessionLocal()
    try:
        assert db.get(Product, 2).stock == before_stock
        payment = db.query(Payment).filter(Payment.order_id == order["id"]).one()
        assert payment.status == "sandbox_refunded"
        assert payment.amount_cents == round(payment.amount * 100)
        assert db.query(Refund).filter(Refund.payment_id == payment.id).count() == 1
    finally:
        db.close()


def test_money_uses_integer_minor_units_and_rejects_fractional_cent(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import Order, Payment, Product
    from backend.seed import seed_database

    seed_database()

    db = SessionLocal()
    try:
        assert all(row.price_cents == round(row.price * 100) for row in db.query(Product).all())
        assert all(row.total_cents == round(row.total * 100) for row in db.query(Order).all())
        assert all(row.amount_cents == round(row.amount * 100) for row in db.query(Payment).all())
    finally:
        db.close()
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    response = client.post(
        "/api/v1/products",
        headers=auth(artisan),
        json={"name": "Fractional Cent", "price": 1.001, "stock": 1},
    )
    assert response.status_code == 422


def test_legacy_float_compatibility_field_is_not_financial_authority():
    from backend.db import SessionLocal
    from backend.models import Product

    db = SessionLocal()
    product = db.get(Product, 2)
    original_price = product.price
    original_cents = product.price_cents
    product.price = original_price + 0.01
    db.commit()
    db.refresh(product)
    assert product.price_cents == original_cents
    product.price = original_price
    db.commit()
    db.close()

def test_product_and_recommendation_api_expose_cloudinary_fields(client: TestClient):
    from backend.db import SessionLocal
    from backend.models import Product

    db = SessionLocal()
    product = db.get(Product, 7)
    original = (product.cloudinary_url, product.cloudinary_public_id)
    test_url = "https://res.cloudinary.com/example/image/upload/fabrix/products/product-007-test.jpg"
    test_public_id = "fabrix/products/product-007-test"
    try:
        product.cloudinary_url = test_url
        product.cloudinary_public_id = test_public_id
        db.commit()

        detail = client.get("/api/v1/products/7")
        assert detail.status_code == 200
        payload = detail.json()
        assert payload["cloudinary_url"] == test_url
        assert payload["cloudinary_public_id"] == test_public_id
        assert payload["image"].startswith("/assets/")
        assert payload["images"] == [payload["image"]]

        listing = client.get("/api/v1/products", params={"page_size": 100}).json()
        listed = next(item for item in listing["items"] if item["id"] == 7)
        assert listed["cloudinary_url"] == test_url
        assert listed["cloudinary_public_id"] == test_public_id

        recommendations = client.get(
            "/api/v1/recommendations", params={"product_id": 5, "limit": 9}
        )
        assert recommendations.status_code == 200
        rec_seven = next(
            item for item in recommendations.json()["items"] if item["id"] == 7
        )
        assert rec_seven["cloudinary_url"] == test_url
        assert rec_seven["cloudinary_public_id"] == test_public_id
        assert rec_seven["image"].startswith("/assets/")
        assert rec_seven["score"] == 6.598
    finally:
        product = db.get(Product, 7)
        product.cloudinary_url, product.cloudinary_public_id = original
        db.commit()
        db.close()


def test_admin_workspace_collections_are_authorized_and_complete(client: TestClient):
    admin = token_for(client, "admin@example.com", "Admin12345")
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    artisan = token_for(client, "artisan@example.com", "Demo12345")

    stores = client.get("/api/v1/admin/stores", headers=auth(admin))
    assert stores.status_code == 200
    assert len(stores.json()) >= 6
    assert client.get("/api/v1/admin/stores", headers=auth(buyer)).status_code == 403
    assert client.get("/api/v1/admin/stores", headers=auth(artisan)).status_code == 403

    users = client.get("/api/v1/admin/users", headers=auth(admin))
    assert users.status_code == 200
    assert users.json()
    assert all("password_hash" not in row for row in users.json())

    products = client.get(
        "/api/v1/admin/products",
        headers=auth(admin),
        params={"status_value": "Published"},
    )
    assert products.status_code == 200
    assert all(row["status"] == "Published" for row in products.json())

    orders = client.get("/api/v1/orders/admin/orders", headers=auth(admin))
    assert orders.status_code == 200
    assert client.get("/api/v1/orders/admin/orders", headers=auth(buyer)).status_code == 403
    audit = client.get("/api/v1/admin/audit", headers=auth(admin))
    assert audit.status_code == 200


def test_artisan_workspace_is_available_before_approval_but_operations_remain_scoped(
    client: TestClient,
):
    token = _register_recommendation_user(
        client, "workspace-draft-artisan@example.com"
    )
    # Registration creates a customer; seller onboarding is the operation that
    # promotes the account to an artisan and creates its Draft store.
    created = client.post(
        "/api/v1/seller/store",
        headers=auth(token),
        json={
            "name": "Draft Workspace Studio",
            "story": "A small studio preparing handmade work.",
            "craft": "Ceramics",
        },
    )
    assert created.status_code == 201, created.text

    profile = client.get("/api/v1/seller/store", headers=auth(token))
    assert profile.status_code == 200
    assert profile.json()["state"] == "Draft"
    listings = client.get("/api/v1/products/mine", headers=auth(token))
    assert listings.status_code == 200

    draft = client.post(
        "/api/v1/products",
        headers=auth(token),
        json={
            "name": "Draft workspace bowl",
            "description": "A draft prepared before approval.",
            "category": "Ceramics",
            "material": "Clay",
            "price": 38,
            "stock": 4,
            "status": "Draft",
        },
    )
    assert draft.status_code == 201, draft.text
    product_id = draft.json()["id"]
    published = client.patch(
        f"/api/v1/products/{product_id}",
        headers=auth(token),
        json={"status": "Published"},
    )
    assert published.status_code == 403
    seller_orders = client.get("/api/v1/orders/seller/orders", headers=auth(token))
    assert seller_orders.status_code == 403


def test_seller_review_visibility_is_scoped_and_read_only(client: TestClient):
    artisan = token_for(client, "artisan@example.com", "Demo12345")
    buyer = token_for(client, "buyer@example.com", "Demo12345")
    response = client.get("/api/v1/reviews/seller", headers=auth(artisan))
    assert response.status_code == 200
    assert client.get("/api/v1/reviews/seller", headers=auth(buyer)).status_code == 403
    assert client.delete("/api/v1/reviews/1", headers=auth(artisan)).status_code in {404, 405}


def _recommendation_items_after_events(
    client: TestClient,
    email: str,
    events: list[dict],
) -> list[dict]:
    token = _register_recommendation_user(client, email)
    for event in events:
        payload = {
            "event_id": event["event_id"],
            "product_id": event["product_id"],
            "event_type": event["event_type"],
        }
        if "weight" in event:
            payload["weight"] = event["weight"]
        if "occurred_at" in event:
            payload["occurred_at"] = event["occurred_at"]
        response = client.post(
            "/api/v1/recommendations/events",
            headers=auth(token),
            json=payload,
        )
        assert response.status_code == 201, (event["event_id"], response.text)
    response = client.get(
        "/api/v1/recommendations", params={"limit": 24}, headers=auth(token)
    )
    assert response.status_code == 200
    return response.json()["items"]


@pytest.mark.parametrize(
    ("event_type", "expected_reason", "expected_score"),
    [
        ("PRODUCT_VIEW", "Based on products you viewed", 4.098),
        ("FAVORITE_ADD", "Based on products you saved", 24.098),
        ("CART_ADD", "Based on products in your cart", 16.098),
        ("RECOMMENDATION_CLICK", "Based on recommendations you opened", 8.098),
    ],
)
def test_recommendation_reason_matches_contributing_event_type(
    client: TestClient,
    event_type: str,
    expected_reason: str,
    expected_score: float,
):
    slug = event_type.lower().replace("_", "-")
    items = _recommendation_items_after_events(
        client,
        f"reason-single-{slug}@example.com",
        [
            {
                "event_id": f"reason-single-{slug}",
                "product_id": 5,
                "event_type": event_type,
            }
        ],
    )
    item_seven = next(item for item in items if item["id"] == 7)
    assert item_seven["reason"] == expected_reason
    assert item_seven["score"] == expected_score
    if event_type != "FAVORITE_ADD":
        assert all("saved" not in item["reason"].lower() for item in items)


def test_recommendation_reason_for_artisan_similarity_does_not_claim_following(
    client: TestClient,
):
    items = _recommendation_items_after_events(
        client,
        "reason-artisan@example.com",
        [
            {
                "event_id": "reason-artisan-view",
                "product_id": 27,
                "event_type": "PRODUCT_VIEW",
            }
        ],
    )
    item_four = next(item for item in items if item["id"] == 4)
    assert item_four["reason"] == "Based on products you viewed"
    assert item_four["score"] == 1.248
    assert all(
        "follow" not in item["reason"].lower()
        and "studio" not in item["reason"].lower()
        for item in items
    )


def test_recommendation_reason_uses_strongest_weighted_contribution(
    client: TestClient,
):
    items = _recommendation_items_after_events(
        client,
        "reason-strongest@example.com",
        [
            {
                "event_id": "reason-strongest-favorite",
                "product_id": 5,
                "event_type": "FAVORITE_ADD",
            },
            {
                "event_id": "reason-strongest-view",
                "product_id": 5,
                "event_type": "PRODUCT_VIEW",
            },
        ],
    )
    item_seven = next(item for item in items if item["id"] == 7)
    assert item_seven["reason"] == "Based on products you saved"
    assert item_seven["score"] == 28.098


def test_recommendation_reason_equal_contributions_use_most_recent_event(
    client: TestClient,
):
    items = _recommendation_items_after_events(
        client,
        "reason-tie-view-newer@example.com",
        [
            {
                "event_id": "reason-tie-view-newer-view",
                "product_id": 5,
                "event_type": "PRODUCT_VIEW",
                "occurred_at": "2026-01-02T00:00:00",
            },
            {
                "event_id": "reason-tie-view-newer-click",
                "product_id": 5,
                "event_type": "RECOMMENDATION_CLICK",
                "weight": 0.5,
                "occurred_at": "2026-01-01T00:00:00",
            },
        ],
    )
    item_seven = next(item for item in items if item["id"] == 7)
    assert item_seven["reason"] == "Based on products you viewed"
    assert item_seven["score"] == 8.098

    items = _recommendation_items_after_events(
        client,
        "reason-tie-click-newer@example.com",
        [
            {
                "event_id": "reason-tie-click-newer-click",
                "product_id": 5,
                "event_type": "RECOMMENDATION_CLICK",
                "weight": 0.5,
                "occurred_at": "2026-01-02T00:00:00",
            },
            {
                "event_id": "reason-tie-click-newer-view",
                "product_id": 5,
                "event_type": "PRODUCT_VIEW",
                "occurred_at": "2026-01-01T00:00:00",
            },
        ],
    )
    item_seven = next(item for item in items if item["id"] == 7)
    assert item_seven["reason"] == "Based on recommendations you opened"
    assert item_seven["score"] == 8.098


def test_recommendation_reason_is_generic_without_contributing_event(
    client: TestClient,
):
    guest_items = client.get("/api/v1/recommendations", params={"limit": 24}).json()[
        "items"
    ]
    assert len(guest_items) == 24
    assert all(item["reason"] == "General pick" for item in guest_items)

    items = _recommendation_items_after_events(
        client,
        "reason-generic@example.com",
        [
            {
                "event_id": "reason-generic-view",
                "product_id": 1,
                "event_type": "PRODUCT_VIEW",
            }
        ],
    )
    item_five = next(item for item in items if item["id"] == 5)
    assert item_five["reason"] == "Handmade pick"
    assert item_five["score"] == 0.248


def test_content_recommendations_use_product_context_reason(client: TestClient):
    response = client.get(
        "/api/v1/recommendations", params={"product_id": 5, "limit": 24}
    )
    assert response.status_code == 200
    items = response.json()["items"]
    assert items
    assert all(item["reason"] == "Similar to this product" for item in items)
    item_seven = next(item for item in items if item["id"] == 7)
    assert item_seven["reason"] == "Similar to this product"
    assert item_seven["score"] == 6.598


def test_frontend_recommendation_fallback_labels_are_truthful():
    root = Path(__file__).resolve().parents[1]
    source = (root / "js" / "app.js").read_text(encoding="utf-8")
    start = source.index("async function recommendations()")
    end = source.index("function help()", start)
    fallback = source[start:end]
    assert "Similar saved category" not in fallback
    assert "Similar to a saved category" in fallback
    assert "General pick" in fallback
    assert "Frontend fallback" in fallback
    assert "not a backend-powered personalized recommendation" in fallback
    assert (
        "hasLocalSavedCategories&&favorites.some(f=>f.category===p.category)"
        "?'Similar to a saved category':'General pick'"
    ) in fallback
    backend_source = (
        root / "backend" / "routers" / "recommendations.py"
    ).read_text(encoding="utf-8")
    assert "From a studio you follow" not in backend_source
    assert "Similar saved category" not in backend_source
