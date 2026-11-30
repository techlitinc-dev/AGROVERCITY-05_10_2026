"""Superadmin operations for the Milk Vendor (Doodhwala) persona (Module 04.07).

Admin surface over the milk-vendor domain: clients (full management), rate
rules (full management), bills (list + audited cancel — billing amounts are
never fabricated from superadmin), payments (list + audited void), and
deliveries/punches (list + audited corrections/removal).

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

router = APIRouter(prefix="/admin/milk-vendor", tags=["admin-milk-vendor"])

PROFILES = "milk_vendor_profiles"
CLIENTS = "milk_clients"
RATES = "milk_rate_rules"
DELIVERIES = "milk_deliveries"
BILLS = "milk_bills"
PAYMENTS = "milk_payments"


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


# -------------------------------------------------------------------- clients

@router.get("/clients")
async def list_clients_admin(
    status: str = "",
    vendor: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(CLIENTS, limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("status", "")).lower()]
    if vendor:
        docs = [d for d in docs if vendor.lower() in str(d.get("vendorId", "")).lower()]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class ClientAdminIn(BaseModel):
    vendorId: str = ""
    name: str = Field(..., min_length=1)
    phone: str = ""
    dailyQtyLitres: Optional[float] = Field(None, gt=0)
    ratePaisaPerLitre: Optional[int] = Field(None, ge=0)
    shift: str = "morning"
    status: str = "active"
    startDate: str = ""


@router.post("/clients", status_code=201)
async def create_client_admin(body: ClientAdminIn, admin: dict = Depends(admin_action("milk_client_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({"id": doc_id, "createdBy": "admin", "adminId": _admin_uid(admin),
                "createdAt": _now(), "updatedAt": _now()})
    await set_doc(CLIENTS, doc_id, doc)
    return doc


@router.put("/clients/{client_id}")
async def update_client_admin(client_id: str, body: ClientAdminIn, admin: dict = Depends(admin_action("milk_client_update"))):
    existing = await get_doc(CLIENTS, client_id)
    if existing is None:
        _error(404, "NOT_FOUND", "client not found")
    doc = {**existing, **body.model_dump(), "id": client_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc(CLIENTS, client_id, doc)
    return doc


class ClientStatusIn(BaseModel):
    status: str = Field(..., description="active | paused | deactivated")
    reason: str = ""


@router.post("/clients/{client_id}/status")
async def set_client_status_admin(client_id: str, body: ClientStatusIn, admin: dict = Depends(admin_action("milk_client_status"))):
    if body.status not in ("active", "paused", "deactivated"):
        _error(422, "BAD_STATUS", "status must be active | paused | deactivated")
    existing = await get_doc(CLIENTS, client_id)
    if existing is None:
        _error(404, "NOT_FOUND", "client not found")
    doc = {**existing, "id": client_id, "status": body.status, "updatedAt": _now(),
           "adminReview": {"decision": body.status, "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc(CLIENTS, client_id, doc)
    return doc


@router.delete("/clients/{client_id}", status_code=204)
async def delete_client_admin(client_id: str, admin: dict = Depends(admin_action("milk_client_delete"))):
    if await get_doc(CLIENTS, client_id) is None:
        _error(404, "NOT_FOUND", "client not found")
    await delete_doc(CLIENTS, client_id)


# ---------------------------------------------------------------------- rates

@router.get("/rates")
async def list_rates_admin(
    vendor: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(RATES, limit=2000)
    if vendor:
        docs = [d for d in docs if vendor.lower() in str(d.get("vendorId", "")).lower()]
    docs.sort(key=lambda d: d.get("effectiveFrom", ""), reverse=True)
    return _page(docs, page, pageSize)


class RateAdminIn(BaseModel):
    vendorId: str = ""
    milkType: str = Field(..., description="buffalo | cow")
    fatPercent: Optional[float] = None
    snfPercent: Optional[float] = None
    ratePaisaPerLitre: int = Field(..., ge=0)
    effectiveFrom: str = ""


@router.post("/rates", status_code=201)
async def create_rate_admin(body: RateAdminIn, admin: dict = Depends(admin_action("milk_rate_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({"id": doc_id, "productId": body.milkType, "createdBy": "admin", "adminId": _admin_uid(admin),
                "createdAt": _now(), "updatedAt": _now()})
    await set_doc(RATES, doc_id, doc)
    return doc


@router.put("/rates/{rate_id}")
async def update_rate_admin(rate_id: str, body: RateAdminIn, admin: dict = Depends(admin_action("milk_rate_update"))):
    existing = await get_doc(RATES, rate_id)
    if existing is None:
        _error(404, "NOT_FOUND", "rate rule not found")
    doc = {**existing, **body.model_dump(), "productId": body.milkType, "id": rate_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc(RATES, rate_id, doc)
    return doc


@router.delete("/rates/{rate_id}", status_code=204)
async def delete_rate_admin(rate_id: str, admin: dict = Depends(admin_action("milk_rate_delete"))):
    if await get_doc(RATES, rate_id) is None:
        _error(404, "NOT_FOUND", "rate rule not found")
    await delete_doc(RATES, rate_id)


# ---------------------------------------------------------------------- bills

@router.get("/bills")
async def list_bills_admin(
    status: str = "",
    vendor: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(BILLS, limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("status", "")).lower()]
    if vendor:
        docs = [d for d in docs if vendor.lower() in str(d.get("vendorId", "")).lower()]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class BillCancelIn(BaseModel):
    reason: str = Field(..., min_length=3)


@router.post("/bills/{bill_id}/cancel")
async def cancel_bill_admin(bill_id: str, body: BillCancelIn, admin: dict = Depends(admin_action("milk_bill_cancel"))):
    existing = await get_doc(BILLS, bill_id)
    if existing is None:
        _error(404, "NOT_FOUND", "bill not found")
    doc = {**existing, "id": bill_id, "status": "cancelled", "cancelReason": body.reason, "updatedAt": _now(),
           "adminReview": {"decision": "cancelled", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc(BILLS, bill_id, doc)
    return doc


# ------------------------------------------------------------------- payments

@router.get("/payments")
async def list_payments_admin(
    vendor: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(PAYMENTS, limit=2000)
    if vendor:
        docs = [d for d in docs if vendor.lower() in str(d.get("vendorId", "")).lower()]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class PaymentVoidIn(BaseModel):
    reason: str = Field(..., min_length=3)


@router.post("/payments/{payment_id}/void")
async def void_payment_admin(payment_id: str, body: PaymentVoidIn, admin: dict = Depends(admin_action("milk_payment_void"))):
    existing = await get_doc(PAYMENTS, payment_id)
    if existing is None:
        _error(404, "NOT_FOUND", "payment not found")
    doc = {**existing, "id": payment_id, "status": "void", "voidReason": body.reason, "updatedAt": _now(),
           "adminReview": {"decision": "void", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc(PAYMENTS, payment_id, doc)
    return doc


# ----------------------------------------------------------------- deliveries

@router.get("/deliveries")
async def list_deliveries_admin(
    date: str = "",
    vendor: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(DELIVERIES, limit=2000)
    if date:
        docs = [d for d in docs if str(d.get("deliveryDate", "")) == date]
    if vendor:
        docs = [d for d in docs if vendor.lower() in str(d.get("vendorId", "")).lower()]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class DeliveryCorrectIn(BaseModel):
    quantityMilliLitres: Optional[int] = Field(None, ge=0)
    fatPercent: Optional[float] = None
    snfPercent: Optional[float] = None
    status: Optional[str] = None
    notes: str = ""


@router.put("/deliveries/{delivery_id}")
async def correct_delivery_admin(delivery_id: str, body: DeliveryCorrectIn, admin: dict = Depends(admin_action("milk_delivery_correct"))):
    existing = await get_doc(DELIVERIES, delivery_id)
    if existing is None:
        _error(404, "NOT_FOUND", "delivery not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None and k != "notes"}
    corrections = list(existing.get("corrections") or [])
    corrections.append({"by": _admin_uid(admin), "at": _now(), "changes": changes, "note": body.notes})
    doc = {**existing, **changes, "id": delivery_id, "corrections": corrections, "updatedAt": _now()}
    await set_doc(DELIVERIES, delivery_id, doc)
    return doc


@router.delete("/deliveries/{delivery_id}", status_code=204)
async def delete_delivery_admin(delivery_id: str, admin: dict = Depends(admin_action("milk_delivery_delete"))):
    if await get_doc(DELIVERIES, delivery_id) is None:
        _error(404, "NOT_FOUND", "delivery not found")
    await delete_doc(DELIVERIES, delivery_id)
