"""Superadmin operations for the Women Hub persona (Module 04.09).

Admin surface over the women-hub domain: home-enterprise income months,
kitchen-garden plans/crops, and the business khata (customers + typed
records — sale/payment — which back all three doc ledger tabs).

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

router = APIRouter(prefix="/admin/women-hub", tags=["admin-women-hub"])

HOME_ENTERPRISES = "home_enterprises"
HOME_ENTERPRISE_MONTHS = "home_enterprise_months"
GARDEN_PLANS = "garden_plans"
GARDEN_CROPS = "garden_crops"
CUSTOMERS = "women_business_customers"
GARDEN_STAGES = ("sowing", "sprout", "vegetative", "flowering", "harvest")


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


# ---------------------------------------------------------- home enterprise income

@router.get("/income")
async def list_income_admin(
    month: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query(HOME_ENTERPRISE_MONTHS, limit=2000)
    if month:
        docs = [d for d in docs if d.get("month") == month]
    enterprises = {e.get("id"): e for e in await query(HOME_ENTERPRISES, limit=1000)}
    for d in docs:
        ent = enterprises.get(d.get("lineId")) or {}
        d.setdefault("id", d.get("lineId", ""))
        d["enterpriseName"] = ent.get("name") or ent.get("category") or ""
        d["category"] = ent.get("category") or ""
        d["ownerUid"] = d.get("ownerUid") or ent.get("ownerUid", "")
    docs.sort(key=lambda d: d.get("updatedAt") or d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class IncomeEntryIn(BaseModel):
    ownerUid: str = ""
    enterpriseName: str = ""
    category: str = ""
    month: str = Field(..., description="YYYY-MM")
    revenuePaisa: int = Field(0, ge=0)
    costPaisa: int = Field(0, ge=0)
    note: str = ""


@router.post("/income", status_code=201)
async def create_income_admin(body: IncomeEntryIn, admin: dict = Depends(admin_action("women_income_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({
        "id": doc_id, "lineId": doc_id, "profitPaisa": body.revenuePaisa - body.costPaisa,
        "createdBy": "admin", "adminId": _admin_uid(admin),
        "createdAt": _now(), "updatedAt": _now(),
    })
    await set_doc(HOME_ENTERPRISE_MONTHS, doc_id, doc)
    return doc


@router.put("/income/{entry_id}")
async def update_income_admin(entry_id: str, body: IncomeEntryIn, admin: dict = Depends(admin_action("women_income_update"))):
    existing = await get_doc(HOME_ENTERPRISE_MONTHS, entry_id)
    if existing is None:
        _error(404, "NOT_FOUND", "income entry not found")
    doc = {**existing, **body.model_dump(), "profitPaisa": body.revenuePaisa - body.costPaisa,
           "id": entry_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc(HOME_ENTERPRISE_MONTHS, entry_id, doc)
    return doc


@router.delete("/income/{entry_id}", status_code=204)
async def delete_income_admin(entry_id: str, admin: dict = Depends(admin_action("women_income_delete"))):
    if await get_doc(HOME_ENTERPRISE_MONTHS, entry_id) is None:
        _error(404, "NOT_FOUND", "income entry not found")
    await delete_doc(HOME_ENTERPRISE_MONTHS, entry_id)


# ------------------------------------------------------------- kitchen gardens

@router.get("/gardens")
async def list_gardens_admin(
    stage: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    crops = await query(GARDEN_CROPS, limit=2000)
    if stage:
        crops = [c for c in crops if c.get("stage") == stage]
    plans = {p.get("id"): p for p in await query(GARDEN_PLANS, limit=1000)}
    for c in crops:
        plan = plans.get(c.get("planId")) or {}
        c.setdefault("id", c.get("cropId", ""))
        c["planCategory"] = plan.get("category", "")
        c["ownerUid"] = c.get("ownerUid") or plan.get("ownerUid", "")
    crops.sort(key=lambda c: c.get("sownOn") or c.get("createdAt", ""), reverse=True)
    return _page(crops, page, pageSize)


class GardenCropIn(BaseModel):
    ownerUid: str = ""
    planId: str = ""
    name: str = Field(..., min_length=1)
    planCategory: str = ""
    season: str = ""
    sownOn: str = ""
    areaSqFt: Optional[float] = None
    stage: str = "sowing"


@router.post("/gardens", status_code=201)
async def create_garden_admin(body: GardenCropIn, admin: dict = Depends(admin_action("women_garden_create"))):
    if body.stage not in GARDEN_STAGES:
        _error(422, "BAD_STAGE", f"stage must be one of {list(GARDEN_STAGES)}")
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({"id": doc_id, "createdBy": "admin", "adminId": _admin_uid(admin),
                "createdAt": _now(), "updatedAt": _now()})
    await set_doc(GARDEN_CROPS, doc_id, doc)
    return doc


@router.put("/gardens/{crop_id}")
async def update_garden_admin(crop_id: str, body: GardenCropIn, admin: dict = Depends(admin_action("women_garden_update"))):
    if body.stage not in GARDEN_STAGES:
        _error(422, "BAD_STAGE", f"stage must be one of {list(GARDEN_STAGES)}")
    existing = await get_doc(GARDEN_CROPS, crop_id)
    if existing is None:
        _error(404, "NOT_FOUND", "garden crop not found")
    doc = {**existing, **body.model_dump(), "id": crop_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc(GARDEN_CROPS, crop_id, doc)
    return doc


@router.delete("/gardens/{crop_id}", status_code=204)
async def delete_garden_admin(crop_id: str, admin: dict = Depends(admin_action("women_garden_delete"))):
    if await get_doc(GARDEN_CROPS, crop_id) is None:
        _error(404, "NOT_FOUND", "garden crop not found")
    await delete_doc(GARDEN_CROPS, crop_id)


# ------------------------------------------------------------------ khata ledger

@router.get("/ledgers")
async def list_ledgers_admin(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """Women-hub business khata: customers + typed records backing the three
    doc tabs (customer P&L, remaining payments, cash payments)."""
    customers = await query(CUSTOMERS, limit=2000)
    customers.sort(key=lambda c: c.get("updatedAt") or c.get("createdAt", ""), reverse=True)
    summaries = []
    records_all = []
    for c in customers:
        records = c.get("records") or []
        sales = sum(int(r.get("amountPaisa", 0)) for r in records if r.get("type", "sale") != "payment")
        cost = sum(int(r.get("costPaisa", 0)) for r in records if r.get("type", "sale") != "payment")
        paid = sum(int(r.get("amountPaisa", 0)) for r in records if r.get("type", "sale") == "payment")
        summaries.append({
            "id": c.get("id"),
            "customer": c.get("name") or c.get("customer") or "",
            "businessId": c.get("businessId", ""),
            "ownerUid": c.get("ownerUid", ""),
            "incomePaisa": sales,
            "expensePaisa": cost,
            "profitPaisa": sales - cost,
            "remainingPaisa": sales - paid,
            "records": len(records),
            "updatedAt": c.get("updatedAt", ""),
        })
        for r in records:
            records_all.append({
                "customer": c.get("name") or c.get("customer") or "",
                "businessId": c.get("businessId", ""),
                "customerId": c.get("id"),
                **r,
            })
    records_all.sort(key=lambda r: r.get("date") or r.get("createdAt", ""), reverse=True)
    return {
        **_page(summaries, page, pageSize),
        "tabsData": {
            "pnl": {"rows": summaries, "total": len(summaries)},
            "remaining": {"rows": sorted(summaries, key=lambda s: s["remainingPaisa"], reverse=True), "total": len(summaries)},
            "payments": {"rows": [r for r in records_all if r.get("type", "sale") == "payment"], "total": len(records_all)},
        },
    }


class LedgerCustomerIn(BaseModel):
    businessId: str = ""
    ownerUid: str = ""
    name: str = Field(..., min_length=1)


@router.post("/ledgers/customers", status_code=201)
async def create_ledger_customer_admin(body: LedgerCustomerIn, admin: dict = Depends(admin_action("women_ledger_customer_create"))):
    doc_id = str(uuid.uuid4())
    doc = {**body.model_dump(), "id": doc_id, "records": [],
           "createdBy": "admin", "adminId": _admin_uid(admin),
           "createdAt": _now(), "updatedAt": _now()}
    await set_doc(CUSTOMERS, doc_id, doc)
    return doc


class LedgerRecordIn(BaseModel):
    date: str = Field(..., description="YYYY-MM-DD")
    note: str = ""
    amountPaisa: int = Field(..., ge=0)
    type: str = Field("sale", description="sale | payment")
    costPaisa: int = Field(0, ge=0)


@router.post("/ledgers/customers/{customer_id}/records", status_code=201)
async def add_ledger_record_admin(customer_id: str, body: LedgerRecordIn,
                                  admin: dict = Depends(admin_action("women_ledger_record_add"))):
    existing = await get_doc(CUSTOMERS, customer_id)
    if existing is None:
        _error(404, "NOT_FOUND", "customer not found")
    if body.type not in ("sale", "payment"):
        _error(422, "BAD_TYPE", "type must be sale | payment")
    records = list(existing.get("records") or [])
    records.append({**body.model_dump(), "id": str(uuid.uuid4()),
                    "addedBy": "admin", "adminId": _admin_uid(admin), "createdAt": _now()})
    doc = {**existing, "records": records, "updatedAt": _now()}
    await set_doc(CUSTOMERS, customer_id, doc)
    return {"id": customer_id, "records": records}


@router.delete("/ledgers/customers/{customer_id}", status_code=204)
async def delete_ledger_customer_admin(customer_id: str, admin: dict = Depends(admin_action("women_ledger_customer_delete"))):
    if await get_doc(CUSTOMERS, customer_id) is None:
        _error(404, "NOT_FOUND", "customer not found")
    await delete_doc(CUSTOMERS, customer_id)


# ---------------------------------------------------------------------------
# G18 — businesses & enquiries directory (read-only)
#
# Explicit response-field allowlists: no owner credentials, no location
# coordinates, nothing beyond the documented administrative summary.
# ---------------------------------------------------------------------------

WOMEN_BUSINESSES = "women_businesses"
WOMEN_BUSINESS_PRODUCTS = "women_business_products"
WOMEN_BUSINESS_ENQUIRIES = "women_business_enquiries"

_BUSINESS_FIELDS = (
    "id", "name", "ownerUid", "ownerName", "category", "serviceArea",
    "location", "village", "district", "status", "ratingAvg", "ratingCount",
    "createdAt",
)
_ENQUIRY_FIELDS = (
    "id", "businessId", "fromUid", "fromName", "productName", "quantity",
    "message", "status", "response", "createdAt", "respondedAt",
)


def _business_row(doc: dict, enquiry_counts: dict, product_counts: dict) -> dict:
    row = {field: doc.get(field) for field in _BUSINESS_FIELDS}
    row["enquiryCount"] = enquiry_counts.get(doc.get("id"), 0)
    row["productCount"] = product_counts.get(doc.get("id"), 0)
    return row


def _enquiry_row(doc: dict, business_names: dict) -> dict:
    row = {field: doc.get(field) for field in _ENQUIRY_FIELDS}
    row["businessName"] = business_names.get(doc.get("businessId"), "")
    return row


@router.get("/businesses")
async def list_businesses_admin(
    q: str = "",
    status: str = "",
    category: str = "",
    district: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    admin: dict = Depends(get_current_superadmin),
):
    """All women-hub businesses with owner, category, location summary,
    status and enquiry/product counts. Read-only."""
    docs = await query(WOMEN_BUSINESSES, limit=2000)
    enquiry_counts: dict[str, int] = {}
    for e in await query(WOMEN_BUSINESS_ENQUIRIES, limit=5000):
        bid = e.get("businessId")
        if bid:
            enquiry_counts[bid] = enquiry_counts.get(bid, 0) + 1
    product_counts: dict[str, int] = {}
    for p in await query(WOMEN_BUSINESS_PRODUCTS, limit=5000):
        bid = p.get("businessId")
        if bid:
            product_counts[bid] = product_counts.get(bid, 0) + 1

    if status:
        docs = [d for d in docs if (d.get("status") or "") == status]
    if category:
        needle = category.strip().lower()
        docs = [d for d in docs if needle in (d.get("category") or "").lower()]
    if district:
        needle = district.strip().lower()
        docs = [d for d in docs if (d.get("district") or "").strip().lower() == needle]
    if q:
        needle = q.strip().lower()
        docs = [
            d for d in docs
            if any(
                needle in (d.get(field) or "").lower()
                for field in ("id", "name", "ownerName", "category", "serviceArea", "location", "village", "district")
            )
        ]
    docs.sort(key=lambda d: d.get("createdAt") or "", reverse=True)
    rows = [_business_row(d, enquiry_counts, product_counts) for d in docs]
    return _page(rows, page, pageSize)


@router.get("/businesses/{business_id}")
async def business_detail_admin(business_id: str, admin: dict = Depends(get_current_superadmin)):
    """Complete administrative summary of one business + its recent
    enquiries (allowlisted) — backs the superadmin detail drawer."""
    doc = await get_doc(WOMEN_BUSINESSES, business_id)
    if doc is None:
        _error(404, "NOT_FOUND", "business not found")
    enquiries = await query(WOMEN_BUSINESS_ENQUIRIES, [("businessId", "==", business_id)], limit=500)
    enquiries.sort(key=lambda e: e.get("createdAt") or "", reverse=True)
    products = await query(WOMEN_BUSINESS_PRODUCTS, [("businessId", "==", business_id)], limit=500)
    business = {field: doc.get(field) for field in _BUSINESS_FIELDS}
    business.update(
        {
            "description": doc.get("description", ""),
            "workingDays": doc.get("workingDays", ""),
            "workingTime": doc.get("workingTime", ""),
            "updatedAt": doc.get("updatedAt"),
            "productCount": len(products),
            "enquiryCount": len(enquiries),
            "pendingEnquiries": sum(1 for e in enquiries if (e.get("status") or "pending") == "pending"),
            "respondedEnquiries": sum(1 for e in enquiries if e.get("status") == "responded"),
        }
    )
    names = {business_id: doc.get("name") or ""}
    return {
        "business": business,
        "recentEnquiries": [_enquiry_row(e, names) for e in enquiries[:5]],
    }


@router.get("/enquiries")
async def list_enquiries_admin(
    q: str = "",
    status: str = "",
    businessId: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=100),
    admin: dict = Depends(get_current_superadmin),
):
    """All women-hub enquiries joined with the business name; filter by
    documented status (pending/responded) or business. Read-only."""
    docs = await query(WOMEN_BUSINESS_ENQUIRIES, limit=5000)
    businesses = {b.get("id"): b for b in await query(WOMEN_BUSINESSES, limit=2000)}
    names = {bid: (b or {}).get("name") or "" for bid, b in businesses.items()}

    if status:
        docs = [d for d in docs if (d.get("status") or "pending") == status]
    if businessId:
        docs = [d for d in docs if d.get("businessId") == businessId]
    if q:
        needle = q.strip().lower()
        docs = [
            d for d in docs
            if any(
                needle in (d.get(field) or "").lower()
                for field in ("id", "fromName", "productName", "message", "response")
            )
            or needle in names.get(d.get("businessId"), "").lower()
        ]
    docs.sort(key=lambda d: d.get("createdAt") or "", reverse=True)
    rows = [_enquiry_row(d, names) for d in docs]
    return _page(rows, page, pageSize)
