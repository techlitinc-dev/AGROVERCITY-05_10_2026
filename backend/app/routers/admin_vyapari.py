"""Superadmin operations for the Agri Vyapari (broker) persona.

Adds the admin surface behind the superadmin console's Module 04.02:
- requirements: the `demands` collection (buyer/vyapari posted requirements)
  with full admin management — list/add/edit/delete plus approve/reject
  moderation.
- produce-searches: the `produce_searches` log written by the market
  lots-browse flow (Find Produce analytics). List/add/delete.
- connections: user follow relationships (`users/{uid}/follows` subcollections)
  presented as connections. List/delete.

All endpoints require the superadmin role. Mutations additionally use
`admin_action(...)` (Rule 8): X-Audit-Reason header mandatory, every action
recorded in the upstream audit_logs collection.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_db, get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/vyapari", tags=["admin-vyapari"])

VYAPARI_PROFILES = {"broker", "agrivyapari", "agri_vyapari", "vyapari"}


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


# ---------------------------------------------------------------- requirements

class RequirementIn(BaseModel):
    buyerId: str = ""
    crop: str = Field(min_length=1)
    variety: str = ""
    quantity: float = Field(gt=0)
    unit: str = "quintal"
    maxPrice: int = Field(default=0, ge=0)
    district: str = ""
    deliveryLocation: str = ""
    neededBy: str = ""
    notes: str = ""
    audience: str = "industrialBuyer"
    status: str = "open"


class RequirementReviewIn(BaseModel):
    reason: str = ""


@router.get("/requirements")
async def list_requirements(
    status: str = "",
    crop: str = "",
    region: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("demands", limit=2000)
    items = []
    for d in docs:
        if status and d.get("status") != status:
            continue
        if crop and crop.lower() not in str(d.get("crop", "")).lower():
            continue
        region_text = f"{d.get('district', '')} {d.get('deliveryLocation', '')} {d.get('state', '')}"
        if region and region.lower() not in region_text.lower():
            continue
        responses = d.get("applicationsCount")
        if responses is None:
            responses = len(d.get("applications") or [])
        items.append({**d, "id": d.get("id", ""), "responses": responses})
    items.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(items, page, pageSize)


@router.post("/requirements", status_code=201)
async def create_requirement(body: RequirementIn, admin: dict = Depends(admin_action("vyapari_requirement_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({
        "id": doc_id,
        "createdBy": "admin",
        "adminId": _admin_uid(admin),
        "createdAt": _now(),
        "updatedAt": _now(),
        "applications": [],
    })
    await set_doc("demands", doc_id, doc)
    return doc


@router.put("/requirements/{req_id}")
async def update_requirement(req_id: str, body: RequirementIn, admin: dict = Depends(admin_action("vyapari_requirement_update"))):
    existing = await get_doc("demands", req_id)
    if existing is None:
        _error(404, "NOT_FOUND", "requirement not found")
    doc = {**existing, **body.model_dump(), "id": req_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("demands", req_id, doc)
    return doc


@router.delete("/requirements/{req_id}", status_code=204)
async def delete_requirement(req_id: str, admin: dict = Depends(admin_action("vyapari_requirement_delete"))):
    if await get_doc("demands", req_id) is None:
        _error(404, "NOT_FOUND", "requirement not found")
    await delete_doc("demands", req_id)


@router.post("/requirements/{req_id}/approve")
async def approve_requirement(req_id: str, body: RequirementReviewIn, admin: dict = Depends(admin_action("vyapari_requirement_approve"))):
    existing = await get_doc("demands", req_id)
    if existing is None:
        _error(404, "NOT_FOUND", "requirement not found")
    doc = {**existing, "id": req_id, "status": "open", "updatedAt": _now(),
           "adminReview": {"decision": "approved", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("demands", req_id, doc)
    return doc


@router.post("/requirements/{req_id}/reject")
async def reject_requirement(req_id: str, body: RequirementReviewIn, admin: dict = Depends(admin_action("vyapari_requirement_reject"))):
    existing = await get_doc("demands", req_id)
    if existing is None:
        _error(404, "NOT_FOUND", "requirement not found")
    doc = {**existing, "id": req_id, "status": "rejected", "updatedAt": _now(),
           "adminReview": {"decision": "rejected", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("demands", req_id, doc)
    return doc


# --------------------------------------------------------------- produce searches

class ProduceSearchIn(BaseModel):
    crop: str = ""
    state: str = ""
    minQty: Optional[float] = None
    resultCount: int = Field(default=0, ge=0)
    searcherId: str = ""
    searcherName: str = ""
    searcherPersona: str = ""


@router.get("/produce-searches")
async def list_produce_searches(
    crop: str = "",
    zeroResult: str = "",
    days: int = Query(0, ge=0),
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = []
    snaps = get_db().collection("produce_searches").stream()
    async for snap in snaps:
        d = snap.to_dict() or {}
        d["id"] = snap.id
        docs.append(d)
    if crop:
        docs = [d for d in docs if crop.lower() in str(d.get("crop", "")).lower()]
    if zeroResult in ("true", "1"):
        docs = [d for d in docs if not d.get("resultCount")]
    elif zeroResult in ("false", "0"):
        docs = [d for d in docs if d.get("resultCount")]
    if days:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        docs = [d for d in docs if str(d.get("at", "")) >= cutoff]
    docs.sort(key=lambda d: d.get("at", ""), reverse=True)
    return _page(docs, page, pageSize)


@router.post("/produce-searches", status_code=201)
async def add_produce_search(body: ProduceSearchIn, admin: dict = Depends(admin_action("vyapari_search_add"))):
    doc_id = str(uuid.uuid4())
    doc = {**body.model_dump(), "id": doc_id, "at": _now(), "createdBy": "admin",
           "adminId": _admin_uid(admin)}
    await set_doc("produce_searches", doc_id, doc)
    return doc


@router.delete("/produce-searches/{search_id}", status_code=204)
async def delete_produce_search(search_id: str, admin: dict = Depends(admin_action("vyapari_search_delete"))):
    await delete_doc("produce_searches", search_id)


# ------------------------------------------------------------------- connections

async def _user_brief(uid: str) -> dict:
    user = await get_doc("users", uid) if uid else None
    if not user:
        return {"id": uid, "name": "", "persona": ""}
    return {"id": uid, "name": user.get("name", ""), "persona": user.get("activeProfile", "")}


@router.get("/connections")
async def list_connections(
    persona: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """Every follow relationship, shown as a connection between two users."""
    rows = []
    snaps = get_db().collection_group("follows").stream()
    async for snap in snaps:
        follower_id = snap.reference.parent.parent.id
        d = snap.to_dict() or {}
        rows.append({
            "id": snap.id,
            "followerId": follower_id,
            "targetId": d.get("targetUserId", ""),
            "targetPersona": d.get("personaRole", ""),
            "followerPersona": d.get("followerPersona", ""),
            "connectedAt": d.get("createdAt", d.get("at", "")),
        })
    cache: dict[str, dict] = {}
    for row in rows:
        for key, uid in (("follower", row["followerId"]), ("target", row["targetId"])):
            if uid not in cache:
                cache[uid] = await _user_brief(uid)
            brief = cache[uid]
            row[f"{key}Name"] = brief["name"]
            if not row.get(f"{key}Persona"):
                row[f"{key}Persona"] = brief["persona"]
    if persona:
        needle = persona.lower()
        rows = [r for r in rows if needle in str(r.get("followerPersona", "")).lower()
                or needle in str(r.get("targetPersona", "")).lower()]
    rows.sort(key=lambda r: r.get("connectedAt", ""), reverse=True)
    return _page(rows, page, pageSize)


@router.delete("/connections/{user_id}/{follow_id}", status_code=204)
async def delete_connection(user_id: str, follow_id: str, admin: dict = Depends(admin_action("vyapari_connection_delete"))):
    snap = await get_db().collection("users").document(user_id).collection("follows").document(follow_id).get()
    if not snap.exists:
        _error(404, "NOT_FOUND", "connection not found")
    await snap.reference.delete()
