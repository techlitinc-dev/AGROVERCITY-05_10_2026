"""Superadmin read-only oversight of user diary entries (Common Feature 05.11).

Sensitive personal content: strictly read + export. Every access is audited
(gateway writes a page-view audit entry). Mutations deliberately do not exist —
moderation routes through user suspension.

Read endpoints use the superadmin dependency; there are intentionally no
admin_action endpoints in this file.
"""

from fastapi import APIRouter, Depends, Query, HTTPException

from app.core.db import get_db, get_doc
from app.core.deps import get_current_superadmin

router = APIRouter(prefix="/admin/diary", tags=["admin-diary"])


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


@router.get("/entries")
async def list_diary_entries(
    hasPhotos: str = "",
    user: str = "",
    search: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """Global diary view across users (collection group), with owner enrichment."""
    rows = []
    snaps = get_db().collection_group("diary_entries").stream()
    async for snap in snaps:
        owner_uid = snap.reference.parent.parent.id
        d = snap.to_dict() or {}
        d["userId"] = owner_uid
        d.setdefault("id", snap.id)
        rows.append(d)
    cache: dict[str, dict] = {}
    for r in rows:
        uid = r.get("userId", "")
        if uid and uid not in cache:
            u = await get_doc("users", uid)
            cache[uid] = {
                "name": (u or {}).get("name", ""),
                "persona": (u or {}).get("activeProfile") or (u or {}).get("primaryProfile") or "",
            }
        r["userName"] = cache.get(uid, {}).get("name", "")
        r["userPersona"] = cache.get(uid, {}).get("persona", "")
    if hasPhotos in ("true", "1"):
        rows = [r for r in rows if r.get("photos")]
    elif hasPhotos in ("false", "0"):
        rows = [r for r in rows if not r.get("photos")]
    if user:
        needle = user.lower()
        rows = [r for r in rows if needle in str(r.get("userName", "")).lower()
                or needle in str(r.get("userId", "")).lower()]
    if search:
        needle = search.lower()
        rows = [r for r in rows if needle in str(r.get("title", "")).lower()
                or needle in str(r.get("notes", "")).lower()]
    rows.sort(key=lambda r: r.get("date") or r.get("createdAt", ""), reverse=True)
    return _page(rows, page, pageSize)
