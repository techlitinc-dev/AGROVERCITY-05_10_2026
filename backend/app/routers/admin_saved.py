"""Superadmin read-only view of saved items (Common Feature 05.15).

Merged interest-graph rows from both upstream stores: wishlists (product IDs
per user) and saved_courses (userId/courseId). Item refs are resolved to
names/prices so the table shows what the user actually saved. Strictly read —
the doc mandates zero mutation controls.
"""

from fastapi import APIRouter, Depends, Query, HTTPException

from app.core.db import get_doc, query
from app.core.deps import get_current_superadmin

router = APIRouter(prefix="/admin/saved", tags=["admin-saved"])


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


async def _user_brief(uid: str) -> dict:
    user = await get_doc("users", uid) if uid else None
    return {
        "name": (user or {}).get("name", ""),
        "persona": (user or {}).get("activeProfile") or (user or {}).get("primaryProfile") or "",
    }


@router.get("/items")
async def list_saved_items(
    item_type: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    rows = []
    # Source 1: wishlists → product items.
    for w in await query("wishlists", limit=2000):
        uid = w.get("id", "")
        saved_at = w.get("updatedAt") or w.get("createdAt") or ""
        for product_id in w.get("items") or []:
            product = await get_doc("products", str(product_id)) or {}
            rows.append({
                "id": f"{uid}:{product_id}",
                "userId": uid,
                "itemType": "product",
                "itemRef": str(product_id),
                "itemName": product.get("title") or product.get("name") or str(product_id),
                "itemDetail": f"₹{product.get('discountedPrice') or product.get('price') or product.get('mrp') or 0}",
                "collection": "wishlist",
                "savedAt": saved_at,
            })
    # Source 2: saved_courses.
    for s in await query("saved_courses", limit=2000):
        uid = s.get("userId", "")
        course = await get_doc("courses", str(s.get("courseId") or "")) or {}
        rows.append({
            "id": s.get("id", f"{uid}:{s.get('courseId')}"),
            "userId": uid,
            "itemType": "course",
            "itemRef": str(s.get("courseId") or ""),
            "itemName": course.get("title") or str(s.get("courseId") or ""),
            "itemDetail": course.get("category") or "",
            "collection": "saved courses",
            "savedAt": s.get("createdAt") or "",
        })
    cache: dict[str, dict] = {}
    for r in rows:
        uid = r.get("userId", "")
        if uid and uid not in cache:
            cache[uid] = await _user_brief(uid)
        r["userName"] = cache.get(uid, {}).get("name", "")
        r["userPersona"] = cache.get(uid, {}).get("persona", "")
    if item_type:
        rows = [r for r in rows if r.get("itemType") == item_type]
    rows.sort(key=lambda r: r.get("savedAt", ""), reverse=True)
    return _page(rows, page, pageSize)
