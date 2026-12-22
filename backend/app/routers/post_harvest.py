import asyncio
import hashlib
import hmac
from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile

from app.core.config import settings
from app.core.db import get_doc, query, set_doc
from app.core.deps import current_user_id
from app.data.cold_storage_seed import seed_cold_storage
from app.models.cold_storage import (
    ColdStorageApplyIn,
    ColdStorageBookIn,
    ReleaseRequestIn,
)
from app.routers.users import require_role
from app.services import grading_model, storage
from app.services.fcm import send_fcm_to_user
from app.services.grading_model import get_grading_adapter
from app.services.tasks import emit_task
from app.services.tokens import decode_token
from app.services.users import get_user

router = APIRouter(prefix="/post-harvest", tags=["post-harvest"])

MAX_GRADE_IMAGES = 3
GRADING_HUMAN_THRESHOLD = 0.7
FARMER_ROLES = {"farmer", "farmLandlord", "seller", "transport", "transporter", "admin"}


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


def _require_user(*roles: str):
    async def dep(uid: str = Depends(current_user_id)) -> dict:
        user = await get_user(uid)
        if user is None:
            _error(404, "NOT_FOUND", "user not found")
        require_role(user, *roles)
        return user

    return dep


@router.get("/cold-storage")
async def list_cold_storage(
    lat: float | None = None,
    lng: float | None = None,
    user: dict = Depends(_require_user("farmer", "transport", "seller")),
):
    await seed_cold_storage()
    facilities = await query("cold_storage", [], limit=100)
    items = [_shape_facility(f) for f in facilities]
    items.sort(key=lambda i: i["distanceKm"])
    return {"data": items, "page": 1, "pageSize": 20, "total": len(items)}


@router.get("/cold-storage/{facility_id}")
async def get_cold_storage_detail(
    facility_id: str,
    user: dict = Depends(_require_user("farmer", "transport", "seller")),
):
    await seed_cold_storage()
    facility = await get_doc("cold_storage", facility_id)
    if facility is None:
        _error(404, "STORAGE_NOT_FOUND", "कोल्ड स्टोरेज नहीं मिला")
    return _shape_facility(facility)


@router.post("/cold-storage/{facility_id}/book", status_code=201)
async def book_cold_storage(
    facility_id: str,
    body: ColdStorageBookIn,
    user: dict = Depends(_require_user("farmer")),
):
    if date.fromisoformat(body.fromDate) < date.today():
        _error(422, "PAST_DATE", "आरंभ तिथि भूतकाल में नहीं हो सकती")
    await seed_cold_storage()
    facility = await _reserve_capacity(facility_id, body.quantityQuintals)

    rate = facility.get("ratePerQuintalMonth", 12.0)
    now_iso = datetime.now(timezone.utc).isoformat()
    booking = {
        "id": uuid4().hex,
        "facilityId": facility_id,
        "facilityName": facility["name"],
        "farmerUid": user["id"],
        "farmerName": user.get("name") or user.get("vernacularName") or "किसान",
        "farmerPhone": user.get("phone") or "",
        "cropName": "General Produce",
        "quantityQuintals": body.quantityQuintals,
        "fromDate": body.fromDate,
        "months": body.months,
        "packagingType": "Jute Bags",
        "bagsCount": int(body.quantityQuintals * 2),
        "ratePerQuintalMonth": rate,
        "estimatedMonthlyRent": round(body.quantityQuintals * rate, 2),
        "totalEstimatedRent": round(body.quantityQuintals * body.months * rate, 2),
        "status": "booked",
        "bookedAt": now_iso,
        "timeline": [
            {
                "status": "booked",
                "title": "आरक्षण दर्ज (Booking Requested)",
                "description": f"{body.quantityQuintals} क्विंटल क्षमता आरक्षित की गई",
                "timestamp": now_iso,
            }
        ],
    }
    # Write to both top-level collection and user subcollection
    await set_doc("cold_storage_bookings", booking["id"], booking)
    await set_doc(f"users/{user['id']}/cold_storage_bookings", booking["id"], booking)
    return booking


@router.post("/cold-storage/{facility_id}/apply", status_code=201)
async def apply_cold_storage(
    facility_id: str,
    body: ColdStorageApplyIn,
    user: dict = Depends(_require_user("farmer", "seller", "farmLandlord")),
):
    if date.fromisoformat(body.fromDate) < date.today():
        _error(422, "PAST_DATE", "आरंभ तिथि भूतकाल में नहीं हो सकती")
    await seed_cold_storage()
    facility = await _reserve_capacity(facility_id, body.quantityQuintals)

    rate = facility.get("ratePerQuintalMonth", 12.0)
    now_iso = datetime.now(timezone.utc).isoformat()
    booking = {
        "id": uuid4().hex,
        "facilityId": facility_id,
        "facilityName": facility["name"],
        "farmerUid": user["id"],
        "farmerName": user.get("name") or user.get("vernacularName") or "किसान",
        "farmerPhone": user.get("phone") or "",
        "cropName": body.cropName,
        "variety": body.variety,
        "quantityQuintals": body.quantityQuintals,
        "fromDate": body.fromDate,
        "months": body.months,
        "packagingType": body.packagingType,
        "bagsCount": body.bagsCount or int(body.quantityQuintals * 2),
        "notes": body.notes,
        "estimatedValueRupees": body.estimatedValueRupees,
        "requestedChamberType": body.requestedChamberType,
        "ratePerQuintalMonth": rate,
        "estimatedMonthlyRent": round(body.quantityQuintals * rate, 2),
        "totalEstimatedRent": round(body.quantityQuintals * body.months * rate, 2),
        "status": "pending",
        "bookedAt": now_iso,
        "timeline": [
            {
                "status": "pending",
                "title": "भंडारण आवेदन प्रस्तुत (Application Submitted)",
                "description": f"{body.quantityQuintals} क्विंटल {body.cropName} के लिए आवेदन भेजा गया।",
                "timestamp": now_iso,
            }
        ],
    }
    await set_doc("cold_storage_bookings", booking["id"], booking)
    await set_doc(f"users/{user['id']}/cold_storage_bookings", booking["id"], booking)
    return booking


@router.get("/bookings/{booking_id}")
async def get_booking_detail(
    booking_id: str,
    user: dict = Depends(_require_user("farmer", "transport", "seller")),
):
    booking = await get_doc("cold_storage_bookings", booking_id)
    if booking is None:
        booking = await get_doc(f"users/{user['id']}/cold_storage_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "बुकिंग नहीं मिली")
    return booking


@router.post("/bookings/{booking_id}/request-release")
async def request_booking_release(
    booking_id: str,
    body: ReleaseRequestIn,
    user: dict = Depends(_require_user("farmer", "seller")),
):
    booking = await get_doc("cold_storage_bookings", booking_id)
    if booking is None:
        booking = await get_doc(f"users/{user['id']}/cold_storage_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "बुकिंग नहीं मिली")

    current_qty = booking.get("inwardNetQuintals") or booking["quantityQuintals"]
    released_qty = booking.get("outwardReleasedQuintals", 0.0)
    available_to_release = current_qty - released_qty
    if body.requestedQuintals > available_to_release:
        _error(400, "EXCEEDS_STORED_QUANTITY", f"अधिकतम निकासी उपलब्ध: {available_to_release} क्विंटल")

    now_iso = datetime.now(timezone.utc).isoformat()
    booking["status"] = "release_requested"
    booking["releaseRequest"] = {
        "requestedQuintals": body.requestedQuintals,
        "pickupDate": body.pickupDate,
        "vehicleNumber": body.vehicleNumber,
        "notes": body.notes,
        "requestedAt": now_iso,
    }
    timeline = booking.get("timeline", [])
    timeline.append({
        "status": "release_requested",
        "title": "उपज निकासी अनुरोध (Release Requested)",
        "description": f"{body.requestedQuintals} क्विंटल उपज निकासी हेतु अनुरोध भेजा गया (तिथि: {body.pickupDate})",
        "timestamp": now_iso,
    })
    booking["timeline"] = timeline

    await set_doc("cold_storage_bookings", booking_id, booking)
    farmer_uid = booking.get("farmerUid") or user["id"]
    await set_doc(f"users/{farmer_uid}/cold_storage_bookings", booking_id, booking)
    return booking


@router.get("/receipts")
async def list_my_receipts(
    user: dict = Depends(_require_user("farmer", "seller")),
):
    """The caller's own warehouse receipts (e-NWR) — vault feed (WS-06 §7.14).

    Scoped to the farmer's own bookings subcollection; the depositor is the only
    reader here (the single-receipt endpoint additionally serves the provider).
    """
    bookings = await query(f"users/{user['id']}/cold_storage_bookings", [], limit=500)
    receipts = []
    for booking in bookings:
        number = booking.get("receiptNumber")
        if not number:
            continue
        receipt = await get_doc("warehouse_receipts", number)
        if receipt is not None:
            receipts.append(receipt)
    receipts.sort(key=lambda r: r.get("issueDate") or "", reverse=True)
    return {"data": receipts, "page": 1, "pageSize": 50, "total": len(receipts)}


@router.get("/receipts/{receipt_number}")
async def get_warehouse_receipt(
    receipt_number: str,
    user: dict = Depends(_require_user("farmer", "seller")),
):
    receipt = await get_doc("warehouse_receipts", receipt_number)
    if receipt is None:
        _error(404, "RECEIPT_NOT_FOUND", "गोदाम रसीद (e-NWR) नहीं मिली")
    # Owner-only: the depositor (booking.farmerUid) and the receipt's facility
    # provider (facility.ownerUid). Anyone else gets the same 404 so the
    # endpoint never leaks that a receipt number exists (WS-05 task 5.16).
    booking = await get_doc("cold_storage_bookings", receipt.get("bookingId") or "")
    facility = await get_doc("cold_storage", receipt.get("facilityId") or "")
    owner_uid = (booking or {}).get("farmerUid")
    provider_uid = (facility or {}).get("ownerUid")
    if user["id"] != owner_uid and user["id"] != provider_uid:
        _error(404, "RECEIPT_NOT_FOUND", "गोदाम रसीद (e-NWR) नहीं मिली")
    return receipt


# ==============================================================================
# Verifiable e-NWR certificate (P1-29) — one endpoint, two access modes
# ==============================================================================
# Receipts issued before this endpoint exist have no stored hash, so the
# certificate hash is recomputed on read: HMAC-SHA256 (key = settings.jwt_secret)
# over the pipe-joined immutable issuance fields below in this fixed order.
# `status` is deliberately NOT hashed — cancel/redeem transitions change
# validity (see _CERTIFICATE_VOID_STATUSES) but never the document's hash.
_CERTIFICATE_HASH_FIELDS = (
    "receiptNumber",
    "bookingId",
    "facilityId",
    "facilityName",
    "wdraRegNo",
    "depositorName",
    "cropName",
    "variety",
    "netQuintals",
    "bagsCount",
    "qcGrade",
    "lotNumber",
    "valuationRupees",
    "issueDate",
)

# Terminal lifecycle states: a cancelled or redeemed e-NWR must never verify.
_CERTIFICATE_VOID_STATUSES = {"cancelled", "redeemed"}


def _certificate_hash(receipt: dict) -> str:
    canonical = "|".join(
        f"{field}={receipt.get(field)}" for field in _CERTIFICATE_HASH_FIELDS
    )
    return hmac.new(
        settings.jwt_secret.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()


async def _optional_uid(authorization: str | None = Header(None)) -> str | None:
    """Certificate auth: no Authorization header → public verify mode; a
    present-but-invalid token still 401s (decode_token raises)."""
    if not authorization:
        return None
    if not authorization.startswith("Bearer "):
        _error(401, "MISSING_TOKEN", "missing or malformed Authorization header")
    return decode_token(authorization[len("Bearer "):], "access")


@router.get("/receipts/{receipt_number}/certificate")
async def get_receipt_certificate(
    receipt_number: str,
    uid: str | None = Depends(_optional_uid),
):
    """P1-29 — the verifiable e-NWR document (loan-collateral proof for a
    pledgee bank), served in two modes by one endpoint:

    * PUBLIC (no auth): a redacted verify view {receiptNumber, commodity,
      status, issueDate, certificateHash, valid} so any pledgee can check
      authenticity without seeing the depositor's private details.
    * AUTHENTICATED owner farmer or issuing provider: the FULL certificate —
      every receipt field plus verification {certificateHash, issuedAt,
      verifyUrl}.

    Any other authenticated caller gets the same 404 as an unknown number so
    the endpoint never leaks a receipt's existence (mirrors the single-receipt
    endpoint above). Cancelled/redeemed receipts are unverifiable: valid:false
    in both modes.
    """
    receipt = await get_doc("warehouse_receipts", receipt_number)
    if receipt is None:
        _error(404, "RECEIPT_NOT_FOUND", "गोदाम रसीद (e-NWR) नहीं मिली")

    valid = (receipt.get("status") or "active") not in _CERTIFICATE_VOID_STATUSES
    certificate_hash = _certificate_hash(receipt)

    if uid is None:
        # Public verify mode — redacted, no depositor PII beyond the commodity.
        return {
            "receiptNumber": receipt.get("receiptNumber"),
            "commodity": receipt.get("cropName"),
            "status": receipt.get("status"),
            "issueDate": receipt.get("issueDate"),
            "certificateHash": certificate_hash,
            "valid": valid,
        }

    booking = await get_doc("cold_storage_bookings", receipt.get("bookingId") or "")
    facility = await get_doc("cold_storage", receipt.get("facilityId") or "")
    owner_uid = (booking or {}).get("farmerUid")
    provider_uid = (facility or {}).get("ownerUid")
    if uid != owner_uid and uid != provider_uid:
        _error(404, "RECEIPT_NOT_FOUND", "गोदाम रसीद (e-NWR) नहीं मिली")

    return {
        **receipt,
        "valid": valid,
        "verification": {
            "certificateHash": certificate_hash,
            "issuedAt": receipt.get("issueDate"),
            "verifyUrl": f"/v1/post-harvest/receipts/{receipt_number}/certificate",
        },
    }


def _price_band(recommended_paisa: int, mandi_modal_paisa: int | None) -> dict:
    """Recommended price band in integer paisa with an honest vs-mandi delta."""
    low = recommended_paisa - recommended_paisa * 10 // 100
    high = recommended_paisa + recommended_paisa * 10 // 100
    vs_mandi = None
    if mandi_modal_paisa:
        vs_mandi = round((recommended_paisa - mandi_modal_paisa) / mandi_modal_paisa * 100)
    return {
        "lowPaisa": low,
        "highPaisa": high,
        "recommendedPaisa": recommended_paisa,
        "mandiModalPaisa": mandi_modal_paisa,
        "vsMandiPct": vs_mandi,
    }


@router.post("/grade")
async def grade_produce(
    images: list[UploadFile] = File(...),
    crop: str | None = Form(None),
    quantityQuintals: float | None = Form(None),
    mandiModalPaisa: int | None = Form(None),
    user: dict = Depends(_require_user("farmer", "seller")),
):
    if len(images) > MAX_GRADE_IMAGES:
        _error(422, "TOO_MANY_IMAGES", "अधिकतम 3 फोटो स्वीकार्य हैं")
    first = None
    for image in images:
        data = await storage.validate_upload(image)
        storage.upload_user_file(
            user["id"], data, image.filename or "grade", image.content_type, prefix="grading"
        )
        if first is None:
            first = data

    # Vision grading runs ONLY through the gateway (rule 10); the deterministic
    # stub answers when the model is off/unavailable or its answer is invalid.
    assessment = await get_grading_adapter().scan(first or b"")
    confidence = float(assessment.get("confidence", 0.0))
    recommended_paisa = int(assessment.get("recommendedPrice", 0)) * 100

    # M10 gate: a low-confidence grade (or an explicit gate verdict) is routed to
    # the human-grader ops queue instead of being published as an AI grade. The
    # gate decide lives in services/grading_model (rule 10).
    gate = await grading_model.grading_gate(confidence, assessment.get("grade"))
    gate_answers = gate.answers or {}
    needs_human = confidence < GRADING_HUMAN_THRESHOLD or bool(gate_answers.get("needs_human"))

    scan_id = f"grade_{uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    await set_doc(
        "grading_scans",
        scan_id,
        {
            "scan_id": scan_id,
            "farmerId": user["id"],
            "crop": crop,
            "quantityQuintals": quantityQuintals,
            "assessment": assessment,
            "confidence": confidence,
            "needsHuman": needs_human,
            "createdAt": now_iso,
        },
    )

    demo = settings.ai_provider == "shim" or assessment.get("source") != "ai"
    result = {
        "grade": None if needs_human else assessment.get("grade"),
        "uniformityPercent": assessment.get("uniformityPercent"),
        "shelfLifeDays": assessment.get("shelfLifeDays"),
        "recommendedPrice": assessment.get("recommendedPrice"),
        "recommendedPricePaisa": recommended_paisa,
        "priceBandPaisa": _price_band(recommended_paisa, mandiModalPaisa),
        "confidence": confidence,
        "confidenceClass": gate_answers.get("confidence_class"),
        "source": assessment.get("source", "stub"),
        "decisionId": gate.decision_id,
        "automationLevel": "suggest",
        "demo": demo,
        "scanId": scan_id,
    }

    if needs_human:
        task_id = await emit_task(
            user_id=user["id"],
            persona="ops",
            module="post_harvest",
            kind="grading_human_review",
            title_en="Produce grading needs a human grader",
            title_hi="उपज ग्रेडिंग के लिए मानव ग्रेडर आवश्यक",
            subtitle=f"AI confidence {round(confidence * 100)}% — route to the ops grading queue",
            priority="today",
            deep_link="/dashboard/p/postHarvest",
            source_id=scan_id,
        )
        result.update({"needsHuman": True, "status": "pending_human", "taskId": task_id})
        return result

    result.update({"needsHuman": False, "status": "graded", "taskId": None})
    return result
