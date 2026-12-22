"""Superadmin surface for government schemes (Common Feature 05.09).

Schemes list with per-scheme application counts, a global view of user
scheme applications (collection group over users/{uid}/scheme_applications),
an audited status-update endpoint that notifies the applicant, and an
audited create endpoint for adding schemes to the global catalog (visible
to every persona in the app).

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory.
"""

import re

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import get_db, get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin
from app.services.notify import notify_user

router = APIRouter(prefix="/admin/schemes", tags=["admin-schemes"])

ALLOWED_STATUSES = ("submitted", "underReview", "approved", "rejected")


def _now() -> str:
    from datetime import datetime, timezone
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
async def list_schemes_admin(
    category: str = "",
    level: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("schemes", limit=2000)
    if category:
        docs = [d for d in docs if category.lower() in str(d.get("category", "")).lower()]
    if level:
        docs = [d for d in docs if level.lower() in str(d.get("level", "")).lower()]
    # Per-scheme application counts from the users/{uid}/scheme_applications group.
    counts: dict[str, int] = {}
    snaps = get_db().collection_group("scheme_applications").stream()
    async for snap in snaps:
        d = snap.to_dict() or {}
        key = str(d.get("schemeId") or d.get("applicationId") or "")
        if key:
            counts[key] = counts.get(key, 0) + 1
    for d in docs:
        d["applicationsCount"] = counts.get(str(d.get("id") or d.get("schemeId") or ""), 0)
    docs.sort(key=lambda d: d.get("name", ""))
    return _page(docs, page, pageSize)


@router.get("/applications")
async def list_scheme_applications(
    status: str = "",
    scheme: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    rows = []
    snaps = get_db().collection_group("scheme_applications").stream()
    async for snap in snaps:
        owner_uid = snap.reference.parent.parent.id
        d = snap.to_dict() or {}
        d["userId"] = owner_uid
        d.setdefault("id", d.get("applicationId", snap.id))
        rows.append(d)
    cache: dict[str, str] = {}
    for r in rows:
        uid = r.get("userId", "")
        if uid and uid not in cache:
            user = await get_doc("users", uid)
            cache[uid] = (user or {}).get("name", "")
        r["userName"] = cache.get(uid, "")
    if status:
        rows = [r for r in rows if r.get("status") == status]
    if scheme:
        rows = [r for r in rows if scheme.lower() in str(r.get("schemeId", "")).lower()
                or scheme.lower() in str(r.get("schemeName", "")).lower()]
    rows.sort(key=lambda r: r.get("submittedAt", ""), reverse=True)
    return _page(rows, page, pageSize)


class SchemeApplicationStatusIn(BaseModel):
    status: str = Field(..., description="submitted | underReview | approved | rejected")
    remark: str = Field(..., min_length=3)
@router.post("/applications/{user_id}/{application_id}/status")
async def update_application_status(
    user_id: str,
    application_id: str,
    body: SchemeApplicationStatusIn,
    admin: dict = Depends(admin_action("scheme_application_status")),
):
    if body.status not in ALLOWED_STATUSES:
        _error(422, "BAD_STATUS", f"status must be one of {list(ALLOWED_STATUSES)}")
    existing = await get_doc(f"users/{user_id}/scheme_applications", application_id)
    if existing is None:
        _error(404, "NOT_FOUND", "application not found")
    doc = {**existing, "status": body.status, "remark": body.remark,
           "lastUpdate": _now(),
           "adminReview": {"status": body.status, "remark": body.remark,
                           "by": _admin_uid(admin), "at": _now()}}
    await set_doc(f"users/{user_id}/scheme_applications", application_id, doc)
    await notify_user(
        user_id,
        type="scheme_application_update",
        title=f"Scheme application {body.status}",
        body=f"Your scheme application was marked {body.status}: {body.remark}",
        deepLink="/dashboard/schemes",
    )
    return {"success": True, "application": doc}


class SchemeCreateIn(BaseModel):
    name: str = Field(..., min_length=3, max_length=120)
    category: str = Field(..., min_length=2, max_length=60)
    description: str = Field("", max_length=2000)
    benefitAmount: str = Field("", max_length=120)
    documentsRequired: list[str] = Field(default_factory=list)
    nextDeadline: str = Field("", pattern=r"^$|^\d{4}-\d{2}-\d{2}$")
    portalUrl: str = Field("", max_length=300)
    status: str = Field("open", pattern="^(open|closed)$")
    level: str = Field("", pattern="^(|central|state)$")
    states: list[str] = Field(default_factory=list)
    maxLandAcres: float | None = Field(None, ge=0)
    requiresKcc: bool = False


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "scheme"


@router.post("", status_code=201)
async def create_scheme(
    body: SchemeCreateIn,
    admin: dict = Depends(admin_action("scheme_create")),
):
    name = body.name.strip()
    base = _slugify(name)
    scheme_id = base
    suffix = 2
    while await get_doc("schemes", scheme_id) is not None:
        scheme_id = f"{base}-{suffix}"
        suffix += 1

    eligibility_rules: dict = {}
    if body.states:
        eligibility_rules["states"] = [s.strip() for s in body.states if s.strip()]
    if body.maxLandAcres is not None:
        eligibility_rules["maxLandAcres"] = body.maxLandAcres
    if body.requiresKcc:
        eligibility_rules["requiresKcc"] = True

    now = _now()
    doc = {
        "id": scheme_id,
        "name": name,
        "category": body.category.strip(),
        "description": body.description.strip(),
        "benefitAmount": body.benefitAmount.strip(),
        "documentsRequired": [d.strip() for d in body.documentsRequired if d and d.strip()],
        "nextDeadline": body.nextDeadline,
        "portalUrl": body.portalUrl.strip(),
        "status": body.status,
        "level": body.level,
        "states": eligibility_rules.get("states", []),
        "eligibilityRules": eligibility_rules,
        "createdBy": _admin_uid(admin),
        "createdAt": now,
        "updatedAt": now,
    }
    await set_doc("schemes", scheme_id, doc)
    return {"success": True, "scheme": doc}
