"""Event collection and consent-aware, eligibility-filtered recommendations."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import CurrentUser, DbSession, OptionalUser, require_admin
from ..models import Product, RecommendationEvent, RecommendationDatasetSnapshot, Store, User
from ..schemas import Message, RecommendationEventIn, RecommendationList, RecommendationOut, RecommendationSnapshotOut
from ..services import audit, create_recommendation_snapshot, product_is_eligible, purge_recommendation_events
from ..utils import utcnow

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
admin_router = APIRouter(prefix="/admin/recommendations", tags=["admin"])

EVENT_WEIGHTS = {
    "PRODUCT_VIEW": 0.5,
    "FAVORITE_ADD": 3.0,
    "CART_ADD": 2.0,
    "DISMISS": -4.0,
}

EVENT_REASON_LABELS = {
    "PRODUCT_VIEW": "Based on products you viewed",
    "FAVORITE_ADD": "Based on products you saved",
    "CART_ADD": "Based on products in your cart",
    "RECOMMENDATION_CLICK": "Based on recommendations you opened",
}
PRODUCT_CONTEXT_REASON = "Similar to this product"


def _recency_key(event: RecommendationEvent) -> tuple[datetime, datetime, int]:
    """Return a comparable, deterministic recency key for tie-breaking."""

    def normalize(value: datetime | None) -> datetime:
        if value is None:
            return datetime.min
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    return (normalize(event.occurred_at), normalize(event.created_at), event.id or 0)


@router.post("/events", response_model=Message, status_code=status.HTTP_201_CREATED)
def record_event(payload: RecommendationEventIn, user: OptionalUser, db: DbSession) -> Message:
    if user and not (user.consent and user.personalization):
        return Message(message="Event not recorded because personalization is disabled")
    if not user and payload.event_type not in {
        "PRODUCT_VIEW",
        "RECOMMENDATION_IMPRESSION",
        "RECOMMENDATION_CLICK",
    }:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required for this event type",
        )
    product = db.get(Product, payload.product_id)
    if not product or not product_is_eligible(db, product):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if payload.event_type == "RECOMMENDATION_IMPRESSION" and not payload.recommendation_request_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Recommendation impressions require a request id",
        )
    event_id = payload.event_id or secrets.token_hex(12)
    existing = db.scalar(select(RecommendationEvent).where(RecommendationEvent.event_id == event_id))
    if existing:
        if (
            existing.product_id != product.id
            or existing.user_id != (user.id if user else None)
            or existing.event_type != payload.event_type
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Event ID was already used for a different event",
            )
        return Message(message="Event already recorded")
    db.add(
        RecommendationEvent(
            event_id=event_id,
            user_id=user.id if user else None,
            product_id=product.id,
            event_type=payload.event_type,
            weight=payload.weight * EVENT_WEIGHTS.get(payload.event_type, 1.0),
            occurred_at=payload.occurred_at or utcnow(),
            received_at=utcnow(),
            session_id=payload.session_id,
            source_context=payload.source_context,
            recommendation_request_id=payload.recommendation_request_id,
            model_version=payload.model_version,
            position=payload.position,
            consent_snapshot=bool(user and user.consent and user.personalization),
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        duplicate = db.scalar(
            select(RecommendationEvent).where(RecommendationEvent.event_id == event_id)
        )
        if duplicate and (
            duplicate.product_id != product.id
            or duplicate.user_id != (user.id if user else None)
            or duplicate.event_type != payload.event_type
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Event ID was already used for a different event",
            )
        return Message(message="Event already recorded")
    return Message(message="Event recorded")


@router.get("", response_model=RecommendationList)
def recommend(
    user: OptionalUser,
    db: DbSession,
    limit: int = 9,
    product_id: int | None = None,
) -> RecommendationList:
    limit = min(max(limit, 1), 24)
    candidates = list(
        db.scalars(
            select(Product)
            .join(User, Product.artisan_id == User.id)
            .join(Store, Store.user_id == User.id)
            .where(
                Product.status == "Published",
                Product.stock > Product.reserved_stock,
                User.is_active.is_(True),
                User.can_sell.is_(True),
                Store.state == "Approved",
            )
        ).all()
    )
    content_source = db.get(Product, product_id) if product_id else None
    if product_id:
        candidates = [p for p in candidates if p.id != product_id]

    dismissed: set[int] = set()
    signals: list[tuple[Product, RecommendationEvent]] = []
    if user and user.consent and user.personalization:
        events = db.scalars(
            select(RecommendationEvent).where(
                RecommendationEvent.user_id == user.id
            ).order_by(RecommendationEvent.created_at.desc()).limit(500)
        ).all()
        source_products = {
            product.id: product
            for product in db.scalars(
                select(Product).where(
                    Product.id.in_({event.product_id for event in events})
                )
            ).all()
        }
        for event in events:
            product = source_products.get(event.product_id)
            if not product:
                continue
            if event.event_type == "DISMISS":
                dismissed.add(product.id)
                continue
            if event.event_type in {
                "FAVORITE_REMOVE",
                "CART_REMOVE",
                "RECOMMENDATION_IMPRESSION",
            }:
                # These events describe removal or exposure, not positive
                # product preference, so they must not become interest signals.
                continue
            signals.append((product, event))

    candidates = [p for p in candidates if p.id not in dismissed]
    scored: list[tuple[Product, float, str]] = []
    for candidate in candidates:
        score = 0.0
        content_match = 0.0
        if content_source:
            if content_source.category == candidate.category:
                content_match += 3.0
            if content_source.material and content_source.material == candidate.material:
                content_match += 2.0
            if content_source.style and content_source.style == candidate.style:
                content_match += 1.0
            if content_source.color and content_source.color == candidate.color:
                content_match += 1.0
            source_tags = set(content_source.tags or [])
            candidate_tags = set(candidate.tags or [])
            if source_tags and candidate_tags:
                content_match += min(len(source_tags.intersection(candidate_tags)), 2) * 0.5
            score += content_match
        best_reason: str | None = None
        best_contribution = 0.0
        best_recency: tuple | None = None
        for source, event in signals:
            weight = event.weight
            match = 0.0
            if source.category == candidate.category:
                match += 3.0
            if source.material and source.material == candidate.material:
                match += 2.0
            if source.style and source.style == candidate.style:
                match += 1.0
            if source.artisan == candidate.artisan:
                match += 2.0
            score += match * weight
            if match > 0.0:
                contribution = match * weight
                label = EVENT_REASON_LABELS.get(event.event_type)
                if label and contribution > 0.0:
                    recency = _recency_key(event)
                    is_stronger = contribution > best_contribution + 1e-12
                    is_tie = abs(contribution - best_contribution) <= 1e-12
                    if best_recency is None or is_stronger or (
                        is_tie and recency > best_recency
                    ):
                        best_reason = label
                        best_contribution = contribution
                        best_recency = recency
        score += (0.15 if candidate.featured else 0.0) + (candidate.rating / 50.0)
        if content_source and content_match > 0.0:
            reason = PRODUCT_CONTEXT_REASON
        elif best_reason is not None:
            reason = best_reason
        else:
            reason = "General pick" if not signals else "Handmade pick"
        scored.append((candidate, round(score, 3), reason))

    scored.sort(key=lambda row: (-row[1], row[0].id))
    chosen = scored[:limit]
    return RecommendationList(
        items=[
            RecommendationOut(
                id=product.id,
                slug=product.slug,
                name=product.name,
                image=product.image,
                cloudinary_url=product.cloudinary_url,
                cloudinary_public_id=product.cloudinary_public_id,
                price=product.price,
                category=product.category,
                artisan=product.artisan,
                score=score,
                reason=reason,
            )
            for product, score, reason in chosen
        ]
    )


@admin_router.post("/retention-cleanup", response_model=Message)
def retention_cleanup(
    user: CurrentUser, db: DbSession, retention_days: int = 90, _=Depends(require_admin)
) -> Message:
    if retention_days < 1 or retention_days > 3650:
        raise HTTPException(status_code=400, detail="Invalid retention period")
    deleted = purge_recommendation_events(db, retention_days, user.id)
    db.commit()
    return Message(message=f"Deleted {deleted} expired recommendation events")


@admin_router.post("/snapshots", response_model=RecommendationSnapshotOut, status_code=201)
def create_snapshot(
    user: CurrentUser, db: DbSession, _=Depends(require_admin)
) -> RecommendationSnapshotOut:
    snapshot = create_recommendation_snapshot(db, user.id)
    db.commit()
    db.refresh(snapshot)
    return RecommendationSnapshotOut.model_validate(snapshot)
