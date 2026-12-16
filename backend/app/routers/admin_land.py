"""Superadmin operations for land (Module 04.04/04.05) and farmer crop cycles.

- land listings: full admin management — list/add/edit/delete plus status
  moderation (open / matched / leased / expired / suspended).
- lease requests (farmer → landlord interest): list + accept/decline + edit +
  delete.
- crop cycles: global list (AI-planner flag marks AI Crop Plan confirmations;
  My Crops lists all registrations) + admin add/edit/delete.

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory, every
action recorded in the upstream audit_logs collection.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_doc, query, query_with_ids, set_doc
from app.core.deps import admin_action, get_current_superadmin
from app.services.advisory import general_npk_recommendation, is_crop_cycle_deleted

router = APIRouter(prefix="/admin", tags=["admin-land"])

LISTING_STATUSES = {"open", "matched", "leased", "expired", "suspended", "rejected"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _admin_uid(claims: dict) -> str:
    return claims.get("uid") or claims.get("id", "")


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


async def _attach_npk(rows: list[dict]) -> None:
    """Attach the farmer's latest saved NPK calculation for each crop row, or a
    general recommended dose per acre when the farmer has not run the calculator."""
    if not rows:
        return
    calcs = await query_with_ids("npk_calculations", limit=500)
    calcs.sort(key=lambda c: c.get("createdAt") or "", reverse=True)
    by_cycle: dict[str, dict] = {}
    by_farmer_crop: dict[tuple[str, str], dict] = {}
    for c in calcs:
        cid = str(c.get("cropCycleId") or "")
        if cid and cid not in by_cycle:
            by_cycle[cid] = c
        pair = (str(c.get("userId") or ""), str(c.get("crop") or "").strip().lower())
        if pair[0] and pair[1] and pair not in by_farmer_crop:
            by_farmer_crop[pair] = c

    soil_cache: dict[str, str] = {}
    for row in rows:
        uid = str(row.get("userId") or row.get("farmerId") or "")
        calc = by_cycle.get(str(row.get("id") or "")) or by_farmer_crop.get(
            (uid, str(row.get("crop") or "").strip().lower())
        )
        if calc:
            row["npk"] = {
                "source": "calculated",
                "soilType": calc.get("soilType") or "",
                "n": calc.get("n"),
                "p": calc.get("p"),
                "k": calc.get("k"),
                "ureaKgPerAcre": calc.get("ureaKgPerAcre"),
                "dapKgPerAcre": calc.get("dapKgPerAcre"),
                "mopKgPerAcre": calc.get("mopKgPerAcre"),
                "calculatedAt": calc.get("createdAt") or "",
            }
            continue
        if uid and uid not in soil_cache:
            farmer = await get_doc("users", uid)
            soil_cache[uid] = str((farmer or {}).get("soilType") or "")
        soil = str(row.get("soilType") or soil_cache.get(uid) or "black")
        general = general_npk_recommendation(str(row.get("crop") or ""), soil)
        row["npk"] = {
            "source": "general",
            "soilType": soil,
            "n": None,
            "p": None,
            "k": None,
            "ureaKgPerAcre": general.ureaKgPerAcre,
            "dapKgPerAcre": general.dapKgPerAcre,
            "mopKgPerAcre": general.mopKgPerAcre,
            "calculatedAt": "",
        }


# ------------------------------------------------------------------ crop cycles

@router.get("/crop-cycles")
async def list_crop_cycles(
    crop: str = "",
    season: str = "",
    stage: str = "",
    planner: str = "",
    farmerId: str = "",
    deleted: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """All crop registrations; planner=true filters AI-planner confirmations.
    deleted=true returns only soft-deleted cycles, deleted=false active only."""
    docs = await query_with_ids("crop_cycles", limit=2000)
    if farmerId:
        docs = [d for d in docs if d.get("userId") == farmerId]
    if planner in ("true", "1"):
        docs = [d for d in docs if d.get("fromPlanner") is True]
    elif planner in ("false", "0"):
        docs = [d for d in docs if not d.get("fromPlanner")]
    if deleted in ("true", "1"):
        docs = [d for d in docs if is_crop_cycle_deleted(d)]
    elif deleted in ("false", "0"):
        docs = [d for d in docs if not is_crop_cycle_deleted(d)]
    if crop:
        docs = [d for d in docs if crop.lower() in str(d.get("crop", "")).lower()]
    if season:
        docs = [d for d in docs if season.lower() in str(d.get("season", "")).lower()]
    if stage:
        docs = [d for d in docs if stage.lower() in str(d.get("stage") or d.get("status") or "").lower()]
    for d in docs:
        if not d.get("id"):
            d["id"] = d.get("cycleId") or ""
        d["isDeleted"] = is_crop_cycle_deleted(d)
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    result = _page(docs, page, pageSize)
    await _attach_npk(result["data"])
    return result


class CropCycleIn(BaseModel):
    farmerId: str = Field(..., description="owning farmer user id")
    crop: str = Field(..., min_length=1)
    plotId: str = ""
    district: str = ""
    season: str = ""
    plannedDate: str = ""
    areaAcres: Optional[float] = Field(None, gt=0)
    stage: str = "growing"
    fromPlanner: bool = False
    notes: str = ""


@router.post("/crop-cycles", status_code=201)
async def create_crop_cycle(body: CropCycleIn, admin: dict = Depends(admin_action("crop_cycle_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({
        "id": doc_id,
        "userId": body.farmerId,
        "createdBy": "admin",
        "adminId": _admin_uid(admin),
        "isIntent": False,
        "createdAt": _now(),
        "updatedAt": _now(),
    })
    await set_doc("crop_cycles", doc_id, doc)
    return doc


class CropCycleUpdateIn(BaseModel):
    """Partial admin edit — the ops edit form sends only the fields the
    operator filled (the gateway drops empty ones), so every field is
    optional and only provided values are applied (DriverEditIn convention).
    farmerId stays owned by the record unless explicitly reassigned."""

    farmerId: Optional[str] = None
    crop: Optional[str] = Field(None, min_length=1)
    plotId: Optional[str] = None
    district: Optional[str] = None
    season: Optional[str] = None
    plannedDate: Optional[str] = None
    areaAcres: Optional[float] = Field(None, gt=0)
    stage: Optional[str] = None
    fromPlanner: Optional[bool] = None
    notes: Optional[str] = None


@router.put("/crop-cycles/{cycle_id}")
async def update_crop_cycle(cycle_id: str, body: CropCycleUpdateIn, admin: dict = Depends(admin_action("crop_cycle_update"))):
    existing = await get_doc("crop_cycles", cycle_id)
    if existing is None or is_crop_cycle_deleted(existing):
        _error(404, "NOT_FOUND", "crop cycle not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    doc = {**existing, **changes,
           "userId": changes.get("farmerId") or existing.get("userId"),
           "id": cycle_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("crop_cycles", cycle_id, doc)
    return doc


@router.delete("/crop-cycles/{cycle_id}", status_code=204)
async def delete_crop_cycle(
    cycle_id: str,
    x_audit_reason: str | None = Header(None),
    admin: dict = Depends(admin_action("crop_cycle_delete")),
):
    """Soft-delete a crop cycle so Superadmin My Crops keeps a Deleted record."""
    existing = await get_doc("crop_cycles", cycle_id)
    if existing is None or is_crop_cycle_deleted(existing):
        _error(404, "NOT_FOUND", "crop cycle not found")
    now = _now()
    existing.update({
        "status": "deleted",
        "isDeleted": True,
        "deletedAt": now,
        "deletedBy": _admin_uid(admin),
        "deletedByRole": "admin",
        "deleteReason": (x_audit_reason or "").strip(),
        "updatedAt": now,
        "lastAdminAction": {"by": _admin_uid(admin), "at": now, "action": "delete"},
    })
    await set_doc("crop_cycles", cycle_id, existing)


# ------------------------------------------------------------------ land listings

class LandListingAdminIn(BaseModel):
    landlordId: str = ""
    village: str = Field(..., min_length=1)
    district: str = Field(..., min_length=1)
    state: str = ""
    areaAcres: float = Field(gt=0)
    expectedRentRupees: float = Field(gt=0)
    rentUnit: str = "perAcrePerYear"
    soilType: str = ""
    waterSource: str = ""
    irrigated: Optional[bool] = None
    tenureMonths: Optional[int] = Field(None, ge=1)
    status: str = "open"
    notes: str = ""


@router.get("/land/listings")
async def list_land_listings(
    status: str = "",
    region: str = "",
    admin: dict = Depends(get_current_superadmin),
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
):
    docs = await query("land_listings", limit=2000)
    if status:
        docs = [d for d in docs if d.get("status") == status]
    if region:
        needle = region.lower()
        docs = [d for d in docs if needle in f"{d.get('village', '')} {d.get('district', '')} {d.get('state', '')}".lower()]
    for d in docs:
        d.setdefault("id", d.get("listingId", ""))
    docs.sort(key=lambda d: d.get("createdAt", "") or d.get("listedAt", ""), reverse=True)
    return _page(docs, page, pageSize)


@router.post("/land/listings", status_code=201)
async def create_land_listing(body: LandListingAdminIn, admin: dict = Depends(admin_action("land_listing_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({
        "id": doc_id,
        "landlordId": body.landlordId,
        "createdBy": "admin",
        "adminId": _admin_uid(admin),
        "createdAt": _now(),
        "updatedAt": _now(),
    })
    await set_doc("land_listings", doc_id, doc)
    return doc


@router.put("/land/listings/{listing_id}")
async def update_land_listing(listing_id: str, body: LandListingAdminIn, admin: dict = Depends(admin_action("land_listing_update"))):
    existing = await get_doc("land_listings", listing_id)
    if existing is None:
        _error(404, "NOT_FOUND", "land listing not found")
    doc = {**existing, **body.model_dump(), "landlordId": body.landlordId, "id": listing_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("land_listings", listing_id, doc)
    return doc


@router.delete("/land/listings/{listing_id}", status_code=204)
async def delete_land_listing(listing_id: str, admin: dict = Depends(admin_action("land_listing_delete"))):
    if await get_doc("land_listings", listing_id) is None:
        _error(404, "NOT_FOUND", "land listing not found")
    await delete_doc("land_listings", listing_id)


class LandListingStatusIn(BaseModel):
    status: str = Field(..., description="open | matched | leased | expired | suspended | rejected")
    reason: str = ""


@router.post("/land/listings/{listing_id}/status")
async def moderate_land_listing(listing_id: str, body: LandListingStatusIn, admin: dict = Depends(admin_action("land_listing_status"))):
    if body.status not in LISTING_STATUSES:
        _error(422, "BAD_STATUS", f"status must be one of {sorted(LISTING_STATUSES)}")
    existing = await get_doc("land_listings", listing_id)
    if existing is None:
        _error(404, "NOT_FOUND", "land listing not found")
    doc = {**existing, "id": listing_id, "status": body.status, "updatedAt": _now(),
           "adminReview": {"decision": body.status, "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("land_listings", listing_id, doc)
    return doc


# ------------------------------------------------------------------ lease requests

class LeaseRequestReviewIn(BaseModel):
    reason: str = ""


class LeaseRequestEditIn(BaseModel):
    durationMonths: Optional[int] = Field(None, ge=1)
    offeredRentRupees: Optional[float] = Field(None, ge=0)
    intendedCrop: Optional[str] = None
    proposedStartDate: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None


@router.get("/land/lease-requests")
async def list_lease_requests(
    status: str = "",
    persona: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("lease_requests", limit=2000)
    if status:
        docs = [d for d in docs if d.get("status") == status]
    if persona:
        docs = [d for d in docs if persona.lower() in str(d.get("requesterPersona", "")).lower()]
    for d in docs:
        d.setdefault("id", d.get("requestId", ""))
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


@router.put("/land/lease-requests/{request_id}")
async def update_lease_request(request_id: str, body: LeaseRequestEditIn, admin: dict = Depends(admin_action("lease_request_update"))):
    existing = await get_doc("lease_requests", request_id)
    if existing is None:
        _error(404, "NOT_FOUND", "lease request not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    doc = {**existing, **changes, "id": request_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("lease_requests", request_id, doc)
    return doc


@router.post("/land/lease-requests/{request_id}/accept")
async def accept_lease_request(request_id: str, body: LeaseRequestReviewIn, admin: dict = Depends(admin_action("lease_request_accept"))):
    existing = await get_doc("lease_requests", request_id)
    if existing is None:
        _error(404, "NOT_FOUND", "lease request not found")
    doc = {**existing, "id": request_id, "status": "accepted", "updatedAt": _now(),
           "adminReview": {"decision": "accepted", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("lease_requests", request_id, doc)
    return doc


@router.post("/land/lease-requests/{request_id}/decline")
async def decline_lease_request(request_id: str, body: LeaseRequestReviewIn, admin: dict = Depends(admin_action("lease_request_decline"))):
    existing = await get_doc("lease_requests", request_id)
    if existing is None:
        _error(404, "NOT_FOUND", "lease request not found")
    doc = {**existing, "id": request_id, "status": "declined", "updatedAt": _now(),
           "adminReview": {"decision": "declined", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("lease_requests", request_id, doc)
    return doc


@router.delete("/land/lease-requests/{request_id}", status_code=204)
async def delete_lease_request(request_id: str, admin: dict = Depends(admin_action("lease_request_delete"))):
    if await get_doc("lease_requests", request_id) is None:
        _error(404, "NOT_FOUND", "lease request not found")
    await delete_doc("lease_requests", request_id)
