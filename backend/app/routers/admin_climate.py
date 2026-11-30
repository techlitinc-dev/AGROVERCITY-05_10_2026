"""Superadmin surface for climate/weather lookups (Common Feature 05.06).

Read surface over the `weather_lookups` log written by the /weather hook —
who consumed which weather data, with the exact viewed payload snapshot.
DELETE prunes log entries (the only sane mutation for a consumption log).
"""

from fastapi import APIRouter, Depends, Query, HTTPException

from app.core.db import delete_doc, get_doc, query
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/climate", tags=["admin-climate"])


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


@router.get("/lookups")
async def list_lookups(
    state: str = "",
    district: str = "",
    type: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("weather_lookups", limit=2000)
    if state:
        docs = [d for d in docs if state.lower() in str(d.get("state", "")).lower()]
    if district:
        docs = [d for d in docs if district.lower() in str(d.get("district", "")).lower()]
    if type:
        docs = [d for d in docs if d.get("dataType") == type]
    docs.sort(key=lambda d: d.get("at", ""), reverse=True)
    return _page(docs, page, pageSize)


@router.delete("/lookups/{lookup_id}", status_code=204)
async def delete_lookup(lookup_id: str, admin: dict = Depends(admin_action("climate_lookup_prune"))):
    if await get_doc("weather_lookups", lookup_id) is None:
        _error(404, "NOT_FOUND", "lookup not found")
    await delete_doc("weather_lookups", lookup_id)
