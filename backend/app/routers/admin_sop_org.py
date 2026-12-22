"""Superadmin SOP router — content CMS & workshops (SOP-18/19/20 residue).

The FPO engine and livestock/vet/gaushala/dairy network desks were removed with
their personas; what remains implements the doc console contract for:
  GET  /admin/livestock/orders                 — audit manure orders
  GET/POST /admin/content/{collection}         — generic CMS list/create
  PUT/DELETE /admin/content/{collection}/{id}  — generic CMS update/remove
  GET  /admin/workshops/{id}/roster            — enrolled farmers for a workshop

The doc-named collections `agri_news`, `agri_channels`, `video_guides` and
`blog_articles` have no user-facing writer; the platform serves that content
from `news`, `channels`, `videos` and `blogs` (see routers/content.py,
routers/gyan.py and the app/data seeds), so the CMS whitelist maps each doc
name to the real collection behind the live surface.
"""
import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.core.db import delete_doc, get_doc, query, set_doc
from app.services.admin_auth import admin_mutation_context, current_admin_user
from app.services.audit import log_admin_action

router = APIRouter(prefix="/admin", tags=["admin"])

# Doc-20 names -> real collections used by routers/content.py, routers/gyan.py
# and the app/data seeds. Unknown names are rejected with 404.
CONTENT_COLLECTIONS = {
    "news": "news",
    "agri_news": "news",
    "channels": "channels",
    "agri_channels": "channels",
    "workshops": "workshops",
    "expert_talks": "expert_talks",
    "videos": "videos",
    "video_guides": "videos",
    "blogs": "blogs",
    "blog_articles": "blogs",
}

POOL_STATUSES = frozenset({"open", "closed", "cancelled"})
POOL_TERMINAL_STATUSES = frozenset({"closed", "cancelled"})


def _error(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": {}},
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _paginate(docs: list, page: int, page_size: int) -> dict:
    start = (page - 1) * page_size
    return {
        "data": docs[start : start + page_size],
        "page": page,
        "pageSize": page_size,
        "total": len(docs),
    }


def _created_key(doc: dict) -> str:
    """Newest-first sort key across doc shapes (createdAt / timestamp / orderDate)."""
    return doc.get("createdAt") or doc.get("timestamp") or doc.get("orderDate") or ""


def _resolve_collection(collection: str) -> str:
    real = CONTENT_COLLECTIONS.get(collection)
    if real is None:
        _error(404, "UNKNOWN_COLLECTION", f"unknown content collection: {collection}")
    return real


# ===========================================================================
# SOP-18 — FPO engine & bulk procurement pools
# ===========================================================================
@router.get("/livestock/orders")
async def audit_livestock_orders(
    source: Optional[str] = Query(None, description="manure"),
    status: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Audit manure orders across the network (per-user
    `users/{uid}/manure_orders` from routers/livestock.py — no top-level
    writer exists)."""
    rows = []

    users = await query("users", [], limit=1000)

    async def _user_order_docs(u: dict):
        uid = u.get("id")
        if not uid:
            return []
        return await query(f"users/{uid}/manure_orders", [], limit=200)

    for u, manure in zip(
        users, await asyncio.gather(*[_user_order_docs(u) for u in users])
    ):
        uid = u.get("id")
        rows.extend({**doc, "source": "manure", "userId": uid} for doc in manure)

    if source:
        rows = [r for r in rows if r.get("source") == source]
    if status:
        rows = [r for r in rows if r.get("status") == status]
    rows.sort(key=_created_key, reverse=True)
    return _paginate(rows, page, pageSize)


class ContentItemIn(BaseModel):
    """Generic CMS item body — common fields validated, any extra field allowed."""

    model_config = ConfigDict(extra="allow")

    title: Optional[str] = Field(default=None, min_length=1)
    status: Optional[str] = None


@router.get("/content/{collection}")
async def list_content(
    collection: str,
    status: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """List and paginate CMS content items for a whitelisted collection."""
    real = _resolve_collection(collection)
    docs = await query(real, [], limit=1000)
    rows = []
    for doc in docs:
        if status and doc.get("status") != status:
            continue
        if search:
            needle = search.lower()
            haystack = " ".join(
                str(doc.get(k) or "")
                for k in ("id", "title", "vernacularTitle", "channelName", "programTitle", "body")
            ).lower()
            if needle not in haystack:
                continue
        rows.append(doc)
    rows.sort(key=_created_key, reverse=True)
    return _paginate(rows, page, pageSize)


@router.post("/content/{collection}", status_code=201)
async def create_content(
    collection: str,
    body: ContentItemIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Create a content item (news, channel, workshop, talk, video, blog)."""
    real = _resolve_collection(collection)
    item_id = f"{collection}_{uuid.uuid4().hex[:12]}"
    payload = body.model_dump(exclude_none=True)
    doc = {
        **payload,
        "id": item_id,
        "status": body.status or "published",
        "createdAt": _now(),
        "createdBy": ctx["admin"].get("id") or ctx["admin"].get("uid"),
    }
    await set_doc(real, item_id, doc)
    await log_admin_action(
        ctx["admin"], "content", f"content.{collection}.create", item_id, None, doc,
        ctx["reason"], ctx["ip"],
    )
    return {"success": True, "collection": collection, "item": doc}


@router.put("/content/{collection}/{item_id}")
async def update_content(
    collection: str,
    item_id: str,
    body: ContentItemIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Update a content item's details."""
    real = _resolve_collection(collection)
    doc = await get_doc(real, item_id)
    if doc is None:
        _error(404, "NOT_FOUND", f"{collection} item not found")
    previous = dict(doc)
    patch = body.model_dump(exclude_none=True)
    patch.pop("id", None)
    doc.update(patch)
    doc["updatedAt"] = _now()
    await set_doc(real, item_id, doc)
    await log_admin_action(
        ctx["admin"], "content", f"content.{collection}.update", item_id, previous, doc,
        ctx["reason"], ctx["ip"],
    )
    return {"success": True, "collection": collection, "item": doc}


@router.delete("/content/{collection}/{item_id}")
async def delete_content(
    collection: str,
    item_id: str,
    ctx: dict = Depends(admin_mutation_context),
):
    """Remove a content item."""
    real = _resolve_collection(collection)
    doc = await get_doc(real, item_id)
    if doc is None:
        _error(404, "NOT_FOUND", f"{collection} item not found")
    await delete_doc(real, item_id)
    await log_admin_action(
        ctx["admin"], "content", f"content.{collection}.delete", item_id, doc, None,
        ctx["reason"], ctx["ip"],
    )
    return {"success": True, "collection": collection, "id": item_id}


@router.get("/workshops/{workshop_id}/roster")
async def workshop_roster(
    workshop_id: str,
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Enrolled farmers for a workshop, resolved against user docs.

    Enrollment docs live in the per-user `users/{uid}/workshop_enrollments`
    subcollection (written by routers/gyan.py); there is no top-level
    enrollment collection, so users are scanned and each subcollection is
    queried for the workshop id.
    """
    workshop = await get_doc("workshops", workshop_id)
    if workshop is None:
        _error(404, "WORKSHOP_NOT_FOUND", "workshop not found")

    users = await query("users", [], limit=1000)

    async def _enrollments(u: dict):
        uid = u.get("id")
        if not uid:
            return []
        return await query(
            f"users/{uid}/workshop_enrollments",
            [("workshopId", "==", workshop_id)],
            limit=20,
        )

    rows = []
    for u, enrollments in zip(
        users, await asyncio.gather(*[_enrollments(u) for u in users])
    ):
        for enrollment in enrollments:
            rows.append(
                {
                    **enrollment,
                    "userId": u.get("id"),
                    "userName": u.get("name", ""),
                    "userPhone": u.get("phone", ""),
                }
            )
    rows.sort(key=lambda r: r.get("enrolledAt") or r.get("createdAt") or "", reverse=True)
    return {**_paginate(rows, page, pageSize), "workshop": workshop}
