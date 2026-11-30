"""Superadmin moderation desk for ratings & reviews (Common Feature 05.14).

Global list with reviewer/reviewee enrichment (flagged-first), plus restore
and clear-flag actions. Soft-remove lives at DELETE /v1/admin/ratings/{id}
(admin_sop_economy) and is reused as-is. All mutations Rule-8 audited.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin
from app.services.audit import log_admin_action
from app.services.admin_auth import admin_mutation_context

router = APIRouter(prefix="/admin/ratings", tags=["admin-ratings"])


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


@router.get("")
async def list_ratings_admin(
    stars: int = Query(0, ge=0, le=5),
    flagged: str = "",
    status: str = "",
    search: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("ratings", limit=2000)
    if stars:
        docs = [d for d in docs if int(d.get("stars") or 0) == stars]
    if flagged in ("true", "1"):
        docs = [d for d in docs if d.get("flagged")]
    elif flagged in ("false", "0"):
        docs = [d for d in docs if not d.get("flagged")]
    if status:
        docs = [d for d in docs if d.get("status", "active") == status]
    if search:
        needle = search.lower()
        docs = [d for d in docs if needle in str(d.get("comment", "")).lower()]
    cache: dict[str, dict] = {}
    for d in docs:
        for key in ("raterId", "providerId"):
            uid = d.get(key) or ""
            if uid and uid not in cache:
                u = await get_doc("users", uid)
                cache[uid] = {"name": (u or {}).get("name", ""),
                              "persona": (u or {}).get("activeProfile") or (u or {}).get("primaryProfile") or ""}
            d[key.replace("Id", "Name")] = (cache.get(uid) or {}).get("name", "")
            d[key.replace("Id", "Persona")] = (cache.get(uid) or {}).get("persona", "")
    # Flagged-first, then newest (stable sort keeps the date order within groups).
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    docs.sort(key=lambda d: not bool(d.get("flagged")))
    return _page(docs, page, pageSize)


@router.post("/{rating_id}/restore")
async def restore_rating_admin(
    rating_id: str,
    ctx: dict = Depends(admin_mutation_context),
):
    """Restore a soft-removed review (reappears in the app; aggregate recomputed)."""
    rating = await get_doc("ratings", rating_id)
    if rating is None:
        _error(404, "NOT_FOUND", "rating not found")
    if rating.get("status") != "removed":
        _error(409, "NOT_REMOVED", "rating is not removed")
    previous = {"status": "removed"}
    rating["status"] = "active"
    rating["restoredBy"] = _admin_uid(ctx["admin"])
    rating["restoredAt"] = _now()
    rating["restoreReason"] = ctx["reason"]
    await set_doc("ratings", rating_id, rating)
    provider_id = rating.get("providerId")
    if provider_id:
        remaining = await query("ratings", [("providerId", "==", provider_id)], limit=1000)
        active = [r for r in remaining if r.get("status") != "removed"]
        count = len(active)
        avg = round(sum(int(r.get("stars") or 0) for r in active) / count, 2) if count else None
        await set_doc("ratings", f"aggregate_{provider_id}", {
            "id": f"aggregate_{provider_id}", "providerId": provider_id,
            "ratingCount": count, "ratingAvg": avg, "updatedAt": _now(),
        })
    await log_admin_action(ctx["admin"], "ratings", "rating.restore", rating_id,
                           previous, {"status": "active"}, ctx["reason"], ctx["ip"])
    return {"success": True, "rating": rating}


class ClearFlagIn(BaseModel):
    note: str = Field(..., min_length=3)


@router.post("/{rating_id}/clear-flag")
async def clear_rating_flag_admin(
    rating_id: str,
    body: ClearFlagIn,
    ctx: dict = Depends(admin_action("rating_clear_flag")),
):
    rating = await get_doc("ratings", rating_id)
    if rating is None:
        _error(404, "NOT_FOUND", "rating not found")
    previous = {"flagged": rating.get("flagged")}
    rating["flagged"] = False
    rating["flagCleared"] = {"note": body.note, "by": _admin_uid(ctx), "at": _now()}
    await set_doc("ratings", rating_id, rating)
    return {"success": True, "rating": rating}
