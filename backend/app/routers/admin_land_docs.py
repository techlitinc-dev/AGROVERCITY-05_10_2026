"""Superadmin surface for uploaded land-record (7/12) documents — Common Feature 05.12.

Merged view of land-typed documents from both upstream sources:
- DigiLocker pulls in `kyc_documents` (docType/name/issuer indicating land records)
- Listing attachments on `land_listings` (landDocuments + landDocumentsStatus)

Verify/reject writes the decision onto the underlying document, records the
verifier identity, and notifies the user on rejection (Rule 8 audited).
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.db import get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin
from app.services.notify import notify_user

router = APIRouter(prefix="/admin/land-records", tags=["admin-land-docs"])

LAND_DOC_HINTS = ("land", "7/12", "712", "satbara", "सातबारा", "record of rights")
VERIFICATION_STATUSES = ("verified", "rejected")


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


def _is_land_doc(doc: dict) -> bool:
    text = f"{doc.get('docType', '')} {doc.get('name', '')} {doc.get('issuer', '')}".lower()
    return any(hint in text for hint in LAND_DOC_HINTS)


@router.get("/documents")
async def list_land_documents(
    status: str = "",
    district: str = "",
    adminOnly: bool = False,
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    rows = []
    # Source 1: DigiLocker / uploaded KYC files of land type.
    for d in await query("kyc_documents", limit=2000):
        if not _is_land_doc(d):
            continue
        # The console view is admin-added records only: every record here
        # carries the `uploadedByAdmin` marker; user/DigiLocker uploads and
        # listing attachments stay visible in the per-user KYC surfaces.
        if adminOnly and not d.get("uploadedByAdmin"):
            continue
        verification = d.get("verification") or {}
        rows.append({
            "id": d.get("id"),
            "source": "kyc",
            "userId": d.get("userId", ""),
            "docNo": d.get("issuerId") or "",
            "docName": d.get("name") or d.get("docType") or "",
            "village": (d.get("extracted") or {}).get("address", "")[:60],
            "district": (d.get("extracted") or {}).get("district", ""),
            "areaAcres": (d.get("extracted") or {}).get("areaAcres"),
            "status": verification.get("status", "pending"),
            "verifier": verification.get("by", ""),
            "verifiedAt": verification.get("at", ""),
            "uploadedAt": d.get("pulledAt") or "",
            "images": [],
        })
    # Source 2: land-listing attachments (user-side uploads — never admin-added).
    if not adminOnly:
        for l in await query("land_listings", limit=2000):
            if not l.get("landDocuments"):
                continue
            rows.append({
                "id": l.get("id"),
                "source": "listing",
                "userId": l.get("landlordId", ""),
                "docNo": l.get("surveyNumber") or "",
                "docName": "7/12 (listing attachment)",
                "village": l.get("village", ""),
                "district": l.get("district", ""),
                "areaAcres": l.get("areaAcres"),
                "status": l.get("landDocumentsStatus") or "pending",
                "verifier": (l.get("landDocumentsReview") or {}).get("by", ""),
                "verifiedAt": (l.get("landDocumentsReview") or {}).get("at", ""),
                "uploadedAt": l.get("createdAt") or "",
                "images": l.get("landDocuments") or [],
            })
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
    if status:
        rows = [r for r in rows if r.get("status") == status]
    if district:
        rows = [r for r in rows if district.lower() in str(r.get("district", "")).lower()]
    rows.sort(key=lambda r: r.get("uploadedAt", ""), reverse=True)
    return _page(rows, page, pageSize)


class LandDocumentVerifyIn(BaseModel):
    status: str = Field(..., description="verified | rejected")
    remark: str = Field(..., min_length=3)


@router.post("/documents/{source}/{doc_id}/verify")
async def verify_land_document(
    source: str,
    doc_id: str,
    body: LandDocumentVerifyIn,
    admin: dict = Depends(admin_action("land_record_verify")),
):
    if source not in ("kyc", "listing"):
        _error(422, "BAD_SOURCE", "source must be kyc | listing")
    if body.status not in VERIFICATION_STATUSES:
        _error(422, "BAD_STATUS", "status must be verified | rejected")
    review = {"status": body.status, "remark": body.remark, "by": _admin_uid(admin), "at": _now()}
    if source == "kyc":
        doc = await get_doc("kyc_documents", doc_id)
        if doc is None:
            _error(404, "NOT_FOUND", "document not found")
        doc["verification"] = review
        await set_doc("kyc_documents", doc_id, doc)
        user_id = doc.get("userId", "")
    else:
        doc = await get_doc("land_listings", doc_id)
        if doc is None:
            _error(404, "NOT_FOUND", "listing not found")
        doc["landDocumentsStatus"] = body.status
        doc["landDocumentsReview"] = review
        await set_doc("land_listings", doc_id, doc)
        user_id = doc.get("landlordId", "")
    if body.status == "rejected" and user_id:
        await notify_user(
            user_id,
            type="land_record_rejected",
            title="Land record rejected / जमीन रिकॉर्ड अस्वीकृत",
            body=f"Your uploaded land record was rejected: {body.remark}",
            deepLink="/dashboard/land",
        )
    return {"success": True, "review": review}
