"""Data Marketplace API (v7.0).

Dataset catalog discovery, descriptions, ratings, access requests with approval
workflows, versioning, and usage tracking. Restricted and private listings are
never exposed in discovery or previews to unauthorized users.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import record_audit, require_permission
from app.db.session import get_db
from app.models import DataAccessRequest, DataMarketplaceListing, Dataset, User

router = APIRouter(prefix="/data-marketplace", tags=["Data Marketplace"])


class ListingIn(BaseModel):
    dataset_id: int
    title: str = Field(min_length=2, max_length=200)
    description: str = ""
    category: str = "general"
    visibility: str = Field(default="public_org", pattern="^(public_org|restricted|private)$")
    tags: List[str] = []


class RateIn(BaseModel):
    rating: float = Field(ge=1.0, le=5.0)


class AccessRequestIn(BaseModel):
    justification: str = Field(min_length=4, max_length=1000)


class ReviewRequestIn(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")


def _can_discover(listing: DataMarketplaceListing, user: User) -> bool:
    if listing.org_id != user.org_id:
        return False
    if user.role in ("super_admin", "org_admin", "governance_manager"):
        return True
    if listing.visibility == "public_org":
        return True
    return listing.owner_email == user.email


@router.get("/listings")
def discover_listings(
    q: str = "",
    category: str = "",
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DataMarketplaceListing)
        .filter(DataMarketplaceListing.org_id == current_user.org_id)
        .order_by(DataMarketplaceListing.usage_count.desc(), DataMarketplaceListing.id.desc())
        .all()
    )
    low = q.lower().strip()
    out = []
    for item in rows:
        if not _can_discover(item, current_user):
            continue
        if category and item.category.lower() != category.lower():
            continue
        if low and low not in item.title.lower() and low not in item.description.lower():
            continue
        out.append({
            "id": item.id,
            "dataset_id": item.dataset_id,
            "title": item.title,
            "description": item.description,
            "category": item.category,
            "owner_email": item.owner_email,
            "visibility": item.visibility,
            "version": item.version,
            "rating_avg": round(item.rating_avg, 2),
            "rating_count": item.rating_count,
            "usage_count": item.usage_count,
            "tags": item.tags_json,
        })
    return out


@router.post("/listings", status_code=status.HTTP_201_CREATED)
def publish_listing(
    payload: ListingIn,
    current_user: User = Depends(require_permission("datasets:write")),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.org_id == current_user.org_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    existing_cnt = (
        db.query(DataMarketplaceListing)
        .filter(DataMarketplaceListing.org_id == current_user.org_id, DataMarketplaceListing.dataset_id == ds.id)
        .count()
    )
    item = DataMarketplaceListing(
        org_id=current_user.org_id,
        dataset_id=ds.id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        owner_email=current_user.email,
        visibility=payload.visibility,
        version=existing_cnt + 1,
        tags_json=payload.tags,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    record_audit(db, current_user, "marketplace.listing_published", "data_marketplace_listing", item.id, {"visibility": item.visibility})
    return {"id": item.id, "title": item.title, "visibility": item.visibility, "version": item.version}


@router.post("/listings/{listing_id}/use")
def record_listing_usage(
    listing_id: int,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    item = db.query(DataMarketplaceListing).filter(DataMarketplaceListing.id == listing_id, DataMarketplaceListing.org_id == current_user.org_id).first()
    if not item or not _can_discover(item, current_user):
        raise HTTPException(status_code=404, detail="Authorized marketplace listing not found.")
    item.usage_count += 1
    db.commit()
    return {"id": item.id, "usage_count": item.usage_count}


@router.post("/listings/{listing_id}/rate")
def rate_listing(
    listing_id: int,
    payload: RateIn,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    item = db.query(DataMarketplaceListing).filter(DataMarketplaceListing.id == listing_id, DataMarketplaceListing.org_id == current_user.org_id).first()
    if not item or not _can_discover(item, current_user):
        raise HTTPException(status_code=404, detail="Authorized marketplace listing not found.")
    total = item.rating_avg * item.rating_count + payload.rating
    item.rating_count += 1
    item.rating_avg = total / item.rating_count
    db.commit()
    return {"id": item.id, "rating_avg": round(item.rating_avg, 2), "rating_count": item.rating_count}


@router.post("/listings/{listing_id}/request-access", status_code=status.HTTP_201_CREATED)
def request_access(
    listing_id: int,
    payload: AccessRequestIn,
    current_user: User = Depends(require_permission("datasets:read")),
    db: Session = Depends(get_db),
):
    item = db.query(DataMarketplaceListing).filter(DataMarketplaceListing.id == listing_id, DataMarketplaceListing.org_id == current_user.org_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Listing not found.")
    # Do not leak restricted listing details in response
    req = DataAccessRequest(
        org_id=current_user.org_id,
        listing_id=item.id,
        requester_email=current_user.email,
        justification=payload.justification,
        status="pending",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return {"id": req.id, "status": req.status, "listing_id": req.listing_id}


@router.get("/access-requests")
def list_access_requests(
    current_user: User = Depends(require_permission("governance:read")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(DataAccessRequest)
        .filter(DataAccessRequest.org_id == current_user.org_id)
        .order_by(DataAccessRequest.id.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "listing_id": r.listing_id,
            "requester_email": r.requester_email,
            "justification": r.justification,
            "status": r.status,
            "reviewed_by": r.reviewed_by,
            "reviewed_at": r.reviewed_at,
        }
        for r in rows
    ]


@router.post("/access-requests/{request_id}/review")
def review_access_request(
    request_id: int,
    payload: ReviewRequestIn,
    current_user: User = Depends(require_permission("governance:manage")),
    db: Session = Depends(get_db),
):
    req = db.query(DataAccessRequest).filter(DataAccessRequest.id == request_id, DataAccessRequest.org_id == current_user.org_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Access request not found.")
    req.status = payload.decision
    req.reviewed_by = current_user.email
    req.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    record_audit(db, current_user, f"marketplace.access_{payload.decision}", "data_access_request", req.id)
    return {"id": req.id, "status": req.status, "reviewed_by": req.reviewed_by}
