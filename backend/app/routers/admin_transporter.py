"""Superadmin operations for the Transporter persona (Module 04.08).

Adds the missing admin surface: vehicles (add/edit/suspend), drivers (team
driver accounts — edit/remove), the load board (list + moderation), and the
trip P&L aggregation (bookings joined with their expense subcollections).

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory, every
action recorded in the upstream audit_logs collection.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/transport", tags=["admin-transporter"])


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


# ------------------------------------------------------------------- vehicles

@router.get("/vehicles")
async def list_vehicles_admin(
    status: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("vehicles", limit=2000)
    if status == "verified":
        docs = [d for d in docs if d.get("docStatus") == "verified"]
    elif status == "pending":
        docs = [d for d in docs if d.get("docStatus") not in ("verified", "suspended", "rejected")]
    elif status:
        docs = [d for d in docs if d.get("docStatus") == status]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class VehicleAdminIn(BaseModel):
    ownerId: str = ""
    vehicleNo: str = Field(..., min_length=3)
    type: str = ""
    capacityTonnes: Optional[float] = None
    active: bool = True
    docStatus: str = "pending"


@router.post("/vehicles", status_code=201)
async def create_vehicle_admin(body: VehicleAdminIn, admin: dict = Depends(admin_action("transport_vehicle_create"))):
    doc_id = f"veh_{uuid.uuid4().hex[:12]}"
    doc = body.model_dump()
    doc.update({"id": doc_id, "createdBy": "admin", "adminId": _admin_uid(admin),
                "createdAt": _now(), "updatedAt": _now()})
    await set_doc("vehicles", doc_id, doc)
    return doc


@router.put("/vehicles/{vehicle_id}")
async def update_vehicle_admin(vehicle_id: str, body: VehicleAdminIn, admin: dict = Depends(admin_action("transport_vehicle_update"))):
    existing = await get_doc("vehicles", vehicle_id)
    if existing is None:
        _error(404, "NOT_FOUND", "vehicle not found")
    doc = {**existing, **body.model_dump(), "id": vehicle_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("vehicles", vehicle_id, doc)
    return doc


class VehicleModerationIn(BaseModel):
    reason: str = ""


@router.post("/vehicles/{vehicle_id}/suspend")
async def suspend_vehicle_admin(vehicle_id: str, body: VehicleModerationIn, admin: dict = Depends(admin_action("transport_vehicle_suspend"))):
    existing = await get_doc("vehicles", vehicle_id)
    if existing is None:
        _error(404, "NOT_FOUND", "vehicle not found")
    doc = {**existing, "id": vehicle_id, "docStatus": "suspended", "suspensionReason": body.reason,
           "active": False, "updatedAt": _now(),
           "adminReview": {"decision": "suspended", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("vehicles", vehicle_id, doc)
    return doc


@router.delete("/vehicles/{vehicle_id}", status_code=204)
async def delete_vehicle_admin(vehicle_id: str, admin: dict = Depends(admin_action("transport_vehicle_delete"))):
    if await get_doc("vehicles", vehicle_id) is None:
        _error(404, "NOT_FOUND", "vehicle not found")
    await delete_doc("vehicles", vehicle_id)


# ------------------------------------------------------------------- drivers

@router.get("/drivers")
async def list_drivers_admin(
    status: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    users = await query("users", limit=2000)
    drivers = [u for u in users if "driver" in str(u.get("activeProfile") or u.get("primaryProfile") or "").lower()
               or "driver" in str(u.get("profiles") or "").lower()]
    if status:
        drivers = [d for d in drivers if status.lower() in str(d.get("status", "active")).lower()]
    drivers.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(drivers, page, pageSize)


class DriverEditIn(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    status: Optional[str] = None
    licenceNo: Optional[str] = None
    notes: Optional[str] = None


@router.put("/drivers/{driver_id}")
async def update_driver_admin(driver_id: str, body: DriverEditIn, admin: dict = Depends(admin_action("transport_driver_update"))):
    existing = await get_doc("users", driver_id)
    if existing is None:
        _error(404, "NOT_FOUND", "driver not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    doc = {**existing, **changes, "id": driver_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("users", driver_id, doc)
    return doc


@router.delete("/drivers/{driver_id}", status_code=204)
async def delete_driver_admin(driver_id: str, admin: dict = Depends(admin_action("transport_driver_delete"))):
    existing = await get_doc("users", driver_id)
    if existing is None or "driver" not in str(existing.get("primaryProfile") or existing.get("activeProfile") or "").lower():
        _error(404, "NOT_FOUND", "driver not found")
    await delete_doc("users", driver_id)


# ------------------------------------------------------------------ load board

@router.get("/load-board")
async def list_loads_admin(
    status: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("transport_loads", limit=2000)
    if status:
        docs = [d for d in docs if d.get("status") == status]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class LoadStatusIn(BaseModel):
    status: str = Field(..., description="open | matched | fulfilled | expired | suspended")
    reason: str = ""


@router.post("/load-board/{load_id}/status")
async def moderate_load_admin(load_id: str, body: LoadStatusIn, admin: dict = Depends(admin_action("transport_load_status"))):
    if body.status not in ("open", "matched", "fulfilled", "expired", "suspended"):
        _error(422, "BAD_STATUS", "invalid status")
    existing = await get_doc("transport_loads", load_id)
    if existing is None:
        _error(404, "NOT_FOUND", "load not found")
    doc = {**existing, "id": load_id, "status": body.status, "updatedAt": _now(),
           "adminReview": {"decision": body.status, "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("transport_loads", load_id, doc)
    return doc


# -------------------------------------------------------------------- trip P&L

@router.get("/trip-pnl")
async def trip_pnl_admin(request_status: str = "", page: int = 1, pageSize: int = 50,
                         admin: dict = Depends(get_current_superadmin)):
    """Bookings joined with per-trip expense totals (diesel/tolls/driver/misc)."""
    bookings = await query("transport_bookings", limit=2000)
    if request_status:
        bookings = [b for b in bookings if b.get("status") == request_status]
    bookings.sort(key=lambda b: b.get("createdAt", ""), reverse=True)
    rows = []
    for b in bookings[:200]:
        expenses = await query(f"transport_bookings/{b.get('id')}/expenses", [], limit=200)
        totals: dict[str, float] = {}
        for e in expenses:
            kind = str(e.get("category") or e.get("type") or "misc").lower()
            totals[kind] = totals.get(kind, 0.0) + float(e.get("amountRupees") or e.get("amount") or 0)
        expense_total = round(sum(totals.values()), 2)
        freight = float(b.get("fare") or 0)
        rows.append({
            **b,
            "expenseTotals": totals,
            "expenseTotalRupees": expense_total,
            "profitRupees": round(freight - expense_total, 2),
            "marginPct": round((freight - expense_total) / freight * 100, 1) if freight else None,
        })
    return _page(rows, page, pageSize)
