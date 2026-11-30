"""Superadmin green-impact ledger for tree plantations (Common Feature 05.16).

Global view of planted-tree records (species, counts, geotags, photos,
survival rate) plus the audited survival verification decision.

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/tree", tags=["admin-tree-plantations"])

SURVIVAL_STATUSES = ("verified", "failed")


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


@router.get("/plantations")
async def list_plantations_admin(
    species: str = "",
    status: str = "",
    geotagged: str = "",
    photos: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("tree_plantations", limit=2000)
    if species:
        docs = [d for d in docs if species.lower() in str(d.get("treeSpecies", "")).lower()]
    if status:
        docs = [d for d in docs if (d.get("survivalVerification") or {}).get("status", "pending") == status]
    if geotagged in ("true", "1"):
        docs = [d for d in docs if d.get("latitude") is not None and d.get("longitude") is not None]
    if photos in ("true", "1"):
        docs = [d for d in docs if d.get("photoUrl")]
    cache: dict[str, str] = {}
    for d in docs:
        uid = d.get("farmerId", "")
        if uid and uid not in cache:
            user = await get_doc("users", uid)
            cache[uid] = (user or {}).get("activeProfile") or (user or {}).get("primaryProfile") or ""
        d["userPersona"] = cache.get(uid, "")
        d["district"] = d.get("district") or d.get("parcelName") or ""
    docs.sort(key=lambda d: d.get("plantingDate") or d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class SurvivalVerifyIn(BaseModel):
    status: str = Field(..., description="verified | failed")
    remark: str = Field(..., min_length=3)


@router.post("/plantations/{plantation_id}/survival")
async def verify_survival_admin(
    plantation_id: str,
    body: SurvivalVerifyIn,
    admin: dict = Depends(admin_action("tree_survival_verify")),
):
    if body.status not in SURVIVAL_STATUSES:
        _error(422, "BAD_STATUS", "status must be verified | failed")
    plantation = await get_doc("tree_plantations", plantation_id)
    if plantation is None:
        _error(404, "NOT_FOUND", "plantation not found")
    doc = {**plantation, "survivalVerification": {
        "status": body.status, "remark": body.remark,
        "by": _admin_uid(admin), "at": _now(),
    }}
    await set_doc("tree_plantations", plantation_id, doc)
    return {"success": True, "plantation": doc}
