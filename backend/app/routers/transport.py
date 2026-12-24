import hashlib
import math
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_doc, query, set_doc
from app.core.deps import admin_action, current_user_id
from app.core.ratelimit import hit
from app.core.security import verify_mpin
from app.models.transport import (
    AcceptBookingRequest,
    AcceptLoadBidRequest,
    AssignDriverRequest,
    AvailabilityRequest,
    BookingStopsRequest,
    BreakdownRequest,
    CreateBookingRequest,
    FareEstimateOut,
    FareEstimateRequest,
    InstantBookingRequest,
    LoadBidRequest,
    LoadDeclineRequest,
    OpenLoadCreateRequest,
    OwnerVehicleRequest,
    OwnerVehicleUpdateRequest,
    RejectBookingRequest,
    StopPodRequest,
    TransportProfileUpdate,
    TripExpenseRequest,
    TripLocationUpdate,
    TripReportRequest,
    TripReportResolveRequest,
    UpdateBookingRequest,
    VehicleLocationRequest,
    VehicleTypeOut,
    WaitingEventRequest,
    WeighbridgeSlipRequest,
    FarmerRatingRequest,
    FavoriteToggleRequest,
    RebookRequest,
    LoadTemplateRequest,
    LoadTemplateRepeatRequest,
)
from app.routers.purchases import HANDOVER_OTP_MAX_ATTEMPTS, HANDOVER_OTP_VALID_MINUTES
from app.routers.users import require_role
from app.services import reports
from app.services.geo import ROAD_FACTOR, GeoProviderError, get_geo, resolve_distance_km
from app.services.pnl_engine import record_auto_entry
from app.services import transport_match
from app.services.billing import effective_plan, record_usage
from app.services.chat import ensure_transport_room
from app.services.notifications import send_fcm_to_user
from app.services.notify import notify_user
from app.services.rating_prompts import open_rating_prompt
from app.services.tasks import emit_task
from app.services.users import get_user

router = APIRouter(prefix="/transport", tags=["transport"])

# Vehicle rate card lives in the `vehicle_catalog` Firestore collection —
# seeded by scripts/seed_vehicle_catalog.py, editable by ops. Nothing here is
# hardcoded: empty catalog ⇒ empty fleet board (seed the collection first).
VEHICLE_CATALOG_COLLECTION = "vehicle_catalog"

# Surge multiplier hard cap (transporter-side earning lever; never applied farmer-side).
SURGE_MULTIPLIER_CAP = 1.5

# platform_config/transport_penalties — versioned, effective-dated; admin edits go
# through maker-checker (phase-07 console), the router only consumes.
TRANSPORT_PENALTIES_DEFAULTS = {
    "cancelWindowHours": 24,
    "strikesToSuspend": 3,
    # FT-8 farmer-side cancellation tiers (% of the agreed fare): cancelling an
    # accepted trip inside the 24 h window → 10%; inside the final 2 h → 25%.
    # Of the penalty, transporterCompensationPct is credited to the stranded
    # transporter; the remainder is platform revenue.
    "farmerCancelPenaltyPct": 10,
    "farmerLateCancelPenaltyPct": 25,
    "transporterCompensationPct": 50,
    "version": 1,
    "effectiveFrom": "2026-10-01T00:00:00+00:00",
}


async def _transport_penalties() -> dict:
    """Load the penalty config; a future-dated change is not yet effective."""
    doc = await get_doc("platform_config", "transport_penalties")
    if doc is None:
        doc = dict(TRANSPORT_PENALTIES_DEFAULTS)
        await set_doc("platform_config", "transport_penalties", doc)
        return doc
    effective_from = doc.get("effectiveFrom")
    if effective_from:
        try:
            if datetime.fromisoformat(effective_from) > datetime.now(timezone.utc):
                return dict(TRANSPORT_PENALTIES_DEFAULTS)
        except ValueError:
            return dict(TRANSPORT_PENALTIES_DEFAULTS)
    config = dict(TRANSPORT_PENALTIES_DEFAULTS)
    for key in (
        "cancelWindowHours",
        "strikesToSuspend",
        "farmerCancelPenaltyPct",
        "farmerLateCancelPenaltyPct",
        "transporterCompensationPct",
        "version",
    ):
        if key in doc:
            config[key] = doc[key]
    return config


# FT-2 detention (waiting charges): free grace, then ₹-per-30-min slabs, hard cap.
# Same versioned/effective-dated shape as transport_penalties — admin edits go
# through maker-checker; the router only consumes.
TRANSPORT_DETENTION_DEFAULTS = {
    "freeMinutes": 60,
    "ratePer30MinPaisa": 15000,
    "maxChargePaisa": 200000,
    "version": 1,
    "effectiveFrom": "2026-10-01T00:00:00+00:00",
}


async def _transport_detention() -> dict:
    doc = await get_doc("platform_config", "transport_detention")
    if doc is None:
        doc = dict(TRANSPORT_DETENTION_DEFAULTS)
        await set_doc("platform_config", "transport_detention", doc)
        return doc
    effective_from = doc.get("effectiveFrom")
    if effective_from:
        try:
            if datetime.fromisoformat(effective_from) > datetime.now(timezone.utc):
                return dict(TRANSPORT_DETENTION_DEFAULTS)
        except ValueError:
            return dict(TRANSPORT_DETENTION_DEFAULTS)
    config = dict(TRANSPORT_DETENTION_DEFAULTS)
    for key in ("freeMinutes", "ratePer30MinPaisa", "maxChargePaisa", "version"):
        if key in doc:
            config[key] = doc[key]
    return config


# FT-6 transit insurance: premium = ceil(coverage × ratePct/100) in paisa,
# coverage capped. Same versioned/effective-dated pattern as the other configs.
TRANSPORT_INSURANCE_DEFAULTS = {
    "ratePct": 0.8,
    "maxCoveragePaisa": 50000000,  # ₹5,00,000 per trip
    "version": 1,
    "effectiveFrom": "2026-10-01T00:00:00+00:00",
}


async def _transport_insurance() -> dict:
    doc = await get_doc("platform_config", "transport_insurance")
    if doc is None:
        doc = dict(TRANSPORT_INSURANCE_DEFAULTS)
        await set_doc("platform_config", "transport_insurance", doc)
        return doc
    effective_from = doc.get("effectiveFrom")
    if effective_from:
        try:
            if datetime.fromisoformat(effective_from) > datetime.now(timezone.utc):
                return dict(TRANSPORT_INSURANCE_DEFAULTS)
        except ValueError:
            return dict(TRANSPORT_INSURANCE_DEFAULTS)
    config = dict(TRANSPORT_INSURANCE_DEFAULTS)
    for key in ("ratePct", "maxCoveragePaisa", "version"):
        if key in doc:
            config[key] = doc[key]
    return config


async def _insurance_block(opt_in: bool, declared_value_paisa: int | None) -> dict | None:
    """FT-6: build the booking/load insurance block; 422 without a declared value."""
    if not opt_in:
        return None
    if not declared_value_paisa or declared_value_paisa <= 0:
        _error(
            422,
            "DECLARED_VALUE_REQUIRED",
            "declared goods value is required when insurance is opted in",
            {"declaredValuePaisa": "required when insuranceOptIn is true"},
        )
    config = await _transport_insurance()
    coverage = min(int(declared_value_paisa), int(config["maxCoveragePaisa"]))
    premium = -(-int(coverage * float(config["ratePct"])) // 100)  # ceil, integer paisa
    return {
        "optIn": True,
        "declaredValuePaisa": int(declared_value_paisa),
        "coveragePaisa": coverage,
        "premiumPaisa": premium,
        "ratePct": float(config["ratePct"]),
    }


def _pickup_window_start(booking: dict, cancel_window_hours: int):
    raw = booking.get("pickupTime") or booking.get("date")
    if not raw:
        return None
    try:
        pickup_at = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    if pickup_at.tzinfo is None:
        pickup_at = pickup_at.replace(tzinfo=timezone.utc)
    return pickup_at - timedelta(hours=cancel_window_hours)


async def _record_no_show_strike(transporter_id: str):
    user = await get_user(transporter_id)
    if user is None:
        return
    strikes = (user.get("noShowStrikes") or 0) + 1
    user["noShowStrikes"] = strikes
    config = await _transport_penalties()
    if strikes >= config["strikesToSuspend"]:
        user["loadBoardSuspended"] = True
    await set_doc("users", transporter_id, user)


async def _post_ledger_entries(
    booking_id: str,
    farmer_id: str,
    transporter_id: str,
    penalty_paisa: int,
    compensation_paisa: int,
):
    """FT-8: platform credit ledger — penalty from the farmer, compensation
    owed to the stranded transporter. Integer paisa, append-only style."""
    now_iso = datetime.now(timezone.utc).isoformat()
    await set_doc(
        "platform_ledger",
        f"pen_{booking_id}",
        {
            "id": f"pen_{booking_id}",
            "kind": "farmer_cancel_penalty",
            "bookingId": booking_id,
            "userId": farmer_id,
            "amountPaisa": penalty_paisa,
            "status": "posted",
            "createdAt": now_iso,
        },
    )
    if compensation_paisa:
        await set_doc(
            "platform_ledger",
            f"comp_{booking_id}",
            {
                "id": f"comp_{booking_id}",
                "kind": "transporter_compensation",
                "bookingId": booking_id,
                "userId": transporter_id,
                "amountPaisa": compensation_paisa,
                "status": "posted",
                "createdAt": now_iso,
            },
        )


async def _assert_load_board_access(uid: str):
    user = await get_user(uid)
    if user and user.get("loadBoardSuspended"):
        _error(403, "SUSPENDED_FROM_LOAD_BOARD", "load board access suspended — contact support")


async def _plan_feature_guard(uid: str, feature: str) -> dict:
    """2026-12-22 (user decision): plan feature gates removed permanently —
    every named SaaS capability is open on every tier. Returns the effective
    plan without ever raising."""
    plan = await effective_plan(uid, "transport")
    return plan


def _is_driver(user: dict) -> bool:
    profiles = user.get("linkedProfiles") or []
    return "driver" in profiles or user.get("primaryProfile") == "driver"


async def _fleet_member(uid: str = Depends(current_user_id)) -> str:
    """Assigned transporter or one of their fleet drivers (T9)."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "transport", "driver")
    return uid


async def _assert_trip_operator(booking: dict, uid: str):
    """The assigned transporter, or a driver whose fleet owns the trip."""
    transporter_id = booking.get("transporterId")
    if uid == transporter_id:
        return
    user = await get_user(uid)
    if user and _is_driver(user) and user.get("fleetOwnerId") == transporter_id:
        return
    _error(403, "FORBIDDEN", "only the assigned fleet can operate this trip")


async def _assert_booking_reader(booking: dict, uid: str):
    """Read access: the booker, the assigned transporter, or a driver of the
    transporter's fleet (drivers are user docs with fleetOwnerId, POST /drivers)."""
    if uid in (booking.get("userId"), booking.get("transporterId")):
        return
    transporter_id = booking.get("transporterId")
    if not transporter_id:
        _error(403, "FORBIDDEN", "only a booking party can view this booking")
    user = await get_user(uid)
    if user and _is_driver(user) and user.get("fleetOwnerId") == transporter_id:
        return
    _error(403, "FORBIDDEN", "only a booking party can view this booking")


# Return-load matching window (T8): a completed/underway trip surfaces open loads
# whose pickup is near the trip's drop district and whose pickup date falls within
# this many days of the trip date. Deterministic — AI ranking of these is WS-06 M16.
RETURN_LOAD_WINDOW_DAYS = 3
_PLACE_STOPWORDS = {"the", "near", "dist", "district", "apmc", "yard", "mandi"}


def _place_tokens(place: str) -> set[str]:
    tokens = set()
    for raw in str(place).lower().replace(",", " ").split():
        token = "".join(ch for ch in raw if ch.isalnum())
        if len(token) >= 3 and token not in _PLACE_STOPWORDS:
            tokens.add(token)
    return tokens


def _places_match(pickup: str, drop: str) -> bool:
    pickup_tokens = _place_tokens(pickup)
    drop_tokens = _place_tokens(drop)
    return bool(pickup_tokens & drop_tokens)

# Flipkart-style step tracker (spec v1 granular trip steps): the intermediate
# steps are optional — accepted may skip loading (straight to enRoute) and
# reachedDestination may skip unloading (straight to delivered). `delivered`
# is the terminal trip state; settlement happens directly between the parties.
ALLOWED_TRANSITIONS = {
    "requested": {"accepted", "cancelled"},
    "accepted": {"arrivedPickup", "enRoute", "cancelled"},
    "arrivedPickup": {"loading", "enRoute"},
    "loading": {"enRoute"},
    # legacy clients drive enRoute→delivered directly; the step tracker adds
    # reachedDestination as the preferred intermediate.
    "enRoute": {"reachedDestination", "delivered"},
    "reachedDestination": {"unloading", "delivered"},
    "unloading": {"delivered"},
}

# Human labels for the step tracker (bilingual, mirroring update_booking).
TRIP_STATUS_LABELS = {
    "accepted": "स्वीकृत",
    "arrivedPickup": "पिकअप स्थान पर पहुंचे",
    "loading": "लोडिंग चालू",
    "enRoute": "रास्ते में",
    "reachedDestination": "गंतव्य पर पहुंचे",
    "unloading": "अनलोडिंग चालू",
    "delivered": "डिलीवर पूर्ण",
    "cancelled": "रद्द",
}

# A trip counts as "live" (on the road / at a stop) in every step between
# accepted and delivered — dashboards, calendars, detention and share views
# all treat these the same way.
TRIP_LIVE_STATUSES = (
    "accepted", "arrivedPickup", "loading", "enRoute",
    "reachedDestination", "unloading",
)


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


async def _booker(uid: str = Depends(current_user_id)) -> str:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "farmer", "seller", "transport")
    return uid


async def _viewer(uid: str = Depends(current_user_id)) -> str:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "farmer", "seller", "transport")
    return uid


async def _transporter(uid: str = Depends(current_user_id)) -> str:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "transport")
    return uid


async def _booking_persona(uid: str = Depends(current_user_id)) -> str:
    """Booking-side personas only (nearby vehicles / instant booking)."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "farmer", "seller")
    return uid


async def _vehicle_catalog(extended: bool | None = None) -> list[dict]:
    """Vehicle rate card from the `vehicle_catalog` collection (seeded by
    scripts/seed_vehicle_catalog.py). `extended=None` returns everything."""
    docs = await query(VEHICLE_CATALOG_COLLECTION, [], limit=500)
    docs = [d for d in docs if d.get("active", True)]
    if extended is not None:
        docs = [d for d in docs if bool(d.get("extended", False)) == extended]
    docs.sort(key=lambda d: (d.get("sortOrder") or 0, d.get("type") or ""))
    return docs


async def _catalog_entry(vehicle_type: str | None) -> dict | None:
    if not vehicle_type:
        return None
    for vt in await _vehicle_catalog():
        if vt.get("type") == vehicle_type:
            return vt
    return None


async def _vehicle_type(name: str) -> dict:
    entry = await _catalog_entry(name)
    if entry is None:
        _error(422, "UNKNOWN_VEHICLE_TYPE", "unknown vehicle type", {"vehicleType": "unknown type"})
    return entry


async def _get_booking(booking_id: str) -> dict:
    booking = await get_doc("transport_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    return booking


# Reminder tasks fire this many days before a vehicle document expires.
DOC_EXPIRY_REMINDER_DAYS = (30, 7, 1)
_DOC_EXPIRY_FIELDS = (
    ("pucExpiry", "PUC"),
    ("fitnessExpiry", "Fitness certificate"),
    ("insuranceExpiry", "Insurance"),
)


async def _emit_pickup_reminder(uid: str, persona: str, booking: dict, label: str):
    """FT-1 Book Later: one deduped 'be ready' reminder due at the pickup slot."""
    due_at = booking.get("pickupTime") or booking.get("date")
    if not due_at:
        return
    window = booking.get("timeWindowMinutes")
    subtitle = f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} · {booking.get('pickup', '')}"
    if window:
        subtitle += f" · {window} min window"
    await emit_task(
        uid,
        persona=persona,
        module="transport",
        kind="trip_pickup_reminder",
        title_en=f"Pickup slot for {label}",
        title_hi=f"{label} के लिए पिकअप स्लॉट",
        subtitle=subtitle,
        priority="high" if persona == "transport" else "medium",
        deep_link=(
            f"/transporter/trips/{booking.get('id')}"
            if persona == "transport"
            else f"/farmer/transport/{booking.get('id')}"
        ),
        source_id=booking.get("id"),
        due_at=due_at,
    )


async def _emit_doc_expiry_reminders(uid: str, vehicle: dict):
    """emit_task() reminders 30/7/1 days before each vehicle doc expiry (T7)."""
    today = datetime.now(timezone.utc).date()
    for field, label in _DOC_EXPIRY_FIELDS:
        raw = vehicle.get(field)
        if not raw:
            continue
        try:
            expiry = datetime.fromisoformat(str(raw)).date()
        except ValueError:
            continue
        days_left = (expiry - today).days
        if days_left < 0 or days_left not in DOC_EXPIRY_REMINDER_DAYS:
            continue
        await emit_task(
            uid,
            "transport",
            "transport",
            f"vehicle_doc_expiry_{field}",
            f"{label} expiring in {days_left} day(s)",
            f"{label} {days_left} दिन में समाप्त होगा",
            f"{vehicle.get('registrationNo', 'Vehicle')} — renew before {expiry.isoformat()}",
            "high" if days_left <= 7 else "medium",
            f"/transporter/fleet",
            f"{vehicle.get('id')}:{field}",
        )


async def _vehicle_docs_verified(vehicle: dict) -> bool:
    """Document validity check — no review gate. Vehicle ownership and
    documents are self-declared at creation (direct-connect: the transporter
    adds a vehicle and it is usable immediately). The only remaining check is
    that no vehicle document (PUC / fitness / insurance) is past its expiry
    date."""
    now = datetime.now(timezone.utc)
    for field in ("pucExpiry", "fitnessExpiry", "insuranceExpiry"):
        raw = vehicle.get(field)
        if not raw:
            continue
        try:
            expires = datetime.fromisoformat(str(raw))
        except ValueError:
            continue
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires <= now:
            return False
    return True


async def _assign_vehicle(
    booking: dict,
    uid: str,
    vehicle_id: str | None,
    vehicle_no: str | None,
    driver_name: str | None = None,
    driver_phone: str | None = None,
):
    if vehicle_id is None:
        return
    vehicle = await get_doc("vehicles", vehicle_id)
    if vehicle is None or vehicle.get("ownerId") != uid:
        _error(403, "NOT_VEHICLE_OWNER", "vehicle does not belong to this transporter")
    if not await _vehicle_docs_verified(vehicle):
        _error(422, "VEHICLE_NOT_VERIFIED", "vehicle documents are not verified or are expired", {"vehicleId": "documents not verified or expired"})
    booking["vehicleId"] = vehicle_id
    booking["vehicleNo"] = vehicle_no or vehicle.get("registrationNo")
    booking["driverName"] = driver_name or vehicle.get("driverName") or "असाइन किया गया चालक"
    booking["driverPhone"] = driver_phone or vehicle.get("driverPhone") or ""


async def _own_vehicle(vehicle_id: str, uid: str) -> dict:
    vehicle = await get_doc("vehicles", vehicle_id)
    if vehicle is None:
        _error(404, "VEHICLE_NOT_FOUND", "vehicle not found")
    if vehicle.get("ownerId") != uid:
        _error(403, "NOT_VEHICLE_OWNER", "vehicle belongs to another transporter")
    return vehicle


# ------------------------------------------
# GEO HELPERS (nearby vehicles / urgent loads)
# ------------------------------------------

LOCATION_FRESH_HOURS = 24
URGENT_LOAD_NOTIFY_RADIUS_KM = 50


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lng / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def _vehicle_anchor_point(vehicle: dict) -> dict | None:
    """Where the vehicle is: a fresh currentLocation ping wins; otherwise the
    owner's homeLocation. Vehicles with neither are unsearchable."""
    loc = vehicle.get("currentLocation")
    last_at = _parse_iso(vehicle.get("lastLocationAt"))
    if (
        loc
        and last_at is not None
        and datetime.now(timezone.utc) - last_at <= timedelta(hours=LOCATION_FRESH_HOURS)
        and loc.get("lat") is not None
        and loc.get("lng") is not None
    ):
        return loc
    home = vehicle.get("homeLocation")
    if home and home.get("lat") is not None and home.get("lng") is not None:
        return home
    return None


def _vehicle_available_on(vehicle: dict, date_iso: str, today_iso: str) -> bool:
    if vehicle.get("availableNow"):
        return True
    dates = vehicle.get("availableDates") or []
    return date_iso in dates or today_iso in dates


def _vehicle_fare(vehicle: dict, catalog: dict, distance_km: float) -> dict:
    """Custom perKmRate/baseFare override the catalog when present."""
    base = vehicle.get("baseFare") or catalog["baseFare"]
    per_km = vehicle.get("perKmRate") or catalog["perKmRate"]
    distance_fare = round(per_km * distance_km)
    return {"baseFare": base, "distanceFare": distance_fare, "totalFare": int(base) + int(distance_fare)}


# ==========================================
# 1. VEHICLE CATALOG & MANAGEMENT
# ==========================================

@router.get("/vehicles")
async def list_vehicle_types(extended: bool = False, uid: str = Depends(_viewer)):
    types = await _vehicle_catalog(extended=None if extended else False)
    return {"data": [VehicleTypeOut(**vt).model_dump() for vt in types]}


@router.post("/vehicles", status_code=201)
async def create_vehicle(
    body: OwnerVehicleRequest,
    uid: str = Depends(_transporter),
):
    payload = body.model_dump()
    # Custom rates are stored only when provided — they override the catalog
    # at fare time (nearby vehicles / instant bookings).
    for field in ("baseFare", "perKmRate"):
        if payload.get(field) is None:
            payload.pop(field, None)
    doc = {
        **payload,
        "id": f"veh_{uuid.uuid4().hex[:12]}",
        "ownerId": uid,
        "active": True,
        # Direct-connect: a newly added vehicle is usable immediately — no
        # document review. The transporter self-declares ownership.
        "docStatus": "verified",
        "docReview": "self",
        "rejectionReason": None,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc("vehicles", doc["id"], doc)
    await record_usage(uid, "vehicles")
    await _emit_doc_expiry_reminders(uid, doc)
    return doc


@router.get("/vehicles/my")
async def list_my_vehicles(verifiedOnly: bool = False, uid: str = Depends(_transporter)):
    docs = await query("vehicles", [("ownerId", "==", uid)], limit=1000)
    docs = [d for d in docs if d.get("active", True)]
    if verifiedOnly:
        # "verified" = usable right now: self-declared at creation and no
        # document past its expiry date.
        docs = [d for d in docs if d.get("docStatus") == "verified" and await _vehicle_docs_verified(d)]
    return {"data": docs}


@router.put("/vehicles/{vehicle_id}")
async def update_vehicle(vehicle_id: str, body: OwnerVehicleUpdateRequest, uid: str = Depends(_transporter)):
    vehicle = await _own_vehicle(vehicle_id, uid)
    # Partial update: fields absent from the request are left unchanged.
    update = body.model_dump(exclude_unset=True)
    for field in ("baseFare", "perKmRate", "homeLocation"):
        if field in update and update[field] is None:
            update.pop(field)
    vehicle.update(update)
    # Direct-connect: edits don't re-trigger a review — the vehicle stays
    # usable with its self-declared documents.
    vehicle["docStatus"] = "verified"
    vehicle["docReview"] = "self"
    await set_doc("vehicles", vehicle_id, vehicle)
    await _emit_doc_expiry_reminders(uid, vehicle)
    return vehicle


@router.delete("/vehicles/{vehicle_id}")
async def delete_vehicle(vehicle_id: str, uid: str = Depends(_transporter)):
    vehicle = await _own_vehicle(vehicle_id, uid)
    vehicle["active"] = False
    await set_doc("vehicles", vehicle_id, vehicle)
    return {"ok": True, "active": False}


@router.get("/vehicles/{vehicle_id}/calendar")
async def vehicle_calendar(vehicle_id: str, uid: str = Depends(_transporter)):
    await _own_vehicle(vehicle_id, uid)
    bookings = await query("transport_bookings", [("vehicleId", "==", vehicle_id)], limit=1000)
    trips = [
        {
            "bookingId": b["id"],
            "date": b.get("date"),
            "status": b.get("status"),
            "pickup": b.get("pickup"),
            "drop": b.get("drop"),
        }
        for b in bookings
        if b.get("status") in TRIP_LIVE_STATUSES
    ]
    return {"vehicleId": vehicle_id, "bookings": trips}


@router.put("/vehicles/{vehicle_id}/availability")
async def set_availability(vehicle_id: str, body: AvailabilityRequest, uid: str = Depends(_transporter)):
    vehicle = await _own_vehicle(vehicle_id, uid)
    vehicle["availableDates"] = body.availableDates
    await set_doc("vehicles", vehicle_id, vehicle)
    return vehicle


@router.post("/vehicles/{vehicle_id}/location")
async def update_vehicle_location(
    vehicle_id: str,
    body: VehicleLocationRequest,
    uid: str = Depends(_transporter),
):
    """Owner GPS ping: anchors the vehicle for nearby search (fresh pings win
    over homeLocation for 24 h) and can flip live availability."""
    vehicle = await _own_vehicle(vehicle_id, uid)
    vehicle["currentLocation"] = {"lat": body.lat, "lng": body.lng}
    vehicle["lastLocationAt"] = datetime.now(timezone.utc).isoformat()
    if body.availableNow is not None:
        vehicle["availableNow"] = body.availableNow
    await set_doc("vehicles", vehicle_id, vehicle)
    return vehicle


# ==========================================
# 2. TRANSPORTER PROFILE & STATS
# ==========================================

def _parse_ts(raw) -> datetime | None:
    """Best-effort ISO timestamp parse (naive values read as UTC); None on junk."""
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


async def _computed_reputation(
    uid: str, active_vehicles: list[dict], bookings: list[dict]
) -> dict:
    """Computed rating / on-time % / fleet utilization for this provider.

    Each value is None when the underlying data is too thin — callers keep
    their historical constants in that case. Never raises: profile/analytics
    stats must not 500 the page on malformed docs.
    """
    try:
        ratings_docs = await query(
            "ratings", [("providerId", "==", uid), ("bookingKind", "==", "transport")], limit=1000
        )
        stars = [int(r.get("stars") or 0) for r in ratings_docs]
        stars = [s for s in stars if 1 <= s <= 5]
        rating = round(sum(stars) / len(stars), 2) if stars else None

        on_time = measurable = 0
        for b in bookings:
            if b.get("status") != "delivered":
                continue
            delivered_at = _parse_ts((b.get("pod") or {}).get("deliveredAt"))
            if delivered_at is None:
                for wp in reversed(b.get("waypointsLog") or []):
                    if wp.get("waypoint") == "delivered":
                        delivered_at = _parse_ts(wp.get("time"))
                        break
            scheduled = _parse_ts(b.get("pickupTime")) or _parse_ts(b.get("date"))
            if delivered_at is None or scheduled is None:
                continue
            measurable += 1
            if delivered_at.date() == scheduled.date() or delivered_at <= scheduled:
                on_time += 1
        on_time_pct = round(on_time * 100 / measurable, 1) if measurable else None

        window_start = datetime.now(timezone.utc) - timedelta(days=30)
        busy_days: set[tuple[str, str]] = set()
        for b in bookings:
            if b.get("status") not in TRIP_LIVE_STATUSES and b.get("status") != "delivered":
                continue
            vehicle_id = b.get("vehicleId")
            trip_at = _parse_ts(b.get("pickupTime")) or _parse_ts(b.get("date"))
            if not vehicle_id or trip_at is None or trip_at < window_start:
                continue
            busy_days.add((vehicle_id, trip_at.date().isoformat()))
        utilization = None
        if active_vehicles:
            utilization = min(round(len(busy_days) * 100 / (len(active_vehicles) * 30), 1), 100.0)
        return {"rating": rating, "onTimePct": on_time_pct, "fleetUtilization": utilization}
    except Exception:
        return {"rating": None, "onTimePct": None, "fleetUtilization": None}

@router.get("/profile")
async def get_transporter_profile(uid: str = Depends(_transporter)):
    profile = await get_doc(f"users/{uid}/role_profiles", "transport")
    user = await get_user(uid)
    vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=100)
    active_vehicles = [v for v in vehicles if v.get("active", True)]
    bookings = await query("transport_bookings", [("transporterId", "==", uid)], limit=1000)
    completed_trips = [b for b in bookings if b.get("status") == "delivered"]
    live_trips = [b for b in bookings if b.get("status") in TRIP_LIVE_STATUSES]
    lifetime_earnings = sum(int(b.get("fare") or 0) for b in completed_trips)
    reputation = await _computed_reputation(uid, active_vehicles, bookings)

    if profile is None:
        profile = {
            "businessName": f"{user.get('name', 'किसान')} लॉजिस्टिक्स",
            "transporterType": "owner_driver",
            "vehicleType": "Tata Ace",
            "rcNumber": "",
            "contactPhone": user.get("phone", ""),
            "gstin": None,
            "panNumber": None,
            "transportLicense": None,
            "operatingRoutes": ["पिंपलगाव ➔ नासिक APMC", "निफाड ➔ मुंबई वाशी", "नासिक ➔ सूरत"],
            "operatingStates": ["महाराष्ट्र", "गुजरात"],
            "specializations": ["ताजी सब्जियां (Perishables)", "अनाज व दलहन (Grains)", "फल व प्याज"],
            "fleetSize": max(len(active_vehicles), 1),
            "experienceYears": 4,
            "emergencyAvailable": True,
            "settlementUpi": None,
        }

    return {
        "profile": profile,
        "stats": {
            "totalVehicles": len(active_vehicles),
            "totalTrips": len(completed_trips),
            "activeTrips": len(live_trips),
            "lifetimeEarnings": lifetime_earnings,
            "rating": reputation["rating"] if reputation["rating"] is not None else 4.8,
            "onTimeRate": reputation["onTimePct"] if reputation["onTimePct"] is not None else 97.4,
            "verified": any(v.get("docStatus") == "verified" for v in active_vehicles),
        },
    }


@router.put("/profile")
async def update_transporter_profile(body: TransportProfileUpdate, uid: str = Depends(_transporter)):
    doc = {
        **body.model_dump(),
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"users/{uid}/role_profiles", "transport", doc)
    return doc


# ==========================================
# 3. FARE ESTIMATION & BOOKINGS
# ==========================================

@router.post("/fare-estimate", response_model=FareEstimateOut)
async def fare_estimate(body: FareEstimateRequest, uid: str = Depends(_viewer)):
    vt = await _vehicle_type(body.vehicleType)
    distance_km = body.distanceKm
    distance_source = "client"
    if body.pickup and body.drop:
        distance_km, distance_source = await resolve_distance_km(
            body.pickup.model_dump(), body.drop.model_dump(), body.distanceKm
        )
    distance_fare = vt["perKmRate"] * distance_km
    base_fare = vt["baseFare"]
    # Surge is a transporter-side earning lever, hard-capped (never farmer-side):
    # the estimate applies it to base+distance only after clamping to [1.0, CAP].
    surge = min(max(body.surgeMultiplier or 1.0, 1.0), SURGE_MULTIPLIER_CAP)
    total = round((base_fare + distance_fare) * surge, 2)
    loading_labor = 300.0 if distance_km > 10 else 150.0
    toll_estimate = round((distance_km / 50.0) * 85.0) if distance_km >= 50 else 0.0

    return FareEstimateOut(
        baseFare=base_fare,
        distanceFare=distance_fare,
        totalFare=total,
        loadingLabor=loading_labor,
        perishableSurcharge=0.0,
        tollEstimate=toll_estimate,
        returnDiscount=0.0,
        surgeMultiplier=surge,
        breakdown={
            "perKmRate": vt["perKmRate"],
            "capacityTonnes": vt["capacityTonnes"],
            "loadingLabor": loading_labor,
            "tollEstimate": toll_estimate,
            "surgeMultiplier": surge,
        },
        distanceKm=distance_km,
        distanceSource=distance_source,
    )


@router.post("/bookings")
async def create_booking(body: CreateBookingRequest, uid: str = Depends(_booker)):
    vt = await _vehicle_type(body.vehicleType)
    if body.lotId is not None:
        lot = await get_doc("market_lots", body.lotId)
        if lot is None or lot.get("farmerId") != uid:
            _error(404, "LOT_NOT_FOUND", "lot not found")
        if lot.get("status") != "open":
            _error(409, "LOT_NOT_OPEN", "lot is not open")

    # Option C — direct request to a specific transporter: the terms must be
    # accepted up front (contact details unlock only when the transporter
    # accepts and confirms the same terms + their MPIN).
    direct_transporter = None
    if body.transporterId:
        if not body.termsAccepted:
            _error(422, "TERMS_REQUIRED", "accept the direct-connect terms to request this transporter")
        direct_transporter = await get_user(body.transporterId)
        if direct_transporter is None:
            _error(404, "TRANSPORTER_NOT_FOUND", "transporter not found")
        try:
            require_role(direct_transporter, "transport")
        except HTTPException:
            _error(422, "NOT_A_TRANSPORTER", "the requested user is not a transporter")

    distance_km = body.distanceKm
    geo_extra = {}
    if body.pickupCoords and body.dropCoords:
        distance_km, distance_source = await resolve_distance_km(
            body.pickupCoords.model_dump(), body.dropCoords.model_dump(), body.distanceKm
        )
        geo_extra = {
            "pickupGeo": {"lat": body.pickupCoords.lat, "lng": body.pickupCoords.lng},
            "dropGeo": {"lat": body.dropCoords.lat, "lng": body.dropCoords.lng},
            "distanceSource": distance_source,
        }
    fare = vt["baseFare"] + vt["perKmRate"] * distance_km
    now_iso = datetime.now(timezone.utc).isoformat()
    doc = {
        "id": f"trb_{uuid.uuid4().hex[:12]}",
        "userId": uid,
        "transporterId": body.transporterId,
        "vehicleType": body.vehicleType,
        "distanceKm": distance_km,
        "pickup": body.pickup,
        "drop": body.drop,
        **geo_extra,
        "date": body.date,
        "lotId": body.lotId,
        "commodity": body.commodity,
        "weightQuintals": body.weightQuintals,
        "packaging": body.packaging,
        "notes": body.notes,
        "pickupTime": body.pickupTime,
        "timeWindowMinutes": body.timeWindowMinutes,
        "insurance": await _insurance_block(body.insuranceOptIn, body.declaredValuePaisa),
        "fare": int(round(fare)),
        "status": "requested",
        "requestKind": "direct" if body.transporterId else "open",
        "vehicleId": None,
        "vehicleNo": None,
        "driverName": None,
        "driverPhone": None,
        "createdAt": now_iso,
        "waypointsLog": [
            {
                "waypoint": "booking_created",
                "label": "बुकिंग पंजीकृत हुई",
                "time": now_iso,
            }
        ],
    }
    match_info = await transport_match.score_transport_match(doc, ctx=uid)
    doc["noshowRisk"] = match_info.get("noshow_risk", 0.05)
    doc["fit"] = match_info.get("fit", 0.7)
    await set_doc("transport_bookings", doc["id"], doc)
    if body.pickupTime:
        await _emit_pickup_reminder(uid, "farmer", doc, "your load")
    if body.transporterId:
        await _record_terms_acceptance(uid, "booking", booking_id=doc["id"])
        await notify_user(
            body.transporterId,
            type="direct_request_received",
            title="New transport request / नया परिवहन अनुरोध",
            body=(
                f"{(await get_user(uid) or {}).get('name', 'A farmer')} requested you for "
                f"{body.commodity or 'a load'} — {body.pickup} → {body.drop} on {body.date}. "
                "Accept to reveal contact details."
            ),
            deepLink=f"/transporter/trips/{doc['id']}",
        )
    return doc


@router.get("/bookings")
async def list_bookings(
    status: str | None = None,
    page: int = 1,
    pageSize: int = 20,
    uid: str = Depends(_viewer),
):
    user = await get_user(uid)
    user_persona = (user or {}).get("activeProfile") or "farmer"
    docs = await query("transport_bookings", [], limit=1000)
    if user_persona in ("farmer", "seller"):
        # Own bookings only — every booking doc carries its booker's userId.
        # (No `not farmerId` fallback: that leaked every load-flow booking —
        # including contactReveal phone numbers — to all farmers.)
        docs = [
            d for d in docs
            if d.get("farmerId") == uid
            or d.get("userId") == uid
            or d.get("requesterId") == uid
        ]
    else:
        vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=1000)
        vehicle_ids = {v["id"] for v in vehicles}

        def _transporter_visible(d: dict) -> bool:
            if d.get("transporterId") == uid:
                return True
            if d.get("vehicleId") in vehicle_ids:
                return True
            # Open requests sit on the public board; a direct request is
            # visible only to the transporter it was addressed to.
            if d.get("status") == "requested" and not d.get("transporterId"):
                return True
            return False

        docs = [d for d in docs if _transporter_visible(d)]
    if status:
        docs = [d for d in docs if d.get("status") == status]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    total = len(docs)
    start = (page - 1) * pageSize
    page_docs = docs[start:start + pageSize]
    for d in page_docs:
        if d.get("lotId"):
            lot = await get_doc("market_lots", d["lotId"])
            d["lot"] = (
                {"crop": lot["crop"], "quantityQuintals": lot["quantityQuintals"], "expectedRate": lot["expectedRate"]}
                if lot
                else None
            )
    return {"data": page_docs, "page": page, "pageSize": pageSize, "total": total}


@router.get("/bookings/{booking_id}")
async def get_booking_detail(booking_id: str, uid: str = Depends(current_user_id)):
    # Same persona gate as _viewer, plus fleet drivers (they read trips the
    # fleet operates); the party check below decides *which* booking.
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    require_role(user, "farmer", "seller", "transport", "driver")
    booking = await _get_booking(booking_id)
    await _assert_booking_reader(booking, uid)
    if booking.get("lotId"):
        lot = await get_doc("market_lots", booking["lotId"])
        booking["lot"] = (
            {"crop": lot["crop"], "quantityQuintals": lot["quantityQuintals"], "expectedRate": lot["expectedRate"]}
            if lot
            else None
        )
    return booking


@router.patch("/bookings/{booking_id}")
async def update_booking(booking_id: str, body: UpdateBookingRequest, uid: str = Depends(_transporter)):
    booking = await _get_booking(booking_id)
    allowed = ALLOWED_TRANSITIONS.get(booking.get("status"), set())
    if body.status not in allowed:
        _error(409, "ILLEGAL_TRANSITION", f"cannot move from {booking.get('status')} to {body.status}")
    if body.status == "accepted":
        await _assign_vehicle(booking, uid, body.vehicleId, body.vehicleNo)
    if body.status == "delivered":
        field_errors = {}
        if not body.podPhotos:
            field_errors["podPhotos"] = "at least one delivery photo is required"
        if not body.receiverName or not body.receiverName.strip():
            field_errors["receiverName"] = "receiver name is required"
        if field_errors:
            _error(422, "POD_REQUIRED", "proof of delivery is required", field_errors)
        booking["pod"] = {
            "photos": body.podPhotos,
            "receiverName": body.receiverName.strip(),
            "receiverPhone": body.receiverPhone,
            "damageNotes": body.damageNotes,
            "deliveredAt": datetime.now(timezone.utc).isoformat(),
        }
    if body.status == "cancelled":
        # No-show rule: cancelling inside the pickup window records a strike on
        # the transporter; strikesToSuspend strikes → load board suspension.
        penalties = await _transport_penalties()
        window_start = _pickup_window_start(booking, penalties["cancelWindowHours"])
        if window_start is not None and datetime.now(timezone.utc) >= window_start:
            await _record_no_show_strike(booking.get("transporterId") or uid)
    booking["status"] = body.status
    waypoints = booking.get("waypointsLog", [])
    label = TRIP_STATUS_LABELS.get(body.status, body.status)
    waypoints.append({
        "waypoint": body.status,
        "label": label,
        "time": datetime.now(timezone.utc).isoformat(),
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    if body.status == "delivered":
        # Same two rating prompts as the OTP path — PATCH delivery had none.
        await open_rating_prompt(
            booking.get("userId"), booking.get("transporterId"), booking_id, "transport_delivery"
        )
        await open_rating_prompt(
            booking.get("transporterId"), booking.get("userId"), booking_id, "transport_shipper"
        )
    if body.status == "accepted":
        room = await ensure_transport_room(booking)
        if room:
            for party in (booking["userId"], booking["transporterId"]):
                await notify_user(
                    party,
                    type="chat_unlocked",
                    title="Chat unlocked / चैट खुली",
                    body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — coordinate the pickup in-app",
                    deepLink=f"/chat?room={booking_id}",
                )
    elif body.status == "arrivedPickup":
        await notify_user(
            booking["userId"],
            type="trip_arrived_pickup",
            title="Vehicle at pickup / गाड़ी पिकअप पर",
            body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {booking.get('vehicleNo') or 'vehicle'} arrived for loading",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    elif body.status == "loading":
        await notify_user(
            booking["userId"],
            type="trip_loading",
            title="Loading started / लोडिंग शुरू",
            body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} is being loaded",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    elif body.status == "enRoute":
        await notify_user(
            booking["userId"],
            type="trip_enroute",
            title="Vehicle en route / गाड़ी निकली",
            body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {booking.get('vehicleNo') or 'vehicle'} is heading to pickup",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    elif body.status == "reachedDestination":
        await notify_user(
            booking["userId"],
            type="trip_reached_destination",
            title="Reached destination / गंतव्य पर पहुंचे",
            body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — arrived at {booking.get('drop') or 'the drop point'}",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    elif body.status == "unloading":
        await notify_user(
            booking["userId"],
            type="trip_unloading",
            title="Unloading started / अनलोडिंग शुरू",
            body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} is being unloaded",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    elif body.status == "delivered":
        await notify_user(
            booking["userId"],
            type="trip_delivered",
            title="Delivered / डिलीवर हुआ",
            body="Proof of delivery filed — inspect and rate your transporter",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    return booking


class PodOtpVerifyRequest(BaseModel):
    otp: str
    podPhotos: list[str] | None = None
    receiverName: str | None = None
    receiverPhone: str | None = None
    damageNotes: str | None = None


def _pod_otp_fresh(pod_otp: dict) -> bool:
    expires_at = pod_otp.get("expiresAt")
    if not expires_at or not pod_otp.get("otp"):
        return False
    try:
        return datetime.now(timezone.utc) < datetime.fromisoformat(expires_at)
    except ValueError:
        return False


@router.get("/bookings/{booking_id}/pod-otp")
async def reveal_pod_otp(booking_id: str, uid: str = Depends(_booker)):
    """Farmer reveals the 6-digit delivery OTP once the trip is underway.
    Validity window and attempt cap share the purchase handover-OTP constants."""
    booking = await _get_booking(booking_id)
    if uid != booking.get("userId"):
        _error(403, "FORBIDDEN", "only the booking party can view the POD OTP")
    if booking.get("status") in ("delivered", "cancelled"):
        _error(409, "INVALID_STATUS_TRANSITION", f"cannot reveal a POD OTP for a {booking.get('status')} booking")
    pod_otp = booking.setdefault("podOtp", {})
    if pod_otp.get("verifiedAt") or not _pod_otp_fresh(pod_otp):
        pod_otp["otp"] = f"{secrets.randbelow(1000000):06d}"
        pod_otp["generatedAt"] = datetime.now(timezone.utc).isoformat()
        pod_otp["expiresAt"] = (
            datetime.now(timezone.utc) + timedelta(minutes=HANDOVER_OTP_VALID_MINUTES)
        ).isoformat()
        pod_otp["attempts"] = 0
        booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
        await set_doc("transport_bookings", booking_id, booking)
    return {
        "otp": pod_otp["otp"],
        "expiresAt": pod_otp["expiresAt"],
        "verifiedAt": pod_otp.get("verifiedAt"),
    }


@router.post("/bookings/{booking_id}/verify-pod-otp")
async def verify_pod_otp(booking_id: str, body: PodOtpVerifyRequest, uid: str = Depends(_transporter)):
    """Transporter enters the farmer's OTP at physical handover → booking delivered,
    alongside the existing podPhotos + receiverName proof fields."""
    booking = await _get_booking(booking_id)
    if uid != booking.get("transporterId"):
        _error(403, "FORBIDDEN", "only the assigned transporter can verify the POD OTP")
    pod_otp = booking.get("podOtp") or {}
    if pod_otp.get("verifiedAt"):
        _error(409, "ALREADY_VERIFIED", "POD OTP already verified")
    if booking.get("status") not in ("enRoute", "reachedDestination", "unloading"):
        _error(409, "ILLEGAL_TRANSITION", f"cannot verify POD OTP from {booking.get('status')}")
    if not pod_otp.get("otp"):
        _error(400, "OTP_NOT_GENERATED", "farmer must reveal the OTP first")
    if not _pod_otp_fresh(pod_otp):
        _error(422, "OTP_EXPIRED", "POD OTP expired — farmer should reveal again")
    if (pod_otp.get("attempts") or 0) >= HANDOVER_OTP_MAX_ATTEMPTS:
        _error(422, "OTP_MAX_ATTEMPTS", "too many attempts — request a new OTP from the farmer")
    existing_pod = booking.get("pod") or {}
    if str(body.otp or "").strip() != pod_otp.get("otp"):
        pod_otp["attempts"] = (pod_otp.get("attempts") or 0) + 1
        booking["podOtp"] = pod_otp
        booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
        await set_doc("transport_bookings", booking_id, booking)
        _error(400, "INVALID_OTP", "incorrect POD OTP")
    photos = body.podPhotos or existing_pod.get("photos")
    receiver = body.receiverName or existing_pod.get("receiverName")
    field_errors = {}
    if not photos:
        field_errors["podPhotos"] = "at least one delivery photo is required"
    if not receiver or not receiver.strip():
        field_errors["receiverName"] = "receiver name is required"
    if field_errors:
        _error(422, "POD_REQUIRED", "proof of delivery is required", field_errors)
    pod_otp["verifiedAt"] = datetime.now(timezone.utc).isoformat()
    pod_otp["attempts"] = 0
    booking["podOtp"] = pod_otp
    booking["pod"] = {
        "photos": photos,
        "receiverName": receiver.strip(),
        "receiverPhone": body.receiverPhone if body.receiverPhone is not None else existing_pod.get("receiverPhone"),
        "damageNotes": body.damageNotes if body.damageNotes is not None else existing_pod.get("damageNotes"),
        "deliveredAt": datetime.now(timezone.utc).isoformat(),
        "otpVerified": True,
    }
    booking["status"] = "delivered"
    # WS-03: shipper rates the transporter on delivery completion.
    await open_rating_prompt(
        booking.get("userId"), booking.get("transporterId"), booking_id, "transport_delivery"
    )
    # FT-3: two-way ratings — the transporter rates the shipper too.
    await open_rating_prompt(
        booking.get("transporterId"), booking.get("userId"), booking_id, "transport_shipper"
    )
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "delivered",
        "label": "डिलीवर पूर्ण",
        "time": datetime.now(timezone.utc).isoformat(),
    })
    booking["waypointsLog"] = waypoints
    booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
    await set_doc("transport_bookings", booking_id, booking)
    await transport_match.record_transport_outcome(booking_id, "completed")
    transporter_id = booking.get("transporterId")
    if transporter_id:
        await record_auto_entry(
            transporter_id,
            "income",
            int(booking.get("fare") or 0) * 100,
            "freight_income",
            "freight_income",
            booking_id,
        )
    await notify_user(
        booking["userId"],
        type="trip_delivered",
        title="Delivered / डिलीवर हुआ",
        body="Proof of delivery verified with OTP — inspect and rate your transporter",
        deepLink=f"/farmer/transport/{booking_id}",
    )
    return booking


@router.post("/bookings/{booking_id}/confirm-delivery")
async def confirm_delivery(booking_id: str, uid: str = Depends(_booker)):
    """Farmer marks the delivered trip as confirmed (record-keeping close-out
    under direct-connect). Idempotent; notifies the transporter."""
    booking = await _get_booking(booking_id)
    if booking.get("userId") != uid:
        _error(403, "FORBIDDEN", "only the booker can confirm this delivery")
    if booking.get("status") != "delivered":
        _error(409, "INVALID_STATUS_TRANSITION", f"cannot confirm a {booking.get('status')} booking")
    if booking.get("farmerConfirmedAt"):
        return booking
    now = datetime.now(timezone.utc).isoformat()
    booking["farmerConfirmedAt"] = now
    booking["updatedAt"] = now
    await set_doc("transport_bookings", booking_id, booking)
    if booking.get("transporterId"):
        await notify_user(
            booking["transporterId"],
            type="delivery_confirmed",
            title="Delivery confirmed / डिलीवरी पक्की",
            body="The farmer confirmed the delivery — settle any pending dues directly and keep the POD safe.",
            deepLink=f"/transporter/trips/{booking_id}",
        )
    return booking


@router.post("/bookings/{booking_id}/accept")
async def accept_booking(booking_id: str, body: AcceptBookingRequest, uid: str = Depends(_transporter)):
    await _assert_load_board_access(uid)
    booking = await _get_booking(booking_id)
    if booking.get("status") != "requested":
        _error(409, "ILLEGAL_TRANSITION", "only a requested booking can be accepted")

    is_direct = booking.get("requestKind") == "direct" or bool(booking.get("transporterId"))
    if is_direct:
        # Option C — direct request: only the addressed transporter may act,
        # and acceptance is the pre-reveal checkpoint (terms + MPIN) at which
        # both parties' contact details unlock.
        if booking.get("transporterId") != uid:
            _error(403, "FORBIDDEN", "this request was addressed to another transporter")
        if not body.termsAccepted:
            _error(422, "TERMS_REQUIRED", "confirm the direct-connect terms to accept this request")
        transporter_user = await get_user(uid) or {}
        if transporter_user.get("mpinHash"):
            if not body.mpin:
                _error(401, "WRONG_MPIN", "mpin is required to accept this request")
            if not verify_mpin(body.mpin, transporter_user["mpinHash"]):
                _error(401, "WRONG_MPIN", "incorrect MPIN")

    await _assign_vehicle(booking, uid, body.vehicleId, body.vehicleNo, body.driverName, body.driverPhone)
    booking["status"] = "accepted"
    booking["transporterId"] = uid
    now_iso = datetime.now(timezone.utc).isoformat()
    if is_direct:
        farmer = await get_user(booking["userId"]) or {}
        transporter_user = await get_user(uid) or {}
        contact_reveal = {
            "farmer": _contact_of(farmer),
            "transporter": _contact_of(transporter_user),
            "revealedAt": now_iso,
        }
        booking["contactReveal"] = contact_reveal
        booking["farmerPhone"] = farmer.get("phone", "")
        booking["driverPhone"] = booking.get("driverPhone") or transporter_user.get("phone", "")
        booking["consent"] = {
            "termsAccepted": True,
            "termsVersion": TERMS_VERSION,
            "acceptedAt": now_iso,
            "acceptedBy": uid,
            "bookingId": booking_id,
            "contactRevealedAt": now_iso,
        }
        await _record_terms_acceptance(uid, "contactReveal", booking_id=booking_id)
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "accepted",
        "label": "ट्रांसपोर्टर द्वारा स्वीकृत",
        "time": now_iso,
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    # WS-05 task emission (module: transport) — trip reminder for the transporter.
    await emit_task(
        uid,
        persona="transport",
        module="transport",
        kind="trip_starting",
        title_en="Trip scheduled — be ready",
        title_hi="यात्रा तय — तैयार रहें",
        subtitle=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} · {booking.get('date', '')}",
        priority="urgent",
        deep_link=f"/transporter/trips/{booking_id}",
        source_id=booking_id,
        due_at=booking.get("date"),
    )
    vehicle_label = booking.get("vehicleNo") or "वाहन"
    await send_fcm_to_user(
        booking["userId"],
        "बुकिंग स्वीकृत",
        f"{vehicle_label} आपकी बुकिंग स्वीकार कर रहा है",
        {"type": "booking_accepted", "bookingId": booking_id},
    )
    if is_direct and booking.get("contactReveal"):
        await notify_user(
            booking["userId"],
            type="direct_request_accepted",
            title="Transporter accepted / ट्रांसपोर्टर तैयार",
            body=(
                f"{booking['contactReveal']['transporter']['name']} accepted your transport request — "
                "phone & WhatsApp are now unlocked. Fare is settled directly with the transporter."
            ),
            deepLink=f"/farmer/transport/{booking_id}",
        )
    await _emit_pickup_reminder(uid, "transport", booking, "accepted trip")
    room = await ensure_transport_room(booking)
    if room:
        for party in (booking["userId"], booking["transporterId"]):
            await notify_user(
                party,
                type="chat_unlocked",
                title="Chat unlocked / चैट खुली",
                body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — coordinate the pickup in-app",
                deepLink=f"/chat?room={room['id']}",
            )
    return booking


@router.post("/bookings/{booking_id}/reject")
async def reject_booking(booking_id: str, body: RejectBookingRequest, uid: str = Depends(_transporter)):
    booking = await _get_booking(booking_id)
    if booking.get("status") != "requested":
        _error(409, "ILLEGAL_TRANSITION", "only a requested booking can be rejected")
    is_direct = booking.get("requestKind") == "direct" or bool(booking.get("transporterId"))
    if is_direct and booking.get("transporterId") != uid:
        _error(403, "FORBIDDEN", "this request was addressed to another transporter")
    # Declining marks ONLY this direct request as declined — it never cancels
    # an underlying open load or blocks the farmer from requesting another
    # transporter or posting the requirement to the load board.
    booking["status"] = "cancelled"
    booking["cancellationReason"] = body.reason
    booking["cancelledBy"] = "transporter"
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "cancelled",
        "label": f"अस्वीकृत: {body.reason}",
        "time": datetime.now(timezone.utc).isoformat(),
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    await send_fcm_to_user(
        booking["userId"],
        "बुकिंग अस्वीकृत",
        f"ट्रांसपोर्टर ने आपकी बुकिंग अस्वीकार की: {body.reason}",
        {"type": "booking_rejected", "bookingId": booking_id},
    )
    if is_direct:
        # Direct requests get an additional farmer-facing notice that makes
        # the no-side-effects guarantee explicit (the open-board flow keeps
        # its existing single notification).
        await notify_user(
            booking["userId"],
            type="direct_request_declined",
            title="Request declined / अनुरोध अस्वीकृत",
            body=(
                f"The transporter declined your {booking.get('commodity') or 'transport'} request ({body.reason}). "
                "Your produce lot and any open requirement are unaffected — request another transporter or post to the load board."
            ),
            deepLink="/farmer/transport",
        )
    return booking


@router.post("/bookings/{booking_id}/cancel")
async def cancel_booking(booking_id: str, body: RejectBookingRequest, uid: str = Depends(_booker)):
    """Farmer-side cancellation (plan §3.4): booker only, before pickup.
    FT-8: cancelling an *accepted* trip inside the pickup window accrues a
    tiered penalty (10% <24h, 25% <2h) — half compensates the stranded
    transporter, half is platform revenue; everything posts to the ledger."""
    booking = await _get_booking(booking_id)
    if booking.get("userId") != uid:
        _error(403, "FORBIDDEN", "only the booker can cancel this booking")
    if booking.get("status") not in ("requested", "accepted"):
        _error(409, "ILLEGAL_TRANSITION", f"cannot cancel from {booking.get('status')}")

    penalty_paisa = 0
    compensation_paisa = 0
    now = datetime.now(timezone.utc)
    if booking.get("status") == "accepted" and booking.get("transporterId"):
        penalties = await _transport_penalties()
        window_start = _pickup_window_start(booking, penalties["cancelWindowHours"])
        late_start = _pickup_window_start(booking, 2)
        if window_start is not None and now >= window_start:
            pct = (
                penalties["farmerLateCancelPenaltyPct"]
                if late_start is not None and now >= late_start
                else penalties["farmerCancelPenaltyPct"]
            )
            fare_paisa = int(round(float(booking.get("fare") or 0) * 100))
            penalty_paisa = int(round(fare_paisa * pct / 100))
            compensation_paisa = int(
                round(penalty_paisa * penalties["transporterCompensationPct"] / 100)
            )
            booking["farmerCancelPenaltyPaisa"] = penalty_paisa
            await _post_ledger_entries(booking_id, uid, booking["transporterId"], penalty_paisa, compensation_paisa)
            farmer = (await get_user(uid)) or {}
            farmer["platformDuesPaisa"] = int(farmer.get("platformDuesPaisa") or 0) + penalty_paisa
            await set_doc("users", uid, farmer)

    booking["status"] = "cancelled"
    booking["cancellationReason"] = body.reason
    booking["cancelledBy"] = "farmer"
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "cancelled",
        "label": f"किसान ने रद्द की: {body.reason}",
        "time": now.isoformat(),
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    await transport_match.record_transport_outcome(booking_id, "cancelled")
    if booking.get("transporterId"):
        body_text = f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {body.reason}"
        if compensation_paisa:
            body_text += f" · compensation ₹{compensation_paisa / 100:.0f} credited"
        await notify_user(
            booking["transporterId"],
            type="booking_cancelled",
            title="Booking cancelled / बुकिंग रद्द",
            body=body_text,
            deepLink=f"/transporter/trips/{booking_id}",
        )
    return booking


# ==========================================
# 3b. BOOKING PRICE OFFERS / NEGOTIATION ROUNDS
# ==========================================

OFFER_MAX_ROUNDS = 6
OFFER_COLLECTION = "transport_bookings/{booking_id}/offers"


class BookingOfferRequest(BaseModel):
    farePaise: int = Field(gt=0)
    message: str | None = None


class BookingOfferCounterRequest(BaseModel):
    farePaise: int = Field(gt=0)
    message: str | None = None


def _offer_path(booking_id: str) -> str:
    return f"transport_bookings/{booking_id}/offers"


async def _list_offers(booking_id: str) -> list[dict]:
    offers = await query(_offer_path(booking_id), [], limit=100)
    offers.sort(key=lambda o: (o.get("round") or 0, o.get("createdAt") or ""))
    return offers


async def _assert_offer_party(booking: dict, offers: list[dict], uid: str):
    """Only the two negotiating parties may see/touch a booking's offers."""
    participants = {booking.get("userId"), booking.get("transporterId")}
    participants |= {o.get("fromUserId") for o in offers}
    participants |= {o.get("toUserId") for o in offers}
    participants.discard(None)
    if uid not in participants:
        _error(403, "FORBIDDEN", "only a booking party can access these offers")


def _counterparty_role(offer: dict) -> str:
    return "farmer" if offer.get("fromRole") == "transporter" else "transporter"


@router.post("/bookings/{booking_id}/offer", status_code=201)
async def create_booking_offer(
    booking_id: str,
    body: BookingOfferRequest,
    uid: str = Depends(_transporter),
):
    """A transporter quotes a fare on a requested direct booking; the farmer
    can accept/decline/counter. New offers and counters share a per-booking
    round counter, hard-capped at OFFER_MAX_ROUNDS."""
    booking = await _get_booking(booking_id)
    if booking.get("status") != "requested":
        _error(409, "INVALID_STATUS_TRANSITION", f"cannot offer on a {booking.get('status')} booking")
    offers = await _list_offers(booking_id)
    current_round = int(booking.get("offerRound") or 0)
    if current_round >= OFFER_MAX_ROUNDS:
        _error(409, "OFFER_ROUND_LIMIT", f"negotiation is capped at {OFFER_MAX_ROUNDS} rounds")
    current_round += 1
    offer = {
        "offerId": f"ofr_{uuid.uuid4().hex[:10]}",
        "bookingId": booking_id,
        "fromRole": "transporter",
        "fromUserId": uid,
        "toUserId": booking.get("userId"),
        "farePaise": int(body.farePaise),
        "message": body.message,
        "round": current_round,
        "status": "pending",
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(_offer_path(booking_id), offer["offerId"], offer)
    booking["offerRound"] = current_round
    await set_doc("transport_bookings", booking_id, booking)
    await notify_user(
        booking["userId"],
        type="booking_offer_received",
        title="Fare offer / भाड़ा प्रस्ताव",
        body=f"₹{body.farePaise / 100:.0f} quoted for {booking.get('commodity') or booking.get('vehicleType', 'Trip')} — accept or counter",
        deepLink=f"/farmer/transport/{booking_id}",
    )
    return offer


@router.get("/bookings/{booking_id}/offers")
async def list_booking_offers(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    offers = await _list_offers(booking_id)
    await _assert_offer_party(booking, offers, uid)
    return {"bookingId": booking_id, "data": offers, "total": len(offers)}


async def _get_pending_offer(booking_id: str, offer_id: str) -> dict:
    offer = await get_doc(_offer_path(booking_id), offer_id)
    if offer is None:
        _error(404, "OFFER_NOT_FOUND", "offer not found")
    return offer


def _assert_offer_counterparty(offer: dict, uid: str):
    if offer.get("toUserId") != uid:
        _error(403, "FORBIDDEN", f"only the {_counterparty_role(offer)} can respond to this offer")


@router.post("/bookings/{booking_id}/offers/{offer_id}/accept")
async def accept_booking_offer(
    booking_id: str,
    offer_id: str,
    uid: str = Depends(_viewer),
):
    """The offer's counterparty accepts: the fare is locked, other pending
    offers are declined, the booking turns accepted and the chat room opens
    (same side effects as the PATCH accept path)."""
    booking = await _get_booking(booking_id)
    offer = await _get_pending_offer(booking_id, offer_id)
    await _assert_offer_party(booking, [offer], uid)
    _assert_offer_counterparty(offer, uid)
    if offer.get("status") != "pending":
        _error(409, "OFFER_NOT_PENDING", f"cannot accept a {offer.get('status')} offer")

    now_iso = datetime.now(timezone.utc).isoformat()
    offer["status"] = "accepted"
    offer["respondedAt"] = now_iso
    await set_doc(_offer_path(booking_id), offer_id, offer)
    for other in await _list_offers(booking_id):
        if other.get("offerId") != offer_id and other.get("status") == "pending":
            other["status"] = "declined"
            await set_doc(_offer_path(booking_id), other["offerId"], other)

    transporter_id = offer.get("fromUserId") if offer.get("fromRole") == "transporter" else offer.get("toUserId")
    booking["status"] = "accepted"
    booking["transporterId"] = transporter_id
    booking["farePaise"] = int(offer["farePaise"])
    booking["fare"] = round(int(offer["farePaise"]) / 100, 2)
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "offer_accepted",
        "label": f"भाड़ा तय हुआ: ₹{int(offer['farePaise']) / 100:.0f} (राउंड {offer.get('round')})",
        "time": now_iso,
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)

    await notify_user(
        transporter_id,
        type="booking_offer_accepted",
        title="Offer accepted / प्रस्ताव स्वीकृत",
        body=f"₹{int(offer['farePaise']) / 100:.0f} locked for {booking.get('commodity') or booking.get('vehicleType', 'Trip')}",
        deepLink=f"/transporter/trips/{booking_id}",
    )
    room = await ensure_transport_room(booking)
    if room:
        for party in (booking["userId"], booking["transporterId"]):
            await notify_user(
                party,
                type="chat_unlocked",
                title="Chat unlocked / चैट खुली",
                body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — coordinate the pickup in-app",
                deepLink=f"/chat?room={booking_id}",
            )
    return offer


@router.post("/bookings/{booking_id}/offers/{offer_id}/decline")
async def decline_booking_offer(
    booking_id: str,
    offer_id: str,
    uid: str = Depends(_viewer),
):
    booking = await _get_booking(booking_id)
    offer = await _get_pending_offer(booking_id, offer_id)
    await _assert_offer_party(booking, [offer], uid)
    _assert_offer_counterparty(offer, uid)
    if offer.get("status") != "pending":
        _error(409, "OFFER_NOT_PENDING", f"cannot decline a {offer.get('status')} offer")
    offer["status"] = "declined"
    offer["respondedAt"] = datetime.now(timezone.utc).isoformat()
    await set_doc(_offer_path(booking_id), offer_id, offer)
    await notify_user(
        offer.get("fromUserId"),
        type="booking_offer_declined",
        title="Offer declined / प्रस्ताव अस्वीकृत",
        body=f"₹{int(offer['farePaise']) / 100:.0f} was declined for {booking.get('commodity') or booking.get('vehicleType', 'Trip')}",
        deepLink=_trip_link_for(offer.get("fromUserId"), booking_id, booking.get("transporterId")),
    )
    return offer


@router.post("/bookings/{booking_id}/offers/{offer_id}/counter", status_code=201)
async def counter_booking_offer(
    booking_id: str,
    offer_id: str,
    body: BookingOfferCounterRequest,
    uid: str = Depends(_viewer),
):
    """The counterparty answers with their own number: the old offer is marked
    countered and a fresh pending offer with the flipped role begins the next
    round."""
    booking = await _get_booking(booking_id)
    offer = await _get_pending_offer(booking_id, offer_id)
    await _assert_offer_party(booking, [offer], uid)
    _assert_offer_counterparty(offer, uid)
    if offer.get("status") != "pending":
        _error(409, "OFFER_NOT_PENDING", f"cannot counter a {offer.get('status')} offer")
    current_round = int(booking.get("offerRound") or offer.get("round") or 0)
    if current_round >= OFFER_MAX_ROUNDS:
        _error(409, "OFFER_ROUND_LIMIT", f"negotiation is capped at {OFFER_MAX_ROUNDS} rounds")
    current_round += 1
    from_role = _counterparty_role(offer)
    counter = {
        "offerId": f"ofr_{uuid.uuid4().hex[:10]}",
        "bookingId": booking_id,
        "fromRole": from_role,
        "fromUserId": uid,
        "toUserId": offer.get("fromUserId"),
        "farePaise": int(body.farePaise),
        "message": body.message,
        "round": current_round,
        "status": "pending",
        "counterToOfferId": offer_id,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    offer["status"] = "countered"
    offer["respondedAt"] = counter["createdAt"]
    await set_doc(_offer_path(booking_id), offer_id, offer)
    await set_doc(_offer_path(booking_id), counter["offerId"], counter)
    booking["offerRound"] = current_round
    await set_doc("transport_bookings", booking_id, booking)
    await notify_user(
        counter["toUserId"],
        type="booking_offer_countered",
        title="Counter offer / काउंटर प्रस्ताव",
        body=f"₹{body.farePaise / 100:.0f} proposed for {booking.get('commodity') or booking.get('vehicleType', 'Trip')} — round {current_round}",
        deepLink=_trip_link_for(counter["toUserId"], booking_id, booking.get("transporterId")),
    )
    return counter


# ==========================================
# 4. LOAD BOARD / LOAD MARKETPLACE (लोड बाज़ार)
# ==========================================

# Fields that must never leave the backend on load-board / load-detail
# surfaces — the farmer's phone/WhatsApp unlock only when they accept a bid.
_LOAD_PRIVATE_FIELDS = ("farmerPhone", "contactReveal")


def _load_public_view(load: dict, *, owner: bool = False) -> dict:
    """Load-board projection: contact details are revealed to the load owner
    only (and even then only once a bid is accepted — the contactReveal block
    is attached by accept_load_bid). Everyone else gets the demand fields."""
    if owner:
        return load
    return {k: v for k, v in load.items() if k not in _LOAD_PRIVATE_FIELDS}


@router.get("/loads")
async def list_open_loads(
    crop: str | None = None,
    pickup: str | None = None,
    drop: str | None = None,
    vehicleType: str | None = None,
    pickupDate: str | None = None,
    minQuantity: float | None = None,
    maxQuantity: float | None = None,
    urgent: bool | None = None,
    matchingFleet: bool = False,
    uid: str = Depends(_viewer),
):
    loads = await query("transport_loads", [], limit=500)

    loads = [ld for ld in loads if ld.get("status") == "open"]
    if crop:
        loads = [ld for ld in loads if crop.lower() in ld.get("crop", "").lower()]
    if pickup:
        loads = [ld for ld in loads if pickup.lower() in ld.get("pickupLocation", "").lower()]
    if drop:
        loads = [ld for ld in loads if drop.lower() in ld.get("dropLocation", "").lower()]
    if vehicleType:
        # A vehicle-type filter also surfaces "Any suitable vehicle" requests —
        # a fleet vehicle of that type can carry them too.
        loads = [
            ld for ld in loads
            if vehicleType.lower() in (ld.get("preferredVehicleType") or "").lower()
            or (ld.get("preferredVehicleType") or "").strip().lower() in ("any", "any suitable vehicle")
        ]
    if pickupDate:
        loads = [ld for ld in loads if str(ld.get("pickupDate", "")) >= pickupDate]
    if minQuantity is not None:
        loads = [ld for ld in loads if float(ld.get("quantityQuintals") or 0) >= minQuantity]
    if maxQuantity is not None:
        loads = [ld for ld in loads if float(ld.get("quantityQuintals") or 0) <= maxQuantity]
    if urgent is not None:
        loads = [ld for ld in loads if bool(ld.get("urgent", False)) == urgent]
    if matchingFleet:
        # Only loads the caller's verified fleet can actually carry: a load
        # with no vehicle preference matches everything; a preferred type
        # matches a fleet vehicle of the same type (or a bigger one).
        my_vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=1000)
        my_types = {(v.get("vehicleType") or "").lower() for v in my_vehicles if v.get("active", True)}
        my_max_capacity = max(
            (float(v.get("capacityTonnes") or 0) for v in my_vehicles), default=0.0
        )

        def _fleet_matches(ld: dict) -> bool:
            pref = (ld.get("preferredVehicleType") or "").lower()
            if pref and pref not in ("any", "any suitable vehicle") and pref not in my_types:
                return False
            return float(ld.get("quantityQuintals") or 0) * 0.1 <= my_max_capacity

        loads = [ld for ld in loads if _fleet_matches(ld)]

    # Urgent loads pin to the top; within a tier, newest first.
    loads.sort(key=lambda x: (bool(x.get("urgent", False)), x.get("createdAt", "")), reverse=True)
    return {"data": [_load_public_view(ld) for ld in loads], "total": len(loads)}


# Direct-connect terms: one versioned text shown at every connection moment
# (posting a load, applying on a load, and the pre-reveal confirmation when the
# farmer selects a transporter). Every acceptance is audited.
TERMS_VERSION = "dc-1.0"
DIRECT_CONNECT_TERMS_TEXT = (
    "Agrovercity only connects farmers and transporters. It does not collect or "
    "guarantee trip payments and is not a party to their transport arrangement. "
    "Fare, payment, loading, cargo condition, delivery, loss, and disputes are "
    "solely between the farmer and transporter. Verify the other party, vehicle, "
    "documents, and commercial terms before proceeding."
)


async def _record_terms_acceptance(
    uid: str,
    accepted_for: str,  # "load" | "bid" | "contactReveal"
    *,
    load_id: str | None = None,
    booking_id: str | None = None,
) -> dict:
    """Append-only audit of a direct-connect terms acceptance."""
    doc = {
        "id": f"ta_{uuid.uuid4().hex[:12]}",
        "userId": uid,
        "termsVersion": TERMS_VERSION,
        "acceptedAt": datetime.now(timezone.utc).isoformat(),
        "acceptedFor": accepted_for,
        "loadId": load_id,
        "bookingId": booking_id,
    }
    await set_doc("terms_acceptances", doc["id"], doc)
    return doc


def _build_open_load(uid: str, user: dict, fields: dict, doc_id: str | None = None) -> dict:
    return {
        "id": doc_id or f"load_{uuid.uuid4().hex[:10]}",
        "userId": uid,
        "farmerName": user.get("name", "किसान"),
        "farmerPhone": user.get("phone", ""),
        **fields,
        "status": "open",
        "bidsCount": 0,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }


# Quintals → tonnes conversion for capacity checks (1 quintal = 0.1 tonne).
QUINTAL_TO_TONNE = 0.1
ANY_VEHICLE = "Any"


def _normalize_vehicle_preference(preferred: str | None) -> str | None:
    """None / 'Any' / 'Any suitable vehicle' all normalize to None (no
    preference); a specific catalog type is returned verbatim."""
    if not preferred:
        return None
    cleaned = preferred.strip()
    if not cleaned or cleaned.lower() in ("any", "any suitable vehicle"):
        return None
    return cleaned


async def _validate_vehicle_preference(
    vehicle_type: str | None, *, required_tonnes: float | None = None
) -> str | None:
    """Validate a preferred vehicle type for open loads and load templates.

    Returns the canonical catalog name to persist, or None for no preference
    ("Any" / empty / "Any suitable vehicle"). When the type names a catalog
    entry the entry's canonical name wins and, for loads, the one-trip
    capacity guard runs. When the type is NOT on the rate card we only refuse
    if the card has ever been seeded — an empty `vehicle_catalog` collection
    (seed_vehicle_catalog.py never run) accepts the type as-is, because
    rejecting every load/template until an admin seeds the card served nobody
    (live incident 2026-12-24: both create endpoints 400'd UNKNOWN_VEHICLE_TYPE
    for every value, incl. "Any"/omitted on templates)."""
    preferred = _normalize_vehicle_preference(vehicle_type)
    if preferred is None:
        return None
    entry = await _catalog_entry(preferred)
    if entry is None:
        if await _vehicle_catalog():
            _error(
                422,
                "UNKNOWN_VEHICLE_TYPE",
                "unknown vehicle type",
                {"preferredVehicleType": "unknown type"},
            )
        return preferred
    if required_tonnes is not None:
        # Block an impossible booking up front: the preferred vehicle must be
        # able to carry the whole quantity in one trip (multi-trip is not
        # supported by the trip model — never imply that it is).
        capacity = float(entry.get("capacityTonnes") or 0)
        if capacity > 0 and required_tonnes > capacity + 1e-9:
            _error(
                422,
                "VEHICLE_CAPACITY_INSUFFICIENT",
                f"{preferred} carries {capacity}T but the load needs {required_tonnes:g}T in one trip",
                {"preferredVehicleType": f"capacity {capacity}T < required {required_tonnes:g}T"},
            )
    return entry.get("type", preferred)


@router.post("/loads", status_code=201)
async def post_open_load(
    body: OpenLoadCreateRequest,
    uid: str = Depends(_booker),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    if not body.termsAccepted:
        _error(422, "TERMS_REQUIRED", "accept the direct-connect terms to post this load")

    # Optional Idempotency-Key (rule 7): a client retry after a timeout or a
    # lost response replays the original load instead of posting a duplicate.
    # Same key with a materially different payload is rejected as a conflict.
    from app.services import idempotency

    idem_scope = f"loads.create.{uid}"
    request_hash = None
    doc_id = None
    if idempotency_key:
        request_hash = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
        record = await idempotency.lookup(idem_scope, idempotency_key)
        if record is not None:
            if record.get("payloadHash") and record["payloadHash"] != request_hash:
                _error(409, "IDEMPOTENCY_CONFLICT", "this Idempotency-Key was already used for a different load")
            return record["response"]
        doc_id = f"load_idem_{hashlib.sha256(f'{uid}:{idempotency_key}'.encode()).hexdigest()[:16]}"

    # Option B — produce-lot prefill: the lot must belong to the caller and its
    # crop/quantity/pickup ground-truth comes from the server-side lot doc;
    # client-sent copies of those fields are ignored when sourceLotId is set.
    crop = body.crop
    quantity = body.quantityQuintals
    pickup_location = body.pickupLocation
    source_lot_id = None
    if body.sourceLotId:
        lot = await get_doc("market_lots", body.sourceLotId)
        if lot is None or lot.get("farmerId") != uid:
            _error(404, "LOT_NOT_FOUND", "produce lot not found", {"sourceLotId": "lot not found or not yours"})
        if lot.get("status") not in ("open", "sold"):
            _error(409, "LOT_NOT_OPEN", "this produce lot cannot be linked to a transport load")
        crop = lot.get("crop", crop)
        quantity = lot.get("quantityQuintals", quantity)
        village = lot.get("village") or ""
        district = lot.get("district") or ""
        if village or district:
            pickup_location = ", ".join(p for p in (village, district) if p)
        source_lot_id = lot["id"]

    if not crop or not str(crop).strip():
        _error(422, "CROP_REQUIRED", "crop / commodity is required", {"crop": "required"})
    if quantity is None or float(quantity) <= 0:
        _error(422, "QUANTITY_REQUIRED", "quantity in quintals must be positive", {"quantityQuintals": "must be positive"})

    # Schedule must be in the future — a same-day pickup earlier in the day is
    # still allowed when no explicit time was given.
    try:
        pickup_day = datetime.fromisoformat(str(body.pickupDate)).date()
    except ValueError:
        _error(422, "INVALID_PICKUP_DATE", "pickup date must be a valid ISO date", {"pickupDate": "invalid date"})
    today = datetime.now(timezone.utc).date()
    if pickup_day < today:
        _error(422, "PICKUP_IN_PAST", "pickup date cannot be in the past", {"pickupDate": "pick a future date"})

    preferred = await _validate_vehicle_preference(
        body.preferredVehicleType, required_tonnes=float(quantity) * QUINTAL_TO_TONNE
    )

    user = await get_user(uid)
    doc = _build_open_load(uid, user, {
        "pickupLocation": pickup_location,
        "dropLocation": body.dropLocation,
        "crop": crop,
        "quantityQuintals": quantity,
        "packaging": body.packaging,
        "perishable": body.perishable,
        "preferredVehicleType": preferred or ANY_VEHICLE,
        "pickupDate": body.pickupDate,
        "pickupTime": body.pickupTime,
        "targetFare": body.targetFare,
        "notes": body.notes,
        "urgent": body.urgent,
        "pickupLat": body.pickupLat,
        "pickupLng": body.pickupLng,
        "sourceLotId": source_lot_id,
        "insurance": await _insurance_block(body.insuranceOptIn, body.declaredValuePaisa),
    }, doc_id=doc_id)
    match_info = await transport_match.score_transport_match(doc, ctx=uid)
    doc["noshowRisk"] = match_info.get("noshow_risk", 0.05)
    doc["fit"] = match_info.get("fit", 0.7)
    if idempotency_key:
        doc["requestHash"] = request_hash
        # Deterministic doc id: a concurrent twin that already committed wins —
        # adopt its load instead of writing a second one. The check sits right
        # before the write so no await can interleave between them.
        existing = await get_doc("transport_loads", doc["id"])
        if existing is not None:
            if existing.get("requestHash") and existing["requestHash"] != request_hash:
                _error(409, "IDEMPOTENCY_CONFLICT", "this Idempotency-Key was already used for a different load")
            await idempotency.store(idem_scope, idempotency_key, existing, request_hash)
            return existing
    await set_doc("transport_loads", doc["id"], doc)
    await _record_terms_acceptance(uid, "load", load_id=doc["id"])
    if doc.get("urgent"):
        await _notify_urgent_load_nearby(doc)
    if idempotency_key:
        await idempotency.store(idem_scope, idempotency_key, doc, request_hash)
    return doc


async def _notify_urgent_load_nearby(load: dict):
    """Urgent load with a geo point: ping each verified, available vehicle
    owner within 50 km once (deduped per owner, not per vehicle)."""
    lat = load.get("pickupLat")
    lng = load.get("pickupLng")
    if lat is None or lng is None:
        return
    today = datetime.now(timezone.utc).date().isoformat()
    vehicles = await query("vehicles", [], limit=1000)
    notified_owners: set[str] = set()
    for vehicle in vehicles:
        if not vehicle.get("active", True):
            continue
        if not _vehicle_available_on(vehicle, today, today):
            continue
        if not await _vehicle_docs_verified(vehicle):
            continue
        anchor = _vehicle_anchor_point(vehicle)
        if anchor is None:
            continue
        road_km = _haversine_km(lat, lng, float(anchor["lat"]), float(anchor["lng"])) * ROAD_FACTOR
        if road_km > URGENT_LOAD_NOTIFY_RADIUS_KM:
            continue
        owner = vehicle.get("ownerId")
        if owner and owner not in notified_owners:
            notified_owners.add(owner)
    for owner in notified_owners:
        await notify_user(
            owner,
            type="urgent_load_nearby",
            title="Urgent load nearby / आस-पास तुरंत लोड",
            body=(
                f"{load.get('crop', 'Load')} — {load.get('quantityQuintals', '')} Q "
                f"from {load.get('pickupLocation', '')} on {load.get('pickupDate', '')}"
            ),
            urgent=True,
        )


def _contact_of(user: dict) -> dict:
    """Direct-connect contact block (same shape as produce-lot leads): phone +
    WhatsApp digits revealed only when the load owner accepts the bid."""
    phone = user.get("phone") or ""
    whatsapp = user.get("whatsapp") or phone

    def digits(value: str | None) -> str | None:
        d = "".join(ch for ch in str(value or "") if ch.isdigit())
        return d or None

    return {
        "name": (user.get("name") or "").strip().split(" ")[0],
        "fullName": user.get("name") or "",
        "village": user.get("village", ""),
        "district": user.get("district", ""),
        "phone": phone,
        "phoneDigits": digits(phone),
        "whatsappDigits": digits(whatsapp),
    }


def _trip_link_for(user_id: str, booking_id: str, transporter_id: str | None = None) -> str:
    """Persona-correct trip deep link: transporters land on the logistics hub
    trip page, everyone else (farmer/seller booker) on the farmer transport
    detail page. The legacy /dashboard/p/transport prefix has no real route."""
    if transporter_id is not None and user_id == transporter_id:
        return f"/transporter/trips/{booking_id}"
    return f"/farmer/transport/{booking_id}"


def _bid_public_view(bid: dict) -> dict:
    """Anonymized bid for every surface except the accepted one — the
    transporter's phone/WhatsApp stay hidden until the load owner accepts."""
    if bid.get("status") == "accepted":
        return bid
    return {k: v for k, v in bid.items() if k not in ("transporterPhone", "transporterContact")}


@router.post("/loads/{load_id}/bid", status_code=201)
async def submit_load_bid(load_id: str, body: LoadBidRequest, uid: str = Depends(_transporter)):
    load = await get_doc("transport_loads", load_id)
    if load is None:
        _error(404, "LOAD_NOT_FOUND", "open load not found")
    if load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", "load is no longer open for bidding")

    user = await get_user(uid)
    if not body.termsAccepted:
        _error(422, "TERMS_REQUIRED", "accept the terms & conditions to apply on this load")
    # MPIN step-up (same contract as produce/demand leads): only enforced when
    # this account has an MPIN on file.
    if user.get("mpinHash"):
        if not body.mpin:
            _error(401, "WRONG_MPIN", "mpin is required to apply on this load")
        if not verify_mpin(body.mpin, user["mpinHash"]):
            _error(401, "WRONG_MPIN", "incorrect MPIN")

    # Required KYC status: an explicitly failed/blocked KYC disqualifies a
    # transporter from the load board. Absent/pending/verified KYC stays
    # eligible — the direct-connect model does not hard-gate bidding on a
    # review step (vehicles are self-declared; doc validity is checked below).
    kyc_status = str(user.get("kycStatus") or user.get("kyc_status") or "").lower()
    if kyc_status in ("failed", "rejected", "blocked", "suspended"):
        _error(403, "KYC_REQUIRED", "complete transporter KYC to apply on loads")

    # One active application per transporter per load — the transporter can
    # withdraw and re-quote instead of stacking duplicates.
    existing_bids = await query(f"transport_loads/{load_id}/bids", [("transporterId", "==", uid)], limit=100)
    if any(b.get("status") == "pending" for b in existing_bids):
        _error(409, "DUPLICATE_BID", "you already have an active application on this load — withdraw it to quote again")

    # Vehicle-availability gate: a bid must attach an active vehicle the
    # transporter owns that is free on the load's pickup date. Vehicles are
    # self-declared (no review); only expired documents block a bid.
    vehicle_no = body.vehicleNo
    if body.vehicleId:
        vehicle = await _own_vehicle(body.vehicleId, uid)
        if vehicle.get("active", True) is False:
            _error(409, "VEHICLE_INACTIVE", "this vehicle is inactive", {"vehicleId": "vehicle is inactive"})
        if not await _vehicle_docs_verified(vehicle):
            _error(
                422,
                "VEHICLE_NOT_VERIFIED",
                "vehicle documents are not verified or are expired",
                {"vehicleId": "documents not verified or expired"},
            )
        pickup_date = str(load.get("pickupDate") or "")
        today = datetime.now(timezone.utc).date().isoformat()
        if not _vehicle_available_on(vehicle, pickup_date, today):
            _error(
                409,
                "VEHICLE_NOT_AVAILABLE",
                f"this vehicle is not available on {pickup_date or 'the pickup date'}",
                {"vehicleId": "not available on the pickup date"},
            )
        # One-trip capacity check (1 quintal = 0.1 tonne): the quoted vehicle
        # must carry the whole load — the trip model has no multi-trip support,
        # so an under-capacity quote is rejected, not silently accepted.
        required_tonnes = float(load.get("quantityQuintals") or 0) * QUINTAL_TO_TONNE
        capacity = float(vehicle.get("capacityTonnes") or 0)
        if capacity > 0 and required_tonnes > capacity + 1e-9:
            _error(
                422,
                "VEHICLE_CAPACITY_INSUFFICIENT",
                f"this vehicle carries {capacity}T but the load needs {required_tonnes:g}T in one trip",
                {"vehicleId": f"capacity {capacity}T < required {required_tonnes:g}T"},
            )
        vehicle_no = vehicle_no or vehicle.get("registrationNo")

    await hit("load_bids", uid, 30, 60)
    plan = await effective_plan(uid, "transport")
    now = datetime.now(timezone.utc).isoformat()
    # Quote-comparison metadata for the farmer: genuine rating/trip count and
    # the quoted vehicle's capacity. No contact fields.
    rating_stats = user.get("transportRatingStats") or {}
    bid_doc = {
        "id": f"bid_{uuid.uuid4().hex[:10]}",
        "loadId": load_id,
        "transporterId": uid,
        "transporterName": user.get("name", "ट्रांसपोर्ट पार्टनर"),
        # Phone/WhatsApp intentionally NOT stored here — contact reveal happens
        # on acceptance (see accept_load_bid).
        "quotedFare": body.quotedFare,
        "vehicleId": body.vehicleId,
        "vehicleNo": vehicle_no,
        "vehicleCapacityTonnes": (vehicle or {}).get("capacityTonnes") if body.vehicleId else None,
        "transporterRating": rating_stats.get("avg"),
        "transporterTripsCompleted": rating_stats.get("count") or 0,
        "estimatedPickupTime": body.estimatedPickupTime,
        "notes": body.notes,
        "termsAcceptedAt": now,
        "termsVersion": TERMS_VERSION,
        "priority": (plan.get("tier") in ("pro", "enterprise")),
        "status": "pending",
        "createdAt": now,
    }
    await set_doc(f"transport_loads/{load_id}/bids", bid_doc["id"], bid_doc)
    await _record_terms_acceptance(uid, "bid", load_id=load_id)

    load["bidsCount"] = load.get("bidsCount", 0) + 1
    await set_doc("transport_loads", load_id, load)

    await send_fcm_to_user(
        load["userId"],
        "नया भाड़ा प्रस्ताव (Bid Received)",
        f"{bid_doc['transporterName']} ने ₹{body.quotedFare} का प्रस्ताव भेजा है",
        {"type": "bid_received", "loadId": load_id, "bidId": bid_doc["id"]},
    )
    await notify_user(
        load["userId"],
        type="load_bid_received",
        title="New vehicle application / नया वाहन आवेदन",
        body=(
            f"{bid_doc['transporterName']} applied for your {load.get('crop', 'load')} load — "
            f"₹{body.quotedFare} ({vehicle_no or 'vehicle to be assigned'}). Accept to reveal contact."
        ),
        deepLink="/farmer/transport",
    )
    return _bid_public_view(bid_doc)


@router.post("/loads/{load_id}/decline")
async def decline_open_load(load_id: str, body: LoadDeclineRequest, uid: str = Depends(_transporter)):
    """Transporter rejects a farmer booking request. The farmer is notified in
    real time (in-app + push) and the load drops out of THIS transporter's
    board/inbox — it stays open for everyone else."""
    load = await get_doc("transport_loads", load_id)
    if load is None:
        _error(404, "LOAD_NOT_FOUND", "open load not found")
    if load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", "load is no longer open for applications")

    user = await get_user(uid)
    # Idempotent: a second decline from the same transporter returns the first.
    index = await get_doc("transport_load_declines", uid) or {"loadIds": []}
    if load_id in (index.get("loadIds") or []):
        return {"id": None, "loadId": load_id, "alreadyDeclined": True}

    doc = {
        "id": f"decline_{uuid.uuid4().hex[:10]}",
        "loadId": load_id,
        "transporterId": uid,
        "transporterName": user.get("name", "ट्रांसपोर्ट पार्टनर"),
        "reason": (body.reason or "").strip() or None,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"transport_loads/{load_id}/declines", doc["id"], doc)
    index["loadIds"] = list(index.get("loadIds") or []) + [load_id]
    index["userId"] = uid
    await set_doc("transport_load_declines", uid, index)

    reason_txt = f" Reason: {doc['reason']}" if doc["reason"] else ""
    await send_fcm_to_user(
        load["userId"],
        "ट्रांसपोर्टर ने अनुरोध अस्वीकार किया (Request Declined)",
        f"{doc['transporterName']} ने आपके {load.get('crop', 'load')} लोड ({load.get('pickupLocation', '—')} → {load.get('dropLocation', '—')}) का अनुरोध अस्वीकार किया।{reason_txt}",
        {"type": "load_declined", "loadId": load_id},
    )
    await notify_user(
        load["userId"],
        type="load_declined",
        title="Booking request declined / बुकिंग अनुरोध अस्वीकृत",
        body=(
            f"{doc['transporterName']} declined your {load.get('crop', 'load')} request "
            f"({load.get('pickupLocation', '—')} → {load.get('dropLocation', '—')}).{reason_txt} "
            "Other transporters can still apply."
        ),
        deepLink="/farmer/transport",
    )
    return doc


@router.get("/loads/declines/mine")
async def my_load_declines(uid: str = Depends(_transporter)):
    """Load ids this transporter declined — the board/inbox hides them."""
    index = await get_doc("transport_load_declines", uid) or {"loadIds": []}
    ids: list[str] = []
    for load_id in index.get("loadIds") or []:
        load = await get_doc("transport_loads", load_id)
        if load and load.get("status") == "open":
            ids.append(load_id)
    return {"data": ids, "total": len(ids)}


@router.get("/loads/mine")
async def list_my_loads(uid: str = Depends(_booker)):
    """Load owner's demand desk: my posted loads with the applications
    (bids) attached — contact details only on the accepted application."""
    loads = await query("transport_loads", [("userId", "==", uid)], limit=500)
    loads.sort(key=lambda x: x.get("createdAt", ""), reverse=True)
    out = []
    for load in loads:
        bids = await query(f"transport_loads/{load['id']}/bids", [], limit=100)
        bids.sort(key=lambda b: (b.get("quotedFare", 0), not b.get("priority", False)))
        out.append({**load, "bids": [_bid_public_view(b) for b in bids]})
    return {"data": out, "total": len(out)}


@router.get("/loads/my-bids")
async def list_my_load_bids(uid: str = Depends(_transporter)):
    """Transporter's application tracker: my bids across the board, each with
    the load summary and — once the farmer accepts — the farmer's contact."""
    loads = await query("transport_loads", [], limit=500)
    mine = []
    for load in loads:
        bids = await query(f"transport_loads/{load['id']}/bids", [("transporterId", "==", uid)], limit=100)
        for bid in bids:
            entry = {
                **_bid_public_view(bid),
                "load": {
                    "id": load["id"],
                    "crop": load.get("crop", ""),
                    "pickupLocation": load.get("pickupLocation", ""),
                    "dropLocation": load.get("dropLocation", ""),
                    "pickupDate": load.get("pickupDate", ""),
                    "quantityQuintals": load.get("quantityQuintals"),
                    "status": load.get("status"),
                },
            }
            if bid.get("status") == "accepted":
                farmer = await get_user(load.get("userId", "")) or {}
                entry["contactReveal"] = {
                    "farmer": _contact_of(farmer),
                    "bookingId": load.get("acceptedBookingId"),
                    "revealedAt": bid.get("updatedAt"),
                }
            mine.append(entry)
    mine.sort(key=lambda b: b.get("createdAt", ""), reverse=True)
    return {"data": mine, "total": len(mine)}


@router.get("/loads/{load_id}/bids")
async def list_load_bids(load_id: str, uid: str = Depends(_viewer)):
    load = await get_doc("transport_loads", load_id)
    if load is None:
        _error(404, "LOAD_NOT_FOUND", "open load not found")
    bids = await query(f"transport_loads/{load_id}/bids", [], limit=100)
    # Bid privacy (D3): the load owner (and platform admins) see every bid;
    # anyone else only ever sees their own applications — competing quotes and
    # transporter identities are never exposed to unrelated users.
    user = await get_user(uid) or {}
    is_owner = load.get("userId") == uid
    is_admin = bool(user.get("isAdmin") or user.get("adminRole"))
    if not (is_owner or is_admin):
        bids = [b for b in bids if b.get("transporterId") == uid]
    # Priority load board (Pro): at equal fare, priority bids rank first.
    bids.sort(key=lambda b: (b.get("quotedFare", 0), not b.get("priority", False)))
    return {"loadId": load_id, "data": [_bid_public_view(b) for b in bids], "total": len(bids)}



class LoadBidCounterRequest(BaseModel):
    quotedFare: float
    notes: str | None = None


@router.post("/loads/{load_id}/bids/{bid_id}/counter")
async def counter_load_bid(
    load_id: str,
    bid_id: str,
    body: LoadBidCounterRequest,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    uid: str = Depends(_booker),
):
    """Load owner counters a transporter's bid — exactly one counter round per bid."""
    from app.services import idempotency

    if not idempotency_key:
        _error(400, "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required")
    load = await get_doc("transport_loads", load_id)
    if load is None or load.get("userId") != uid:
        _error(404, "LOAD_NOT_FOUND", "load not found or unauthorized")
    if load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", "load is no longer open for bidding")
    stored = await idempotency.replay(f"loads.{load_id}.bids.{bid_id}.counter", idempotency_key)
    if stored is not None:
        return stored
    bid = await get_doc(f"transport_loads/{load_id}/bids", bid_id)
    if bid is None:
        _error(404, "BID_NOT_FOUND", "bid not found")
    if bid.get("status") != "pending":
        _error(409, "BID_NOT_PENDING", "only a pending bid can be countered")
    if bid.get("counter"):
        _error(422, "COUNTER_LIMIT_REACHED", "this bid has already been countered once")
    bid["counter"] = {
        "quotedFare": body.quotedFare,
        "notes": body.notes,
        "by": uid,
        "at": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"transport_loads/{load_id}/bids", bid_id, bid)
    await idempotency.store(f"loads.{load_id}.bids.{bid_id}.counter", idempotency_key, bid)
    await send_fcm_to_user(
        bid["transporterId"],
        "काउंटर ऑफर (Counter Offer)",
        f"मालिक ने ₹{body.quotedFare} का काउंटर प्रस्ताव भेजा है",
        {"type": "bid_countered", "loadId": load_id, "bidId": bid_id},
    )
    return bid


@router.post("/loads/{load_id}/bids/{bid_id}/withdraw")
async def withdraw_load_bid(load_id: str, bid_id: str, uid: str = Depends(_transporter)):
    """Transporter pulls their pending application off the load. Allowed only
    while it is pending — once any bid is accepted the auction is over and no
    changes are permitted."""
    bid = await get_doc(f"transport_loads/{load_id}/bids", bid_id)
    if bid is None or bid.get("transporterId") != uid:
        _error(404, "BID_NOT_FOUND", "bid not found")
    if bid.get("status") != "pending":
        _error(409, "BID_NOT_PENDING", "only a pending application can be withdrawn")
    load = await get_doc("transport_loads", load_id)
    if load is None:
        _error(404, "LOAD_NOT_FOUND", "load not found")
    now = datetime.now(timezone.utc).isoformat()
    bid["status"] = "withdrawn"
    bid["updatedAt"] = now
    await set_doc(f"transport_loads/{load_id}/bids", bid_id, bid)
    load["bidsCount"] = max(0, int(load.get("bidsCount") or 0) - 1)
    await set_doc("transport_loads", load_id, load)
    await notify_user(
        load.get("userId"),
        type="load_bid_withdrawn",
        title="Application withdrawn / आवेदन वापस",
        body=f"A transporter withdrew their ₹{bid.get('quotedFare')} application on your {load.get('crop', 'load')} load.",
        deepLink="/farmer/transport",
    )
    return bid


@router.post("/loads/{load_id}/cancel")
async def cancel_open_load(load_id: str, body: RejectBookingRequest, uid: str = Depends(_booker)):
    """Farmer cancels an open requirement before accepting any quote. Pending
    bidders are notified and released; nothing else is touched — in particular
    this never affects direct transporter requests (they are bookings, not
    loads)."""
    load = await get_doc("transport_loads", load_id)
    if load is None or load.get("userId") != uid:
        _error(404, "LOAD_NOT_FOUND", "load not found or unauthorized")
    if load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", f"cannot cancel a {load.get('status')} load")
    now = datetime.now(timezone.utc).isoformat()
    load["status"] = "cancelled"
    load["cancellationReason"] = body.reason
    load["cancelledBy"] = uid
    load["cancelledAt"] = now
    await set_doc("transport_loads", load_id, load)
    bids = await query(f"transport_loads/{load_id}/bids", [], limit=100)
    for bid in bids:
        if bid.get("status") != "pending":
            continue
        bid["status"] = "rejected"
        bid["rejectReason"] = "load_cancelled"
        bid["updatedAt"] = now
        await set_doc(f"transport_loads/{load_id}/bids", bid["id"], bid)
        await notify_user(
            bid.get("transporterId"),
            type="load_cancelled",
            title="Load cancelled / लोड रद्द",
            body=(
                f"The {load.get('crop', 'load')} load ({load.get('pickupLocation', '')} → "
                f"{load.get('dropLocation', '')}) was cancelled by the farmer: {body.reason}"
            ),
            deepLink="/transporter/loads",
        )
    return load


@router.post("/loads/{load_id}/accept-bid")
async def accept_load_bid(load_id: str, body: AcceptLoadBidRequest, uid: str = Depends(_booker)):
    load = await get_doc("transport_loads", load_id)
    if load is None or load.get("userId") != uid:
        _error(404, "LOAD_NOT_FOUND", "load not found or unauthorized")
    if load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", "load is no longer open for bidding")
    # D4: an empty/blank bidId must never reach Firestore (unhandled
    # INVALID_ARGUMENT → 500 on the subcollection doc path).
    if not str(body.bidId or "").strip():
        _error(422, "VALIDATION_ERROR", "bidId is required", {"bidId": "required"})
    # Pre-reveal checkpoint: the farmer re-confirms the direct-connect terms
    # at the moment contacts are about to unlock.
    if not body.termsAccepted:
        _error(422, "TERMS_REQUIRED", "confirm the direct-connect terms to reveal contact details")
    farmer = await get_user(uid) or {}
    # MPIN step-up (same contract as bidding): only enforced when this account
    # has an MPIN on file. The plain MPIN is verified and never stored/logged.
    if farmer.get("mpinHash"):
        if not body.mpin:
            _error(401, "WRONG_MPIN", "mpin is required to confirm this application")
        if not verify_mpin(body.mpin, farmer["mpinHash"]):
            _error(401, "WRONG_MPIN", "incorrect MPIN")
    bid = await get_doc(f"transport_loads/{load_id}/bids", body.bidId)
    if bid is None:
        _error(404, "BID_NOT_FOUND", "bid not found")
    if bid.get("status") != "pending":
        _error(409, "BID_NOT_PENDING", "only a pending application can be accepted")
    await _assert_load_board_access(bid["transporterId"])
    # Revalidate the vehicle eligibility at acceptance time — the bid may be
    # hours old and the vehicle could have been deactivated, re-documented or
    # booked for the same day since.
    if bid.get("vehicleId"):
        vehicle = await _own_vehicle(bid["vehicleId"], bid["transporterId"])
        if vehicle.get("active", True) is False or not await _vehicle_docs_verified(vehicle):
            _error(409, "VEHICLE_NOT_VERIFIED", "the selected vehicle is no longer eligible")
        pickup_date = str(load.get("pickupDate") or "")
        today = datetime.now(timezone.utc).date().isoformat()
        if not _vehicle_available_on(vehicle, pickup_date, today):
            _error(409, "VEHICLE_NOT_AVAILABLE", "the selected vehicle is no longer available on the pickup date")

    # Double-acceptance guard: re-read the load inside the acceptance window
    # and refuse if another request already booked it (concurrent accepts).
    fresh_load = await get_doc("transport_loads", load_id)
    if fresh_load is None or fresh_load.get("status") != "open":
        _error(409, "LOAD_NOT_OPEN", "this load has already been booked")
    if fresh_load.get("acceptedBookingId"):
        _error(409, "ALREADY_BOOKED", "a booking already exists for this load")

    transporter = await get_user(bid["transporterId"]) or {}
    now_iso = datetime.now(timezone.utc).isoformat()
    # Direct-connect reveal (produce/vyapari parity): accepting the application
    # unlocks both sides' phone + WhatsApp; the trip itself is still tracked
    # in-app as a regular transport booking.
    contact_reveal = {
        "farmer": _contact_of(farmer),
        "transporter": _contact_of(transporter),
        "revealedAt": now_iso,
    }

    load["status"] = "booked"
    load["acceptedBidId"] = body.bidId
    load["contactReveal"] = contact_reveal
    await set_doc("transport_loads", load_id, load)

    booking_id = f"trb_{uuid.uuid4().hex[:12]}"
    booking_doc = {
        "id": booking_id,
        "userId": uid,
        "transporterId": bid["transporterId"],
        "vehicleType": load.get("preferredVehicleType", "Tata Ace"),
        "distanceKm": load.get("distanceKm", 50.0),
        "pickup": load["pickupLocation"],
        "drop": load["dropLocation"],
        "date": load["pickupDate"],
        "commodity": load["crop"],
        "weightQuintals": load["quantityQuintals"],
        "packaging": load["packaging"],
        "pickupTime": load.get("pickupTime"),
        "insurance": load.get("insurance"),
        "fare": int(round(bid["quotedFare"])),
        "status": "accepted",
        "vehicleId": bid.get("vehicleId"),
        "vehicleNo": bid.get("vehicleNo"),
        "driverName": transporter.get("name", ""),
        "driverPhone": transporter.get("phone", ""),
        "driverWhatsappDigits": contact_reveal["transporter"]["whatsappDigits"],
        "farmerPhone": farmer.get("phone", ""),
        "contactReveal": contact_reveal,
        # Direct-connect consent audit: the farmer's terms + MPIN confirmation
        # at this pre-reveal checkpoint (the transporter's is on their bid).
        "consent": {
            "termsAccepted": True,
            "termsVersion": TERMS_VERSION,
            "acceptedAt": now_iso,
            "acceptedBy": uid,
            "loadId": load_id,
            "bidId": body.bidId,
            "contactRevealedAt": now_iso,
        },
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "waypointsLog": [
            {
                "waypoint": "bid_accepted",
                "label": f"बोली स्वीकृत: ₹{bid['quotedFare']}",
                "time": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }
    await set_doc("transport_bookings", booking_id, booking_doc)

    # Point the load at its single booking — the double-acceptance guard reads
    # this field, so exactly one booking can ever exist per load.
    load["acceptedBookingId"] = booking_id
    await set_doc("transport_loads", load_id, load)

    bid["status"] = "accepted"
    bid["updatedAt"] = now_iso
    await set_doc(f"transport_loads/{load_id}/bids", body.bidId, bid)

    # Both sides are now on record for the contact reveal: the farmer just
    # re-confirmed above; the transporter's confirmation carries from their
    # bid-time acceptance.
    await _record_terms_acceptance(uid, "contactReveal", load_id=load_id, booking_id=booking_id)
    await _record_terms_acceptance(bid["transporterId"], "contactReveal", load_id=load_id, booking_id=booking_id)

    # Sibling pending applications lose the auction (produce-offer parity).
    siblings = await query(f"transport_loads/{load_id}/bids", [], limit=100)
    for sib in siblings:
        if sib["id"] == body.bidId or sib.get("status") != "pending":
            continue
        sib["status"] = "rejected"
        sib["rejectReason"] = "load_fulfilled"
        sib["updatedAt"] = now_iso
        await set_doc(f"transport_loads/{load_id}/bids", sib["id"], sib)
        await notify_user(
            sib.get("transporterId"),
            type="load_bid_rejected",
            title="Application declined / आवेदन मना",
            body=(
                f"Your ₹{sib.get('quotedFare')} application on the {load.get('crop', 'load')} load "
                "was declined — the farmer accepted another transporter."
            ),
            deepLink="/transporter/loads",
        )

    await send_fcm_to_user(
        bid["transporterId"],
        "बोली स्वीकृत! (Bid Accepted)",
        f"आपकी ₹{bid['quotedFare']} की बोली स्वीकृत हुई। ट्रिप तैयार है।",
        {"type": "booking_confirmed", "bookingId": booking_id},
    )
    await notify_user(
        bid["transporterId"],
        type="booking_confirmed",
        title="Application accepted / आवेदन स्वीकार",
        body=(
            f"{contact_reveal['farmer']['name']} accepted your ₹{bid['quotedFare']} application for the "
            f"{load.get('crop', 'load')} load — phone & WhatsApp are now unlocked."
        ),
        deepLink=f"/transporter/trips/{booking_id}",
    )
    await _emit_pickup_reminder(bid["transporterId"], "transport", booking_doc, "won auction trip")
    room = await ensure_transport_room(booking_doc)
    if room:
        for party in (booking_doc["userId"], booking_doc["transporterId"]):
            await notify_user(
                party,
                type="chat_unlocked",
                title="Chat unlocked / चैट खुली",
                body=f"{booking_doc.get('commodity') or 'Trip'} — coordinate the pickup in-app",
                deepLink=f"/chat?room={room['id']}",
            )
    return {"booking": booking_doc, "load": load, "contactReveal": contact_reveal}


# ==========================================
# 5. LIVE GPS WAYPOINT TRACKING
# ==========================================

@router.post("/bookings/{booking_id}/location")
async def update_trip_location(booking_id: str, body: TripLocationUpdate, uid: str = Depends(_fleet_member)):
    booking = await _get_booking(booking_id)
    await _assert_trip_operator(booking, uid)
    now_iso = datetime.now(timezone.utc).isoformat()
    location_data = {
        "lat": body.lat,
        "lng": body.lng,
        "speedKmH": body.speedKmH,
        "heading": body.heading,
        "waypoint": body.waypoint,
        "waypointLabel": body.waypointLabel,
        "notes": body.notes,
        "updatedAt": now_iso,
    }
    booking["lastLocation"] = location_data

    waypoints = booking.get("waypointsLog", [])
    milestone_notified = False
    if body.waypoint:
        waypoints.append({
            "waypoint": body.waypoint,
            "label": body.waypointLabel or body.waypoint,
            "lat": body.lat,
            "lng": body.lng,
            "time": now_iso,
        })
        booking["waypointsLog"] = waypoints
        # Notify the farmer only for meaningful milestones (not every position ping).
        if body.waypoint in ("at_pickup", "loaded", "unloading"):
            milestone_notified = True

    await set_doc("transport_bookings", booking_id, booking)
    if milestone_notified:
        await notify_user(
            booking["userId"],
            type="trip_milestone",
            title="Trip update / यात्रा अपडेट",
            body=f"{body.waypointLabel or body.waypoint} — {booking.get('commodity') or booking.get('vehicleType', 'Trip')}",
            deepLink=f"/farmer/transport/{booking_id}",
        )
    return {"bookingId": booking_id, "location": location_data}


@router.get("/bookings/{booking_id}/location")
async def get_trip_location(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    # Live GPS, driver identity and phone are private trip details — only the
    # booking parties (and the fleet's drivers) may track them.
    await _assert_booking_reader(booking, uid)
    last_loc = booking.get("lastLocation") or {
        "lat": 19.9975,
        "lng": 73.7898,
        "speedKmH": 48.0,
        "heading": 120.0,
        "waypoint": "in_transit",
        "waypointLabel": "हाईवे पर गतिशील (In Transit)",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
    }
    return {
        "bookingId": booking_id,
        "status": booking.get("status"),
        "route": f"{booking.get('pickup')} ➔ {booking.get('drop')}",
        "vehicleNo": booking.get("vehicleNo", "—"),
        "driverName": booking.get("driverName", "चालक"),
        "driverPhone": booking.get("driverPhone", ""),
        "currentLocation": last_loc,
        "waypoints": booking.get("waypointsLog", []),
        "estimatedMinutesLeft": max(int(booking.get("distanceKm", 30) * 1.5), 15),
    }


@router.get("/bookings/{booking_id}/route")
async def get_booking_route(booking_id: str, uid: str = Depends(_viewer)):
    """Pickup→drop road route. Provider-backed when a Google key is set,
    haversine fallback otherwise; cached on the booking doc under routeCache
    (legs are not persisted)."""
    booking = await _get_booking(booking_id)
    await _assert_booking_reader(booking, uid)
    pickup = booking.get("pickupGeo")
    drop = booking.get("dropGeo")
    if not pickup or not drop:
        _error(
            422,
            "GEO_REQUIRED",
            "this booking has no pickup/drop coordinates; rebook with coords to see the route",
        )
    coords_key = hashlib.sha256(
        f"{pickup['lat']},{pickup['lng']};{drop['lat']},{drop['lng']}".encode()
    ).hexdigest()
    fields = ("provider", "distanceKm", "durationMin", "polyline", "bounds")
    cached = booking.get("routeCache")
    if cached and cached.get("coordsKey") == coords_key:
        return {**{k: cached.get(k) for k in fields}, "legs": [], "bookingId": booking_id, "coordsKey": coords_key}
    try:
        route = await get_geo().route(pickup, drop)
    except GeoProviderError as exc:
        _error(502, "GEO_PROVIDER_ERROR", str(exc))
    booking["routeCache"] = {
        **{k: route.get(k) for k in fields},
        "computedAt": datetime.now(timezone.utc).isoformat(),
        "coordsKey": coords_key,
    }
    await set_doc("transport_bookings", booking_id, booking)
    return {**route, "bookingId": booking_id, "coordsKey": coords_key}


# ==========================================
# 6. DIGITAL BILTY / LORRY RECEIPT (LR) & WEIGHBRIDGE
# ==========================================

@router.get("/bookings/{booking_id}/bilty")
async def get_digital_bilty(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    await _assert_booking_reader(booking, uid)
    fare = booking.get("fare", 0)
    weighbridge = booking.get("weighbridgeSlip") or {
        "slipNo": f"DK-{booking_id[-6:].upper()}",
        "weighbridgeName": "श्री गणेश धर्मकांटा, पिंपलगाव",
        "tareWeightKg": 1420.0,
        "grossWeightKg": 3950.0,
        "netWeightKg": 2530.0,
        "recordedAt": booking.get("createdAt"),
    }

    lr_doc = {
        "lrNumber": f"LR-{datetime.now(timezone.utc).year}-{booking_id[-8:].upper()}",
        "bookingId": booking_id,
        "date": booking.get("date"),
        "consignor": {
            "name": "किसान / विक्रेता",
            "location": booking.get("pickup"),
            "contact": "+91 98234 56789",
        },
        "consignee": {
            "name": "मंडी आढ़ती / खरीदार",
            "destination": booking.get("drop"),
            "contact": "+91 98901 23456",
        },
        "vehicleDetails": {
            "vehicleType": booking.get("vehicleType"),
            "vehicleNo": booking.get("vehicleNo") or "MH-15-AB-1234",
            "driverName": booking.get("driverName") or "कैलाश गायकवाड़",
            "driverPhone": booking.get("driverPhone") or "+91 94222 11002",
        },
        "goods": {
            "commodity": booking.get("commodity") or "कृषि उपज (Agri Produce)",
            "weightQuintals": booking.get("weightQuintals") or 25.3,
            "packaging": booking.get("packaging") or "Gunny Bags / Crates",
            "declaredValue": int(fare * 8),
        },
        "freightCharges": {
            "grossFare": fare,
            "loadingLabor": 300,
            "detentionChargePaisa": int((booking.get("detention") or {}).get("totalChargePaisa") or 0),
            "advancePaid": int(fare * 0.4),
            "balancePayable": int(fare * 0.6) + 300 + int((booking.get("detention") or {}).get("totalChargePaisa") or 0) / 100,
        },
        "insurance": booking.get("insurance"),
        "weighbridgeSlip": weighbridge,
        "qrVerificationCode": f"AGRO-TMS-VERIFY-{booking_id}",
        "terms": "कृषि उपज परिवहन नियमावली अनुसार माल की सुरक्षा सुनिश्चित है।",
    }
    return lr_doc


async def _trip_receipt(booking_id: str) -> dict:
    """Shared receipt payload for the JSON and PDF download endpoints."""
    booking = await _get_booking(booking_id)
    if booking.get("farePaise"):
        fare_paisa = int(booking["farePaise"])
    else:
        fare_paisa = int(round(float(booking.get("fare") or 0) * 100))
    farmer = {}
    transporter = {}
    if booking.get("userId"):
        farmer = await get_user(booking["userId"]) or {}
    if booking.get("transporterId"):
        transporter = await get_user(booking["transporterId"]) or {}
    return {
        "platform": "Agrovercity",
        "receiptNo": booking_id,
        "date": booking.get("date"),
        "issuedAt": datetime.now(timezone.utc).isoformat(),
        "status": booking.get("status"),
        "farmerId": booking.get("userId"),
        "transporterId": booking.get("transporterId"),
        "farmerName": farmer.get("name") or booking.get("userId") or "-",
        "transporterName": transporter.get("name") or booking.get("transporterId") or "-",
        "vehicleType": booking.get("vehicleType"),
        "vehicleNo": booking.get("vehicleNo"),
        "pickup": booking.get("pickup"),
        "drop": booking.get("drop"),
        "farePaisa": fare_paisa,
        "settlement": "Fare settled directly between farmer and transporter",
        "verificationCode": f"AGRO-TMS-VERIFY-{booking_id}",
    }


def _assert_booking_party(booking: dict, uid: str):
    if uid not in (booking.get("userId"), booking.get("transporterId")):
        _error(403, "FORBIDDEN", "only a booking party can download this receipt")


@router.get("/bookings/{booking_id}/receipt")
async def get_trip_receipt(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    _assert_booking_party(booking, uid)
    return await _trip_receipt(booking_id)


@router.get("/bookings/{booking_id}/receipt.pdf")
async def get_trip_receipt_pdf(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    _assert_booking_party(booking, uid)
    path = reports.build_trip_receipt_pdf(await _trip_receipt(booking_id))
    with open(path, "rb") as handle:
        content = handle.read()
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="receipt-{booking_id}.pdf"'},
    )


@router.post("/bookings/{booking_id}/weighbridge")
async def record_weighbridge_slip(booking_id: str, body: WeighbridgeSlipRequest, uid: str = Depends(_transporter)):
    booking = await _get_booking(booking_id)
    net_weight = body.netWeightKg or (body.grossWeightKg - body.tareWeightKg)
    slip_doc = {
        "slipNo": body.slipNo,
        "weighbridgeName": body.weighbridgeName,
        "tareWeightKg": body.tareWeightKg,
        "grossWeightKg": body.grossWeightKg,
        "netWeightKg": net_weight,
        "slipPhotoUrl": body.slipPhotoUrl,
        "notes": body.notes,
        "recordedAt": datetime.now(timezone.utc).isoformat(),
    }
    booking["weighbridgeSlip"] = slip_doc
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": "weighbridge",
        "label": f"धर्मकांटा वजन पर्ची: {net_weight} kg",
        "time": datetime.now(timezone.utc).isoformat(),
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    await notify_user(
        booking["userId"],
        type="weighbridge_recorded",
        title="Weighbridge slip / वेब्रिज स्लिप",
        body=f"Net {net_weight} kg recorded for {booking.get('commodity') or booking.get('vehicleType', 'Trip')}",
        deepLink=f"/farmer/transport/{booking_id}",
    )
    return slip_doc


# ==========================================
# 7. TRIP EXPENSES & NET PROFIT LEDGER
# ==========================================

@router.post("/bookings/{booking_id}/expenses", status_code=201)
async def add_trip_expense(booking_id: str, body: TripExpenseRequest, uid: str = Depends(_transporter)):
    await _get_booking(booking_id)
    doc = {
        "id": f"exp_{uuid.uuid4().hex[:10]}",
        "bookingId": booking_id,
        "category": body.category,
        "amount": body.amount,
        "notes": body.notes,
        "receiptPhotoUrl": body.receiptPhotoUrl,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"transport_bookings/{booking_id}/expenses", doc["id"], doc)
    return doc


@router.get("/bookings/{booking_id}/expenses")
async def get_trip_expenses(booking_id: str, uid: str = Depends(_transporter)):
    booking = await _get_booking(booking_id)
    await _assert_trip_operator(booking, uid)
    expenses = await query(f"transport_bookings/{booking_id}/expenses", [], limit=100)
    gross_fare = float(booking.get("fare") or 0.0)
    total_expenses = sum(float(e.get("amount") or 0.0) for e in expenses)
    # Direct-connect: the platform takes no commission on the fare, so the
    # trip P&L is fare + detention − expenses.
    detention_paisa = int((booking.get("detention") or {}).get("totalChargePaisa") or 0)
    detention_rupees = round(detention_paisa / 100, 2)
    net_profit = round(gross_fare + detention_rupees - total_expenses, 2)

    return {
        "bookingId": booking_id,
        "grossFare": gross_fare,
        "detentionChargePaisa": detention_paisa,
        "detentionCharge": detention_rupees,
        "totalExpenses": total_expenses,
        "platformCommission": 0,
        "netProfit": net_profit,
        "expenses": expenses,
    }


# ==========================================
# 8. TMS PERFORMANCE ANALYTICS
# ==========================================

@router.get("/analytics")
async def get_transport_analytics(uid: str = Depends(_transporter)):
    await _plan_feature_guard(uid, "routeAnalytics")
    vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=100)
    active_vehicles = [v for v in vehicles if v.get("active", True)]
    bookings = await query("transport_bookings", [("transporterId", "==", uid)], limit=1000)
    completed = [b for b in bookings if b.get("status") == "delivered"]
    live = [b for b in bookings if b.get("status") in TRIP_LIVE_STATUSES]

    total_gross = sum(int(b.get("fare") or 0) for b in completed)
    total_km = sum(float(b.get("distanceKm") or 0) for b in completed)
    estimated_diesel = round(total_km * 14.5, 2)  # Avg ₹14.5/km fuel
    # Direct-connect: no platform commission, so net = gross − diesel.
    estimated_net = round(total_gross - estimated_diesel, 2)
    reputation = await _computed_reputation(uid, active_vehicles, bookings)

    return {
        "totalVehicles": len(active_vehicles),
        "totalTripsCompleted": len(completed),
        "activeTripsCount": len(live),
        "totalGrossRevenue": total_gross,
        "totalDistanceKm": round(total_km, 1),
        "estimatedDieselExpense": estimated_diesel,
        "estimatedNetProfit": max(estimated_net, 0.0),
        "fleetUtilizationRate": (
            reputation["fleetUtilization"]
            if reputation["fleetUtilization"] is not None
            else (85.5 if active_vehicles else 0.0)
        ),
        "onTimeDeliveryPct": (
            reputation["onTimePct"] if reputation["onTimePct"] is not None else 98.2
        ),
        "averageRating": reputation["rating"] if reputation["rating"] is not None else 4.9,
    }


@router.get("/ai-insights")
async def get_transport_ai_insights(uid: str = Depends(_transporter)):
    """Rule-based insights computed from the caller's own bookings and fleet
    (no external AI call). Plan-gated exactly like /transport/analytics."""
    await _plan_feature_guard(uid, "routeAnalytics")
    bookings = await query("transport_bookings", [("transporterId", "==", uid)], limit=1000)
    vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=100)
    delivered = [b for b in bookings if b.get("status") == "delivered"]
    now = datetime.now(timezone.utc)

    # Route demand: pickup→drop pairs ranked by earnings.
    route_map: dict[str, dict] = {}
    for booking in delivered:
        route = f"{booking.get('pickup') or '?'} ➔ {booking.get('drop') or '?'}"
        row = route_map.setdefault(route, {"route": route, "count": 0, "earningsPaise": 0})
        row["count"] += 1
        row["earningsPaise"] += _fare_paisa(booking)
    route_demand = sorted(
        route_map.values(), key=lambda r: r["earningsPaise"], reverse=True
    )[:5]

    # Earnings trend over the last 6 complete months including the current one;
    # a booking counts in its scheduled month (date/pickupTime, createdAt fallback).
    month_index = now.year * 12 + (now.month - 1)
    trend = {f"{(month_index - i) // 12}-{(month_index - i) % 12 + 1:02d}": 0 for i in range(5, -1, -1)}

    def _booking_month(booking: dict) -> str | None:
        raw = str(booking.get("date") or "")[:7]
        if len(raw) == 7 and raw[4] == "-":
            return raw
        parsed = _parse_iso(booking.get("pickupTime")) or _parse_iso(booking.get("createdAt"))
        return f"{parsed.year}-{parsed.month:02d}" if parsed else None

    for booking in delivered:
        month = _booking_month(booking)
        if month in trend:
            trend[month] += _fare_paisa(booking)
    earnings_trend = [{"month": m, "earningsPaise": v} for m, v in trend.items()]

    # Utilization / idle days for the current month: a day with any non-cancelled
    # trip (any lifecycle step) counts as active.
    this_month = f"{now.year}-{now.month:02d}"
    active_days = {
        str(b.get("date") or "")
        for b in bookings
        if b.get("status") != "cancelled" and str(b.get("date") or "").startswith(this_month)
    }
    active_days.discard("")
    days_elapsed = now.day
    utilization_pct = round(min(len(active_days) / days_elapsed, 1.0) * 100, 1)
    idle_days = days_elapsed - len(active_days)

    suggestions: list[str] = []
    total_earnings = sum(r["earningsPaise"] for r in route_demand)
    if route_demand and total_earnings:
        top = route_demand[0]
        share = round(top["earningsPaise"] / total_earnings * 100)
        if share >= 50 and len(route_demand) > 1:
            suggestions.append(
                f"{top['route']} alone brings {share}% of your earnings — one mandi disruption "
                "would hit hard, so line up a second lane."
            )
        # Empty backhaul: repeated one-way trips with no delivered reverse leg.
        reverse_count = sum(
            1
            for b in delivered
            if _places_match(str(b.get("pickup") or ""), top["route"].split(" ➔ ")[-1])
            and _places_match(str(b.get("drop") or ""), top["route"].split(" ➔ ")[0])
        )
        if top["count"] >= 2 and reverse_count == 0:
            suggestions.append(
                f"You run {top['route']} repeatedly and always return empty — check the load board "
                "for a backhaul before the return leg."
            )
        # Pricing vs platform fare trends on delivered trips with distance.
        own_rates = [
            _fare_paisa(b) / float(b["distanceKm"])
            for b in delivered
            if float(b.get("distanceKm") or 0) > 0
        ]
        platform_bookings = await query("transport_bookings", [("status", "==", "delivered")], limit=1000)
        platform_rates = [
            _fare_paisa(b) / float(b["distanceKm"])
            for b in platform_bookings
            if float(b.get("distanceKm") or 0) > 0
        ]
        if own_rates and platform_rates:
            own_avg = sum(own_rates) / len(own_rates)
            platform_avg = sum(platform_rates) / len(platform_rates)
            if own_avg < platform_avg * 0.95:
                suggestions.append(
                    f"Your average ₹{own_avg / 100:.2f}/km sits below the platform average "
                    f"₹{platform_avg / 100:.2f}/km — quote higher on the next bid."
                )
    for vehicle in vehicles:
        if not vehicle.get("active", True):
            continue
        for field, label in _DOC_EXPIRY_FIELDS:
            raw = vehicle.get(field)
            if not raw:
                continue
            try:
                expires = datetime.fromisoformat(str(raw))
            except ValueError:
                continue
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            days_left = (expires.date() - now.date()).days
            if 0 <= days_left <= 30:
                suggestions.append(
                    f"Renew the {label} for {vehicle.get('registrationNo', 'your vehicle')} "
                    f"within {days_left} day(s) — expired documents block trip acceptance."
                )
    if 0 < utilization_pct < 40:
        suggestions.append(
            f"Fleet utilization is {utilization_pct}% this month — add available dates or bid on more open loads."
        )
    if idle_days >= 10:
        suggestions.append(
            f"No trips on {idle_days} day(s) this month — the load board shows demand on those routes."
        )
    # Pad with evergreen rules so the payload always carries 3-6 suggestions.
    evergreen = [
        "Bid on open loads within 50 km of your home base to cut empty running.",
        "Keep KYC and vehicle documents current to stay eligible for priority loads.",
        "Quote detention charges for waits beyond the free grace window.",
    ]
    for tip in evergreen:
        if len(suggestions) >= 3:
            break
        if tip not in suggestions:
            suggestions.append(tip)
    suggestions = suggestions[:6]

    return {
        "routeDemand": route_demand,
        "earningsTrend": earnings_trend,
        "utilizationPct": utilization_pct,
        "idleDays": idle_days,
        "suggestions": suggestions,
    }


@router.get("/dashboard")
async def transporter_dashboard(uid: str = Depends(_transporter)):
    """Home-screen summary (instructions.md WS-02 step 12): today's trips with
    status, new job requests, fleet availability/location, earnings today/this
    week (integer paisa), next settlement, document expiries, and return-load
    matches on today's routes."""
    today = datetime.now(timezone.utc).date()
    today_iso = today.isoformat()
    week_start = (today - timedelta(days=6)).isoformat()

    bookings = await query("transport_bookings", [], limit=1000)
    vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=1000)
    vehicle_ids = {v["id"] for v in vehicles}

    mine = [
        b for b in bookings
        if b.get("transporterId") == uid or b.get("vehicleId") in vehicle_ids
    ]
    today_trips_raw = [b for b in mine if b.get("date") == today_iso]
    today_trips = [
        {
            "id": b["id"],
            "pickup": b.get("pickup"),
            "drop": b.get("drop"),
            "status": b.get("status"),
            "vehicleNo": b.get("vehicleNo"),
        }
        for b in today_trips_raw
    ]

    jobs = [
        {
            "id": b["id"],
            "pickup": b.get("pickup"),
            "drop": b.get("drop"),
            "vehicleType": b.get("vehicleType"),
            "date": b.get("date"),
            "fare": b.get("fare"),
        }
        for b in bookings
        if b.get("status") == "requested"
    ]

    delivered = [b for b in mine if b.get("status") == "delivered"]
    earnings_today_paisa = sum(
        int(b.get("fare") or 0) for b in delivered if b.get("date") == today_iso
    ) * 100
    earnings_week_paisa = sum(
        int(b.get("fare") or 0) for b in delivered if str(b.get("date") or "") >= week_start
    ) * 100

    on_trip = {
        b["vehicleId"]: b for b in mine
        if b.get("vehicleId") and b.get("status") in TRIP_LIVE_STATUSES
    }
    fleet = [
        {
            "id": v["id"],
            "registrationNo": v.get("registrationNo"),
            "vehicleType": v.get("vehicleType"),
            "docStatus": v.get("docStatus"),
            "availableToday": today_iso in (v.get("availableDates") or []),
            "onTripId": on_trip[v["id"]]["id"] if v["id"] in on_trip else None,
            "lastLocation": on_trip[v["id"]].get("lastLocation") if v["id"] in on_trip else None,
        }
        for v in vehicles
        if v.get("active", True)
    ]

    now = datetime.now(timezone.utc)
    doc_expiries = []
    for v in vehicles:
        for field, label in _DOC_EXPIRY_FIELDS:
            raw = v.get(field)
            if not raw:
                continue
            try:
                expires = datetime.fromisoformat(str(raw))
            except ValueError:
                continue
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            doc_expiries.append({
                "vehicleId": v["id"],
                "registrationNo": v.get("registrationNo"),
                "doc": field,
                "label": label,
                "expiry": expires.isoformat(),
                "daysLeft": (expires.date() - now.date()).days,
            })
    doc_expiries.sort(key=lambda d: d["daysLeft"])

    return_loads = []
    for trip in [b for b in today_trips_raw if b.get("status") in ("enRoute", "delivered")]:
        matches = await _match_return_loads(trip)
        return_loads.append({"tripId": trip["id"], "matches": matches})

    return {
        "todayTrips": today_trips,
        "newJobRequests": {"count": len(jobs), "data": jobs[:10]},
        "fleet": fleet,
        "earningsTodayPaisa": earnings_today_paisa,
        "earningsWeekPaisa": earnings_week_paisa,
        "documentExpiries": doc_expiries,
        "returnLoads": return_loads,
    }


# ==========================================
# 9. TRIP REPORTS (support cases — direct-connect, no funds held)
# ==========================================

# Valid report kinds; anything else is coerced to "other".
TRIP_REPORT_KINDS = ("damage", "payment", "behaviour", "other")


def _dispute_participant(booking: dict, uid: str):
    if uid not in (booking.get("userId"), booking.get("transporterId")):
        _error(403, "FORBIDDEN", "only the booking parties can access this report")


@router.post("/bookings/{booking_id}/reports", status_code=201)
async def create_trip_report(
    booking_id: str,
    body: TripReportRequest,
    uid: str = Depends(_viewer),
):
    """Either party files a report/support case (damage, payment issue,
    behaviour, other). Agrovercity holds no trip funds, so a report is a
    support follow-up record — there is no claim amount and no refund."""
    booking = await _get_booking(booking_id)
    _dispute_participant(booking, uid)
    kind = body.kind if body.kind in TRIP_REPORT_KINDS else "other"
    doc = {
        "id": f"rpt_{uuid.uuid4().hex[:10]}",
        "bookingId": booking_id,
        "kind": kind,
        "photos": body.photos,
        "note": body.note,
        "status": "open",
        "createdBy": uid,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"transport_bookings/{booking_id}/reports", doc["id"], doc)
    other = booking.get("transporterId") if uid == booking.get("userId") else booking.get("userId")
    if other:
        await notify_user(
            other,
            type="trip_report_opened",
            title="Trip report / यात्रा रिपोर्ट",
            body=f"A {kind} report was filed on booking {booking_id}",
            deepLink=_trip_link_for(other, booking_id, booking.get("transporterId")),
        )
    return doc


@router.get("/bookings/{booking_id}/reports")
async def list_trip_reports(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    _dispute_participant(booking, uid)
    reports_docs = await query(f"transport_bookings/{booking_id}/reports", [], limit=100)
    reports_docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return {"bookingId": booking_id, "data": reports_docs, "total": len(reports_docs)}


@router.post("/bookings/{booking_id}/reports/{report_id}/resolve")
async def resolve_trip_report(
    booking_id: str,
    report_id: str,
    body: TripReportResolveRequest,
    claims: dict = Depends(admin_action("RESOLVE_TRANSPORT_DISPUTE")),
):
    """Admin-consumable resolution lane; the phase-07 console UI drives this.
    Resolution is a support outcome only — the platform never holds or moves
    trip money."""
    await _get_booking(booking_id)
    report = await get_doc(f"transport_bookings/{booking_id}/reports", report_id)
    if report is None:
        _error(404, "REPORT_NOT_FOUND", "report not found")
    if report.get("status") != "open":
        _error(409, "REPORT_NOT_OPEN", f"report is {report.get('status')}")
    report["status"] = "resolved"
    report["resolution"] = body.resolution
    report["resolvedBy"] = claims["uid"]
    report["resolvedAt"] = datetime.now(timezone.utc).isoformat()
    await set_doc(f"transport_bookings/{booking_id}/reports", report_id, report)
    return report


# ==========================================
# 10. RETURN-LOAD MATCHING (T8, deterministic)
# ==========================================

async def _match_return_loads(trip: dict) -> list[dict]:
    """Open loads whose pickup is near the trip's drop district and whose pickup
    date falls inside the return window. Deterministic query — the WS-06 M16
    brief ranks these matches later."""
    drop = str(trip.get("drop") or "")
    trip_date = str(trip.get("date") or "")
    window_end = ""
    if trip_date:
        try:
            trip_day = datetime.fromisoformat(trip_date).date()
            window_end = (trip_day + timedelta(days=RETURN_LOAD_WINDOW_DAYS)).isoformat()
        except ValueError:
            trip_date = ""
    loads = await query("transport_loads", [], limit=500)
    matches = []
    for load in loads:
        if load.get("status") != "open":
            continue
        if not _places_match(str(load.get("pickupLocation") or ""), drop):
            continue
        pickup_date = str(load.get("pickupDate") or "")
        if trip_date and (pickup_date < trip_date or pickup_date > window_end):
            continue
        matches.append(load)
    matches.sort(key=lambda x: x.get("pickupDate", ""))
    return await transport_match.rank_return_loads(trip, matches)


@router.get("/trips/{trip_id}/return-loads")
async def list_return_loads(trip_id: str, uid: str = Depends(_transporter)):
    """Open loads near the trip's drop district inside the return window."""
    trip = await _get_booking(trip_id)
    if uid != trip.get("transporterId"):
        _error(403, "FORBIDDEN", "only the assigned transporter can view return loads")
    if trip.get("status") not in ("enRoute", "delivered"):
        _error(409, "TRIP_NOT_ACTIVE", "return loads unlock once the trip is underway")
    matches = await _match_return_loads(trip)
    return {"tripId": trip_id, "data": matches, "total": len(matches)}


# ==========================================
# 11. FLEET DRIVER SUB-ACCOUNTS (T9)
# ==========================================

class DriverCreateRequest(BaseModel):
    name: str
    phone: str | None = None


@router.post("/drivers", status_code=201)
async def create_driver(body: DriverCreateRequest, uid: str = Depends(_transporter)):
    """Create a fleet driver sub-account scoped to this transporter (Pro tier).
    Drivers operate assigned trips (milestones/location pings) but can never
    read settlements — the settlements router enforces that independently."""
    await _plan_feature_guard(uid, "driverSubAccounts")
    doc = {
        "id": f"drv_{uuid.uuid4().hex[:10]}",
        "linkedProfiles": ["driver"],
        "primaryProfile": "driver",
        "activeProfile": "driver",
        "name": body.name,
        "phone": body.phone or "",
        "fleetOwnerId": uid,
        "active": True,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc("users", doc["id"], doc)
    return doc


@router.get("/drivers")
async def list_drivers(uid: str = Depends(_transporter)):
    drivers = await query("users", [], limit=1000)
    mine = [d for d in drivers if d.get("fleetOwnerId") == uid and _is_driver(d)]
    return {"data": mine, "total": len(mine)}


# ==========================================
# 13. DETENTION / WAITING CHARGES (FT-2)
# ==========================================

WAITING_PHASES = ("pickup", "drop")
WAITING_ALLOWED_STATUS = {
    # vehicle physically at the pickup stop during these steps; load not ready
    "pickup": ("accepted", "arrivedPickup", "loading", "enRoute"),
    # vehicle waiting to unload at the mandi during these steps
    "drop": ("enRoute", "reachedDestination", "unloading"),
}


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


async def _refresh_detention_summary(booking_id: str) -> dict:
    events = await query(f"transport_bookings/{booking_id}/waiting_events", [], limit=200)
    summary = {"pickupChargePaisa": 0, "dropChargePaisa": 0, "totalChargePaisa": 0, "totalMinutes": 0}
    for event in events:
        if not event.get("endedAt"):
            continue
        charge = int(event.get("chargePaisa") or 0)
        summary[f"{event['phase']}ChargePaisa"] += charge
        summary["totalChargePaisa"] += charge
        summary["totalMinutes"] += int(event.get("minutes") or 0)
    booking = await _get_booking(booking_id)
    booking["detention"] = summary
    await set_doc("transport_bookings", booking_id, booking)
    return summary


@router.post("/bookings/{booking_id}/waiting")
async def log_waiting_event(
    booking_id: str,
    body: WaitingEventRequest,
    uid: str = Depends(_fleet_member),
):
    """Transporter taps start when the vehicle starts waiting, stop when it ends.
    Billable time = total − free grace, charged in 30-min slabs, hard-capped."""
    booking = await _get_booking(booking_id)
    await _assert_trip_operator(booking, uid)
    if body.phase not in WAITING_PHASES:
        _error(422, "UNKNOWN_WAITING_PHASE", "phase must be pickup or drop", {"phase": "pickup | drop"})
    if body.action not in ("start", "stop"):
        _error(422, "UNKNOWN_WAITING_ACTION", "action must be start or stop", {"action": "start | stop"})
    if booking.get("status") not in WAITING_ALLOWED_STATUS[body.phase]:
        _error(409, "WAITING_NOT_ALLOWED", f"cannot log {body.phase} waiting while {booking.get('status')}")

    events = await query(f"transport_bookings/{booking_id}/waiting_events", [], limit=200)
    open_event = next((e for e in events if e.get("phase") == body.phase and not e.get("endedAt")), None)
    now = _parse_iso(body.at) or datetime.now(timezone.utc)

    if body.action == "start":
        if open_event:
            _error(409, "WAITING_ALREADY_OPEN", f"{body.phase} waiting already open")
        event = {
            "id": f"wait_{uuid.uuid4().hex[:10]}",
            "bookingId": booking_id,
            "phase": body.phase,
            "startedAt": now.isoformat(),
            "startedBy": uid,
        }
        await set_doc(f"transport_bookings/{booking_id}/waiting_events", event["id"], event)
        waypoints = booking.get("waypointsLog", [])
        waypoints.append({
            "waypoint": f"waiting_{body.phase}_start",
            "label": f"प्रतीक्षा शुरू ({body.phase})",
            "time": now.isoformat(),
        })
        booking["waypointsLog"] = waypoints
        await set_doc("transport_bookings", booking_id, booking)
        return event

    if not open_event:
        _error(409, "WAITING_NOT_OPEN", f"no open {body.phase} waiting to stop")
    started_at = _parse_iso(open_event.get("startedAt")) or now
    minutes = max(int((now - started_at).total_seconds() // 60), 0)
    config = await _transport_detention()
    billable = max(0, minutes - int(config["freeMinutes"]))
    slabs = -(-billable // 30)  # ceil division
    charge_paisa = min(slabs * int(config["ratePer30MinPaisa"]), int(config["maxChargePaisa"]))

    open_event["endedAt"] = now.isoformat()
    open_event["minutes"] = minutes
    open_event["billableMinutes"] = billable
    open_event["chargePaisa"] = charge_paisa
    await set_doc(f"transport_bookings/{booking_id}/waiting_events", open_event["id"], open_event)

    waypoints = booking.get("waypointsLog", [])
    waypoints.append({
        "waypoint": f"waiting_{body.phase}_end",
        "label": f"प्रतीक्षा समाप्त ({body.phase}): {minutes} मिनट · ₹{charge_paisa / 100:.0f}",
        "time": now.isoformat(),
    })
    booking["waypointsLog"] = waypoints
    await set_doc("transport_bookings", booking_id, booking)
    detention = await _refresh_detention_summary(booking_id)

    await notify_user(
        booking["userId"],
        type="detention_recorded",
        title="Waiting charges / प्रतीक्षा शुल्क",
        body=f"{body.phase}: {minutes} min waited · ₹{charge_paisa / 100:.0f} detention added to the trip",
        deepLink=f"/farmer/transport/{booking_id}",
    )
    return {"event": open_event, "detention": detention}


# ==========================================
# 14. TWO-WAY RATINGS (FT-3)
# ==========================================

FARMER_RATING_TAGS = (
    "load_ready_on_time",
    "accurate_weight",
    "good_communication",
    "delayed_loading",
    "load_not_as_described",
)


@router.post("/bookings/{booking_id}/rate-farmer", status_code=201)
async def rate_farmer(booking_id: str, body: FarmerRatingRequest, uid: str = Depends(_transporter)):
    """The assigned transporter rates the shipper after POD — Porter-style
    two-way reputation. One rating per trip; aggregates onto the farmer doc."""
    booking = await _get_booking(booking_id)
    if booking.get("transporterId") != uid:
        _error(403, "FORBIDDEN", "only the assigned transporter can rate this farmer")
    if booking.get("status") != "delivered":
        _error(409, "ILLEGAL_TRANSITION", f"cannot rate a {booking.get('status')} trip")
    if booking.get("farmerRating"):
        _error(409, "ALREADY_RATED", "this trip already has a farmer rating")
    tags = [t for t in body.tags if t in FARMER_RATING_TAGS]
    rating_doc = {
        "rating": body.rating,
        "review": body.review,
        "tags": tags,
        "raterId": uid,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(f"transport_bookings/{booking_id}/farmer_rating", "rating", rating_doc)
    booking["farmerRating"] = rating_doc
    # Mirror into the shared "ratings" collection (same collection the
    # received-ratings endpoint reads) so GET /transport/ratings/given can
    # list it; providerId is the rated farmer, so the transporter's own
    # received-ratings aggregate is untouched.
    await set_doc(
        "ratings",
        f"rat_{booking_id}",
        {
            "id": f"rat_{booking_id}",
            "bookingKind": "transport",
            "bookingId": booking_id,
            "stars": body.rating,
            "comment": body.review,
            "tags": tags,
            "raterId": uid,
            "providerId": booking.get("userId"),
            "createdAt": rating_doc["createdAt"],
        },
    )
    await set_doc("transport_bookings", booking_id, booking)

    farmer_id = booking.get("userId")
    farmer = (await get_user(farmer_id)) or {}
    stats = farmer.get("farmerRatingStats") or {"count": 0, "sum": 0, "average": None, "tags": {}}
    stats["count"] = int(stats.get("count") or 0) + 1
    stats["sum"] = int(stats.get("sum") or 0) + body.rating
    stats["average"] = round(stats["sum"] / stats["count"], 2)
    tag_counts = stats.get("tags") or {}
    for tag in tags:
        tag_counts[tag] = int(tag_counts.get(tag) or 0) + 1
    stats["tags"] = tag_counts
    farmer["farmerRatingStats"] = stats
    await set_doc("users", farmer_id, farmer)
    return {"bookingId": booking_id, "rating": rating_doc, "farmerRatingStats": stats}


@router.get("/farmers/{farmer_id}/reputation")
async def farmer_reputation(farmer_id: str, uid: str = Depends(_transporter)):
    """Shipper reputation visible to transporters weighing a bid (no contact
    data — aggregate stats only)."""
    user = await get_user(farmer_id)
    if user is None:
        _error(404, "NOT_FOUND", "farmer not found")
    return {
        "farmerId": farmer_id,
        "name": user.get("name"),
        "farmerRatingStats": user.get("farmerRatingStats")
        or {"count": 0, "sum": 0, "average": None, "tags": {}},
    }


# ==========================================
# 15. FAVORITE TRANSPORTERS & ONE-TAP REBOOK (FT-4)
# ==========================================

@router.post("/favorites/{transporter_id}")
async def toggle_favorite_transporter(
    transporter_id: str,
    body: FavoriteToggleRequest,
    uid: str = Depends(_booker),
):
    """Farmer pins a transporter they trust (post-trip card → 'book again').
    Deterministic set/delete — safe to retry."""
    target = await get_user(transporter_id)
    if target is None or "transport" not in (target.get("linkedProfiles") or []):
        _error(404, "NOT_FOUND", "transporter not found")
    ref = f"users/{uid}/transport_favorites"
    if not body.favorited:
        await delete_doc(ref, transporter_id)
        return {"favorited": False, "transporterId": transporter_id}
    doc = {
        "transporterId": transporter_id,
        "name": target.get("name", "ट्रांसपोर्ट पार्टनर"),
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc(ref, transporter_id, doc)
    return {"favorited": True, "favorite": doc}


@router.get("/favorites")
async def list_favorite_transporters(uid: str = Depends(_booker)):
    docs = await query(f"users/{uid}/transport_favorites", [], limit=100)
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return {"data": docs, "total": len(docs)}


@router.post("/bookings/{booking_id}/rebook", status_code=201)
async def rebook_trip(booking_id: str, body: RebookRequest, uid: str = Depends(_booker)):
    """One-tap rebook: clone a delivered/cancelled trip into a fresh requested
    booking. Fare is re-evaluated from the current catalog rates (no stale
    prices); the original trip id is kept as `rebookOf` for analytics."""
    original = await _get_booking(booking_id)
    if original.get("userId") != uid:
        _error(403, "FORBIDDEN", "only the original booker can rebook this trip")
    if original.get("status") not in ("delivered", "cancelled"):
        _error(409, "ILLEGAL_TRANSITION", f"cannot rebook from {original.get('status')}")
    vt = await _vehicle_type(original["vehicleType"])
    fare = vt["baseFare"] + vt["perKmRate"] * original["distanceKm"]
    doc = {
        "id": f"trb_{uuid.uuid4().hex[:12]}",
        "userId": uid,
        "vehicleType": original["vehicleType"],
        "distanceKm": original["distanceKm"],
        "pickup": original["pickup"],
        "drop": original["drop"],
        "date": body.date,
        "pickupTime": body.pickupTime or original.get("pickupTime"),
        "timeWindowMinutes": body.timeWindowMinutes or original.get("timeWindowMinutes"),
        "commodity": original.get("commodity"),
        "weightQuintals": original.get("weightQuintals"),
        "packaging": original.get("packaging"),
        "notes": body.notes if body.notes is not None else original.get("notes"),
        "fare": int(round(fare)),
        "status": "requested",
        "rebookOf": booking_id,
        "vehicleId": None,
        "vehicleNo": None,
        "driverName": None,
        "driverPhone": None,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "waypointsLog": [
            {
                "waypoint": "booking_created",
                "label": "पुनः बुकिंग पंजीकृत हुई",
                "time": datetime.now(timezone.utc).isoformat(),
            }
        ],
    }
    match_info = await transport_match.score_transport_match(doc, ctx=uid)
    doc["noshowRisk"] = match_info.get("noshow_risk", 0.05)
    doc["fit"] = match_info.get("fit", 0.7)
    await set_doc("transport_bookings", doc["id"], doc)
    if doc.get("pickupTime"):
        await _emit_pickup_reminder(uid, "farmer", doc, "your rebooked load")
    return doc


# ==========================================
# 16. LOAD TEMPLATES & REPEAT BOOKINGS (FT-5, spec F12)
# ==========================================

@router.post("/load-templates", status_code=201)
async def create_load_template(body: LoadTemplateRequest, uid: str = Depends(_booker)):
    """Farmer saves a repeatable load (the weekly Nashik→Vashi mandi run).
    Vehicle type is optional — "Any"/empty means no preference (the previous
    unconditional catalog lookup 400'd UNKNOWN_VEHICLE_TYPE even with the
    field omitted; live incident 2026-12-24)."""
    preferred = await _validate_vehicle_preference(body.preferredVehicleType)
    doc = {
        "id": f"tmpl_{uuid.uuid4().hex[:10]}",
        "userId": uid,
        **body.model_dump(),
        "preferredVehicleType": preferred,
        "useCount": 0,
        "createdAt": datetime.now(timezone.utc).isoformat(),
    }
    await set_doc("transport_load_templates", doc["id"], doc)
    return doc


@router.get("/load-templates")
async def list_load_templates(uid: str = Depends(_booker)):
    docs = await query("transport_load_templates", [("userId", "==", uid)], limit=100)
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return {"data": docs, "total": len(docs)}


@router.delete("/load-templates/{template_id}")
async def delete_load_template(template_id: str, uid: str = Depends(_booker)):
    template = await get_doc("transport_load_templates", template_id)
    if template is None or template.get("userId") != uid:
        _error(404, "TEMPLATE_NOT_FOUND", "load template not found")
    await delete_doc("transport_load_templates", template_id)
    return {"ok": True}


@router.post("/load-templates/{template_id}/repeat", status_code=201)
async def repeat_load_template(
    template_id: str,
    body: LoadTemplateRepeatRequest,
    uid: str = Depends(_booker),
):
    """Instantiate the template as a fresh open load for a new date — the
    season's fare can be overridden without editing the template."""
    template = await get_doc("transport_load_templates", template_id)
    if template is None or template.get("userId") != uid:
        _error(404, "TEMPLATE_NOT_FOUND", "load template not found")
    user = await get_user(uid)
    doc = _build_open_load(uid, user, {
        "pickupLocation": template["pickupLocation"],
        "dropLocation": template["dropLocation"],
        "crop": template["crop"],
        "quantityQuintals": template["quantityQuintals"],
        "packaging": template.get("packaging", "Gunny Bags"),
        "perishable": template.get("perishable", False),
        "preferredVehicleType": template.get("preferredVehicleType") or "",
        "pickupDate": body.pickupDate,
        "pickupTime": body.pickupTime,
        "targetFare": body.targetFare if body.targetFare is not None else template["targetFare"],
        "notes": template.get("notes"),
        "templateId": template_id,
        "insurance": await _insurance_block(
            template.get("insuranceOptIn", False), template.get("declaredValuePaisa")
        ),
    })
    match_info = await transport_match.score_transport_match(doc, ctx=uid)
    doc["noshowRisk"] = match_info.get("noshow_risk", 0.05)
    doc["fit"] = match_info.get("fit", 0.7)
    await set_doc("transport_loads", doc["id"], doc)

    template["useCount"] = int(template.get("useCount") or 0) + 1
    await set_doc("transport_load_templates", template_id, template)
    return doc


# ==========================================
# 17. TRIP SHARING — VIEW-ONLY LINK (FT-7)
# ==========================================

TRIP_SHARE_TTL_HOURS = 48


def _share_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/bookings/{booking_id}/share")
async def create_trip_share(booking_id: str, uid: str = Depends(_viewer)):
    """Booking party mints a view-only tracking link for family / the mandi
    agent. Only the token hash is stored; re-sharing rotates the token."""
    booking = await _get_booking(booking_id)
    if uid not in (booking.get("userId"), booking.get("transporterId")):
        _error(403, "FORBIDDEN", "only a booking party can share this trip")
    if booking.get("status") == "cancelled":
        _error(409, "ILLEGAL_TRANSITION", "a cancelled trip cannot be shared")

    existing = await query("trip_shares", [("bookingId", "==", booking_id)], limit=50)
    for doc in existing:
        if doc.get("createdBy") == uid and not doc.get("revoked"):
            doc["revoked"] = True
            await set_doc("trip_shares", doc["id"], doc)

    token = secrets.token_urlsafe(16)
    expires_at = (datetime.now(timezone.utc) + timedelta(hours=TRIP_SHARE_TTL_HOURS)).isoformat()
    doc = {
        "id": _share_hash(token),
        "bookingId": booking_id,
        "createdBy": uid,
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "expiresAt": expires_at,
        "revoked": False,
    }
    await set_doc("trip_shares", doc["id"], doc)
    return {"token": token, "url": f"/transport/shared/{token}", "expiresAt": expires_at}


@router.delete("/bookings/{booking_id}/share")
async def revoke_trip_share(booking_id: str, uid: str = Depends(_viewer)):
    booking = await _get_booking(booking_id)
    if uid not in (booking.get("userId"), booking.get("transporterId")):
        _error(403, "FORBIDDEN", "only a booking party can revoke this share")
    shares = await query("trip_shares", [("bookingId", "==", booking_id)], limit=50)
    revoked = 0
    for doc in shares:
        if doc.get("createdBy") == uid and not doc.get("revoked"):
            doc["revoked"] = True
            await set_doc("trip_shares", doc["id"], doc)
            revoked += 1
    return {"ok": True, "revoked": revoked}


@router.get("/shared/{token}")
async def view_shared_trip(token: str):
    """Public, login-free view of a shared trip — sanitized: route, status,
    vehicle plate, driver name, last location ping and recent milestones.
    No fares, no phone numbers, no user ids (spec compliance by construction)."""
    share = await get_doc("trip_shares", _share_hash(token))
    if share is None or share.get("revoked"):
        _error(404, "SHARE_NOT_FOUND", "share link not found or revoked")
    try:
        expires_at = datetime.fromisoformat(share["expiresAt"])
    except (KeyError, ValueError):
        _error(404, "SHARE_NOT_FOUND", "share link not found or revoked")
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) >= expires_at:
        _error(410, "SHARE_EXPIRED", "share link has expired")

    booking = await get_doc("transport_bookings", share["bookingId"])
    if booking is None:
        _error(404, "SHARE_NOT_FOUND", "share link not found or revoked")
    enroute = booking.get("status") in ("enRoute", "reachedDestination", "unloading")
    return {
        "bookingId": booking["id"],
        "status": booking.get("status"),
        "route": {"pickup": booking.get("pickup"), "drop": booking.get("drop")},
        "commodity": booking.get("commodity"),
        "vehicleType": booking.get("vehicleType"),
        "vehicleNo": booking.get("vehicleNo"),
        "driverName": booking.get("driverName"),
        "currentLocation": booking.get("lastLocation"),
        "waypoints": [
            {"waypoint": w.get("waypoint"), "label": w.get("label"), "time": w.get("time")}
            for w in (booking.get("waypointsLog") or [])[-20:]
        ],
        "estimatedMinutesLeft": (
            max(int(booking.get("distanceKm", 30) * 1.5), 15) if enroute else None
        ),
        "expiresAt": share["expiresAt"],
    }


# ==========================================
# 18. PLATFORM CREDIT LEDGER — PERSONAL VIEW (FT-8)
# ==========================================

@router.get("/ledger/mine")
async def my_ledger_entries(uid: str = Depends(_viewer)):
    """A user's ledger lines: penalties charged, compensation credited.
    S12-lite transparency until the payments module owns real balances."""
    entries = await query("platform_ledger", [("userId", "==", uid)], limit=200)
    entries.sort(key=lambda e: e.get("createdAt", ""), reverse=True)
    dues = (await get_user(uid) or {}).get("platformDuesPaisa") or 0
    credits = sum(
        int(e.get("amountPaisa") or 0)
        for e in entries
        if e.get("kind") == "transporter_compensation"
    )
    charges = sum(
        int(e.get("amountPaisa") or 0)
        for e in entries
        if e.get("kind") == "farmer_cancel_penalty"
    )
    return {
        "data": entries,
        "total": len(entries),
        "platformDuesPaisa": dues,
        "compensationEarnedPaisa": credits,
        "penaltiesChargedPaisa": charges,
    }


# ==========================================
# 19. NEARBY VEHICLES & INSTANT BOOKINGS
# ==========================================

NEARBY_SORTS = ("fare", "distance", "rating")


@router.get("/directory")
async def transporter_directory(
    vehicleType: str | None = None,
    minCapacityTonnes: float | None = None,
    availableOnly: bool = True,
    uid: str = Depends(_booking_persona),
):
    """Option C discovery: browse verified, available transporter vehicles
    without a geo anchor (the nearby-vehicles search stays the geo variant).
    Contact details are never included — a direct request must be confirmed
    before either side's phone/WhatsApp unlocks."""
    today = datetime.now(timezone.utc).date().isoformat()
    vehicles = await query("vehicles", [], limit=1000)
    entries = []
    for vehicle in vehicles:
        if vehicle.get("active", True) is False:
            continue
        if not await _vehicle_docs_verified(vehicle):
            continue
        if availableOnly and not _vehicle_available_on(vehicle, today, today):
            continue
        if vehicleType and vehicle.get("vehicleType") != vehicleType:
            continue
        capacity_t = float(vehicle.get("capacityTonnes") or 0)
        if minCapacityTonnes is not None and capacity_t < minCapacityTonnes:
            continue
        catalog = await _catalog_entry(vehicle.get("vehicleType"))
        if catalog is None:
            continue  # unpriceable fleet entries stay off the board
        owner = await get_user(vehicle.get("ownerId")) or {}
        home = vehicle.get("homeLocation") or {}
        entries.append({
            "vehicleId": vehicle["id"],
            "ownerId": vehicle.get("ownerId"),
            "vehicleType": vehicle.get("vehicleType"),
            "regNo": vehicle.get("registrationNo"),
            "capacityTonnes": capacity_t,
            "verified": True,
            "availableNow": bool(vehicle.get("availableNow")),
            "operatingArea": home.get("address") or owner.get("district") or "",
            "driver": {"name": vehicle.get("driverName") or ""},  # phone stays hidden
            "rating": (owner.get("transportRatingStats") or {}).get("avg"),
            "tripsCompleted": (owner.get("transportRatingStats") or {}).get("count") or 0,
            "baseFare": catalog.get("baseFare"),
            "perKmRate": catalog.get("perKmRate"),
        })
    entries.sort(key=lambda e: (e["rating"] is None, -(e["rating"] or 0), e["vehicleType"] or ""))
    return {"data": entries, "total": len(entries)}


@router.get("/nearby-vehicles")
async def nearby_vehicles(
    lat: float = Query(...),
    lng: float = Query(...),
    radiusKm: int = Query(15, ge=1, le=50),
    vehicleType: str | None = None,
    minCapacityKg: int | None = None,
    sort: str = "fare",
    uid: str = Depends(_booking_persona),
):
    """Geo search over verified, available owner vehicles for the booking
    personas (farmer/seller). Fares use the owner's custom rates when set."""
    if sort not in NEARBY_SORTS:
        _error(422, "VALIDATION_ERROR", "sort must be fare, distance or rating", {"sort": "fare | distance | rating"})
    today = datetime.now(timezone.utc).date().isoformat()
    vehicles = await query("vehicles", [], limit=1000)
    entries = []
    for vehicle in vehicles:
        if vehicle.get("active", True) is False:
            continue
        if not _vehicle_available_on(vehicle, today, today):
            continue
        if not await _vehicle_docs_verified(vehicle):
            continue
        if vehicleType and vehicle.get("vehicleType") != vehicleType:
            continue
        anchor = _vehicle_anchor_point(vehicle)
        if anchor is None:
            continue
        catalog = await _catalog_entry(vehicle.get("vehicleType"))
        if catalog is None:
            continue  # unpriceable fleet entries stay off the board
        capacity_kg = round(float(vehicle.get("capacityTonnes") or 0) * 1000)
        if minCapacityKg is not None and capacity_kg < minCapacityKg:
            continue
        straight_km = _haversine_km(lat, lng, float(anchor["lat"]), float(anchor["lng"]))
        distance_km = round(straight_km * ROAD_FACTOR, 1)
        if distance_km > radiusKm:
            continue
        fare = _vehicle_fare(vehicle, catalog, distance_km)
        owner = await get_user(vehicle.get("ownerId")) or {}
        entries.append({
            "vehicleId": vehicle["id"],
            "vehicleType": vehicle.get("vehicleType"),
            "regNo": vehicle.get("registrationNo"),
            "capacityKg": capacity_kg,
            "distanceKm": distance_km,
            "fare": fare,
            "driver": {
                # Contact details stay hidden until a booking is confirmed —
                # discovery shows the driver name only, never the phone.
                "name": vehicle.get("driverName") or "",
            },
            "rating": (owner.get("transportRatingStats") or {}).get("avg"),
            "availableNow": bool(vehicle.get("availableNow")),
            "chatContext": {"type": "vehicle", "id": vehicle["id"]},
            "callContext": {"type": "vehicle", "id": vehicle["id"]},
        })
    if sort == "rating":
        entries.sort(key=lambda e: (e["rating"] is None, -(e["rating"] or 0)))
    elif sort == "distance":
        entries.sort(key=lambda e: e["distanceKm"])
    else:
        entries.sort(key=lambda e: e["fare"]["totalFare"])
    return {
        "data": entries,
        "total": len(entries),
        "center": {"lat": lat, "lng": lng},
        "radiusKm": radiusKm,
    }


@router.post("/instant-bookings", status_code=201)
async def create_instant_booking(
    body: InstantBookingRequest,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    uid: str = Depends(_booking_persona),
):
    """One-tap booking of a specific nearby vehicle: skips the request/accept
    round trip — the booking is born accepted with the owner as transporter."""
    from app.services import idempotency

    if not idempotency_key:
        _error(400, "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key header is required")
    stored = await idempotency.replay("transport.instant-bookings", idempotency_key)
    if stored is not None:
        return stored

    vehicle = await get_doc("vehicles", body.vehicleId)
    if vehicle is None:
        _error(404, "VEHICLE_NOT_FOUND", "vehicle not found")
    if not vehicle.get("active", True):
        _error(409, "VEHICLE_UNAVAILABLE", "vehicle is not active")
    if not await _vehicle_docs_verified(vehicle):
        _error(409, "VEHICLE_UNAVAILABLE", "vehicle documents are not verified or are expired")
    if not (vehicle.get("availableNow") or body.pickupDate in (vehicle.get("availableDates") or [])):
        _error(409, "VEHICLE_UNAVAILABLE", "vehicle is not available on the pickup date")

    vt = await _vehicle_type(vehicle["vehicleType"])
    distance_km, distance_source = await resolve_distance_km(
        {"lat": body.pickup.lat, "lng": body.pickup.lng},
        {"lat": body.drop.lat, "lng": body.drop.lng},
        body.distanceKm,
    )
    fare = _vehicle_fare(vehicle, vt, distance_km)
    loading_charge = vt.get("loadingLabor") or 0
    total_fare = fare["totalFare"] + int(loading_charge)
    owner_id = vehicle.get("ownerId")
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "id": f"trb_{uuid.uuid4().hex[:12]}",
        "userId": uid,
        "transporterId": owner_id,
        "vehicleType": vehicle["vehicleType"],
        "distanceKm": distance_km,
        "distanceSource": distance_source,
        "pickup": body.pickup.address,
        "drop": body.drop.address,
        "pickupGeo": {"lat": body.pickup.lat, "lng": body.pickup.lng},
        "dropGeo": {"lat": body.drop.lat, "lng": body.drop.lng},
        "date": body.pickupDate,
        "pickupTime": body.pickupTime,
        "commodity": body.commodity,
        "weightQuintals": round(body.weightKg / 100, 2) if body.weightKg else None,
        "packaging": None,
        "notes": body.notes,
        "lotId": None,
        "insurance": None,
        "fare": total_fare,
        "fareBreakdown": {
            "baseFare": fare["baseFare"],
            "distanceFare": fare["distanceFare"],
            "loadingCharge": loading_charge,
            "totalFare": total_fare,
        },
        "status": "accepted",
        "vehicleId": vehicle["id"],
        "vehicleNo": vehicle.get("registrationNo"),
        "driverName": vehicle.get("driverName") or "असाइन किया गया चालक",
        "driverPhone": vehicle.get("driverPhone") or "",
        "createdAt": now,
        "waypointsLog": [
            {
                "waypoint": "instant_booking_created",
                "label": "तुरंत बुकिंग स्वीकृत",
                "time": now,
            }
        ],
    }
    await set_doc("transport_bookings", doc["id"], doc)
    await ensure_transport_room(doc)
    if owner_id:
        await notify_user(
            owner_id,
            type="instant_booking",
            title="Instant booking / तुरंत बुकिंग",
            body=(
                f"{body.commodity or vehicle['vehicleType']} — pickup "
                f"{body.pickup.address} on {body.pickupDate}"
            ),
            deepLink=f"/transporter/trips/{doc['id']}",
        )
    await notify_user(
        uid,
        type="booking_confirmed",
        title="Booking confirmed / बुकिंग पक्की",
        body=(
            f"{vehicle.get('registrationNo') or vehicle['vehicleType']} "
            "accepted your instant booking"
        ),
        deepLink=f"/farmer/transport/{doc['id']}",
    )
    response = {"booking": doc, "fare": doc["fareBreakdown"]}
    await idempotency.store("transport.instant-bookings", idempotency_key, response)
    return response


# ==========================================
# 20. DRIVER ASSIGNMENT & PER-DRIVER ANALYTICS
# ==========================================

@router.post("/bookings/{booking_id}/assign-driver")
async def assign_driver(
    booking_id: str,
    body: AssignDriverRequest,
    uid: str = Depends(_transporter),
):
    """Swap the assigned driver on an accepted trip (fleet dispatch lane)."""
    booking = await _get_booking(booking_id)
    if booking.get("status") != "accepted":
        _error(409, "BOOKING_NOT_ACCEPTED", f"cannot assign a driver while {booking.get('status')}")
    if booking.get("transporterId") != uid:
        _error(403, "FORBIDDEN", "only the assigned transporter can assign a driver")
    booking["driverName"] = body.driverName
    booking["driverPhone"] = body.driverPhone
    booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
    await set_doc("transport_bookings", booking_id, booking)
    return booking


@router.get("/drivers/{driver_id}/analytics")
async def driver_analytics(driver_id: str, uid: str = Depends(_transporter)):
    """Fleet-owner view of one driver's trips: matched by the driverPhone /
    driverName recorded on each booking at accept time."""
    driver = await get_user(driver_id)
    if driver is None or not _is_driver(driver) or driver.get("fleetOwnerId") != uid:
        _error(404, "DRIVER_NOT_FOUND", "driver not found")
    phone = driver.get("phone") or ""
    name = driver.get("name") or ""
    bookings = await query("transport_bookings", [], limit=1000)
    trips = [
        b for b in bookings
        if (phone and b.get("driverPhone") == phone)
        or (name and b.get("driverName") == name)
    ]
    completed = [b for b in trips if b.get("status") == "delivered"]
    cancelled = [b for b in trips if b.get("status") == "cancelled"]
    month_prefix = datetime.now(timezone.utc).strftime("%Y-%m")
    return {
        "driverUserId": driver_id,
        "trips": {
            "total": len(trips),
            "completed": len(completed),
            "cancelled": len(cancelled),
        },
        "totalKm": round(sum(float(b.get("distanceKm") or 0) for b in completed), 1),
        "grossEarnings": sum(int(b.get("fare") or 0) for b in completed),
        "thisMonthEarnings": sum(
            int(b.get("fare") or 0)
            for b in completed
            if str(b.get("date") or "").startswith(month_prefix)
        ),
        "avgRating": (driver.get("ratingStats") or {}).get("average"),
    }


# ==========================================
# 21. TRIP CHAT (direct-connect: room opens on acceptance, not payment)
# ==========================================

def _fare_paisa(booking: dict) -> int:
    """The agreed fare in integer paisa (bookings store rupees)."""
    return int(round(float(booking.get("fare") or 0) * 100))


async def _transport_room_local(booking: dict) -> dict:
    """Local copy of services/chat.ensure_transport_room (spec S5/D room
    shape) — under direct-connect the room opens when the trip is accepted
    (contacts revealed), not on a fare payment. Writes collection
    "chat_rooms"."""
    existing = await get_doc("chat_rooms", booking["id"])
    if existing is not None:
        return existing
    if not booking.get("transporterId"):
        return None
    farmer = await get_doc("users", booking["userId"]) or {}
    transporter = await get_doc("users", booking["transporterId"]) or {}
    now = datetime.now(timezone.utc).isoformat()
    room = {
        "id": booking["id"],
        "kind": "transport",
        "purchaseId": None,
        "farmerId": booking["userId"],
        "farmerName": (farmer.get("name", "") or "").strip().split(" ")[0],
        "buyerId": booking["transporterId"],
        "buyerName": (transporter.get("name", "") or "").strip().split(" ")[0],
        "crop": booking.get("commodity") or booking.get("vehicleType", ""),
        "partyPersonas": {
            booking["userId"]: "farmer",
            booking["transporterId"]: "transporter",
        },
        "createdAt": now,
        "lastMessageAt": None,
        "lastMessageText": "",
        "readByFarmer": True,
        "readByBuyer": True,
    }
    await set_doc("chat_rooms", room["id"], room)
    return room


# ==========================================
# 23. TRANSPORTER RATINGS RECEIVED (P1-27, spec T10)
# ==========================================

@router.get("/ratings")
async def my_transport_ratings(uid: str = Depends(_transporter)):
    """Ratings this transporter received (the /v1/ratings transport write
    flow), with the aggregate average/count and tag tally."""
    ratings = await query(
        "ratings", [("providerId", "==", uid), ("bookingKind", "==", "transport")], limit=1000
    )
    ratings.sort(key=lambda r: r.get("createdAt", ""), reverse=True)
    count = len(ratings)
    average = round(sum(int(r.get("stars") or 0) for r in ratings) / count, 2) if count else None
    tags: dict[str, int] = {}
    for rating in ratings:
        for tag in rating.get("tags") or []:
            tags[tag] = int(tags.get(tag) or 0) + 1
    return {
        "data": ratings,
        "total": count,
        "aggregate": {"average": average, "count": count, "tags": tags},
    }


@router.get("/ratings/given")
async def my_transport_ratings_given(uid: str = Depends(_transporter)):
    """Ratings this transporter submitted (the FT-3 rate-farmer flow mirrors
    into the same "ratings" collection), same item shape as /ratings."""
    ratings = await query(
        "ratings", [("raterId", "==", uid), ("bookingKind", "==", "transport")], limit=1000
    )
    ratings.sort(key=lambda r: r.get("createdAt", ""), reverse=True)
    count = len(ratings)
    average = round(sum(int(r.get("stars") or 0) for r in ratings) / count, 2) if count else None
    return {
        "data": ratings,
        "total": count,
        "aggregate": {"average": average, "count": count},
    }


# ==========================================
# 24. MULTI-DROP STOPS & PER-STOP POD (P2-36, spec F15/E16)
# ==========================================

@router.post("/bookings/{booking_id}/stops", status_code=201)
async def add_booking_stops(
    booking_id: str,
    body: BookingStopsRequest,
    uid: str = Depends(_viewer),
):
    """Plan delivery stops on a live booking (milk-run). Either booking party
    may plan; stops append after the existing ones."""
    booking = await _get_booking(booking_id)
    if uid not in (booking.get("userId"), booking.get("transporterId")):
        _error(403, "FORBIDDEN", "only a booking party can plan stops")
    if booking.get("status") in ("delivered", "cancelled", "breakdown"):
        _error(409, "INVALID_STATUS_TRANSITION", f"cannot plan stops on a {booking.get('status')} booking")
    stops = list(booking.get("stops") or [])
    for offset, stop in enumerate(body.stops):
        stops.append(
            {
                "stopNo": len(stops) + 1,
                "label": stop.label,
                "address": stop.address,
                "eta": stop.eta,
                "status": "pending",
                "pod": None,
            }
        )
    booking["stops"] = stops
    booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
    await set_doc("transport_bookings", booking_id, booking)
    return {"bookingId": booking_id, "stops": stops}


@router.post("/bookings/{booking_id}/stops/{stop_no}/pod")
async def pod_booking_stop(
    booking_id: str,
    stop_no: int,
    body: StopPodRequest,
    uid: str = Depends(_fleet_member),
):
    """Per-stop proof of delivery (spec E16): photos (+ optional note/OTP/
    receiver). Marks exactly that stop delivered; partial disputes stay
    scoped to the affected leg."""
    booking = await _get_booking(booking_id)
    await _assert_trip_operator(booking, uid)
    stops = list(booking.get("stops") or [])
    stop = next((s for s in stops if int(s.get("stopNo") or 0) == stop_no), None)
    if stop is None:
        _error(404, "STOP_NOT_FOUND", f"stop {stop_no} not found on this booking")
    if stop.get("status") == "delivered":
        _error(409, "STOP_ALREADY_DELIVERED", f"stop {stop_no} already has a POD")

    otp_recorded = None
    if body.otp:
        pod_otp = booking.get("podOtp") or {}
        expected = pod_otp.get("otp")
        if expected and str(body.otp).strip() != expected:
            pod_otp["attempts"] = (pod_otp.get("attempts") or 0) + 1
            booking["podOtp"] = pod_otp
            booking["updatedAt"] = datetime.now(timezone.utc).isoformat()
            await set_doc("transport_bookings", booking_id, booking)
            _error(400, "INVALID_OTP", "incorrect POD OTP for this stop")
        otp_recorded = body.otp

    now = datetime.now(timezone.utc).isoformat()
    stop["status"] = "delivered"
    stop["pod"] = {
        "photos": body.photos,
        "note": body.note,
        "receiverName": body.receiverName,
        "otp": otp_recorded,
        "deliveredBy": uid,
        "deliveredAt": now,
    }
    booking["stops"] = stops
    booking["updatedAt"] = now
    await set_doc("transport_bookings", booking_id, booking)
    return {"bookingId": booking_id, "stop": stop, "stops": stops}


# ==========================================
# 25. MID-TRIP BREAKDOWN & PRO-RATA (P2-37, spec E11)
# ==========================================

@router.post("/bookings/{booking_id}/breakdown")
async def report_breakdown(
    booking_id: str,
    body: BreakdownRequest,
    uid: str = Depends(_fleet_member),
):
    """Transporter taps "Breakdown" mid-trip (spec E11): trip parks in
    `breakdown` and the booker is notified for the re-match. Under
    direct-connect the fare was never platform-held, so there is no pro-rata
    release or refund — the two parties settle the partial leg directly."""
    booking = await _get_booking(booking_id)
    await _assert_trip_operator(booking, uid)
    if booking.get("status") not in TRIP_LIVE_STATUSES:
        _error(
            409,
            "INVALID_STATUS_TRANSITION",
            f"cannot report a breakdown while {booking.get('status')}",
        )

    now = datetime.now(timezone.utc).isoformat()
    booking["breakdown"] = {
        "note": body.note,
        "location": body.location,
        "completedDistanceKm": body.completedDistanceKm,
        "reportedBy": uid,
        "reportedAt": now,
    }
    booking["status"] = "breakdown"
    waypoints = booking.get("waypointsLog", [])
    waypoints.append({"waypoint": "breakdown", "label": f"ब्रेकडाउन: {body.note}", "time": now})
    booking["waypointsLog"] = waypoints

    booking["updatedAt"] = now
    await set_doc("transport_bookings", booking_id, booking)
    await notify_user(
        booking["userId"],
        type="trip_breakdown",
        title="Vehicle breakdown / गाड़ी खराब",
        body=(
            f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {body.note}. "
            "The platform is re-matching your load; any fare paid is settled pro-rata."
        ),
        deepLink=f"/farmer/transport/{booking_id}",
    )
    return booking


# ==========================================
# 26. PERSONALIZED LOAD MATCHING & FARE TRENDS (P2-38, spec T3/T4/F14)
# ==========================================

@router.get("/loads/matched")
async def matched_loads(uid: str = Depends(_transporter)):
    """Personalized load board: open loads scored against this transporter's
    fleet vehicle types, profiled operating routes, and completed-trip
    corridors. Deterministic scoring (2 = vehicle match, +1 route preference,
    +1 history corridor); the AI ranker may re-order the same set later."""
    await _assert_load_board_access(uid)
    vehicles = await query("vehicles", [("ownerId", "==", uid)], limit=1000)
    active_vehicles = [v for v in vehicles if v.get("active", True)]
    my_types = {v.get("vehicleType") for v in active_vehicles}
    my_max_capacity = max((float(v.get("capacityTonnes") or 0) for v in active_vehicles), default=0.0)

    profile = await get_doc(f"users/{uid}/role_profiles", "transport") or {}
    route_tokens = _place_tokens(
        " ".join(profile.get("operatingRoutes") or [])
        + " "
        + " ".join(profile.get("operatingStates") or [])
    )
    bookings = await query("transport_bookings", [("transporterId", "==", uid)], limit=1000)
    history_tokens: set[str] = set()
    for trip in bookings:
        history_tokens |= _place_tokens(trip.get("pickup") or "")
        history_tokens |= _place_tokens(trip.get("drop") or "")

    loads = await query("transport_loads", [], limit=500)
    scored = []
    for load in loads:
        if load.get("status") != "open":
            continue
        score = 0
        reasons = []
        pref = str(load.get("preferredVehicleType") or "")
        if pref.lower() in ("any", "any suitable vehicle"):
            # "Any suitable vehicle" fits any fleet that can carry the load in
            # one trip (same capacity rule as the matchingFleet board filter).
            if float(load.get("quantityQuintals") or 0) * QUINTAL_TO_TONNE <= my_max_capacity + 1e-9:
                score += 2
                reasons.append("vehicle_match")
        elif pref in my_types:
            score += 2
            reasons.append("vehicle_match")
        pickup_tokens = _place_tokens(load.get("pickupLocation") or "")
        corridor_tokens = pickup_tokens | _place_tokens(load.get("dropLocation") or "")
        if route_tokens & pickup_tokens:
            score += 1
            reasons.append("route_preference")
        if history_tokens & corridor_tokens:
            score += 1
            reasons.append("history_corridor")
        scored.append({**_load_public_view(load), "score": score, "matchReasons": reasons})
    scored.sort(key=lambda l: (l["score"], l.get("createdAt", "")), reverse=True)
    return {"data": scored, "total": len(scored)}

@router.get("/loads/{load_id}")
async def get_open_load(load_id: str, uid: str = Depends(_viewer)):
    """Single load for the board/detail screens. Registered after the static
    /loads/mine, /loads/my-bids and /loads/matched routes so it never
    shadows them; the owner sees everything, everyone else gets the
    contact-scrubbed projection."""
    load = await get_doc("transport_loads", load_id)
    if load is None:
        _error(404, "LOAD_NOT_FOUND", "load not found")
    return _load_public_view(load, owner=load.get("userId") == uid)


FARE_TREND_BANDS = (
    (0.0, 50.0, "under50km"),
    (50.0, 200.0, "50to200km"),
    (200.0, 500.0, "200to500km"),
    (500.0, None, "over500km"),
)


def _fare_band(distance_km: float) -> str:
    for low, high, label in FARE_TREND_BANDS:
        if distance_km >= low and (high is None or distance_km < high):
            return label
    return FARE_TREND_BANDS[-1][2]


@router.get("/fare-trends")
async def fare_trends(
    pickup: str | None = None,
    drop: str | None = None,
    vehicleType: str | None = None,
    uid: str = Depends(_viewer),
):
    """Fare trend read from recent completed (delivered) bookings: overall
    avg/min/max ₹-per-km in paisa plus the same per distance band. Optional
    route/vehicle filters use the same token matching as return loads."""
    bookings = await query("transport_bookings", [("status", "==", "delivered")], limit=1000)
    per_km: list[float] = []
    banded: dict[str, list[float]] = {}
    for booking in bookings:
        distance_km = float(booking.get("distanceKm") or 0)
        if distance_km <= 0:
            continue
        if vehicleType and booking.get("vehicleType") != vehicleType:
            continue
        if pickup and not _places_match(str(booking.get("pickup") or ""), pickup):
            continue
        if drop and not _places_match(str(booking.get("drop") or ""), drop):
            continue
        rate = _fare_paisa(booking) / distance_km
        per_km.append(rate)
        banded.setdefault(_fare_band(distance_km), []).append(rate)

    def _stats(rates: list[float]) -> dict:
        if not rates:
            return {"count": 0, "avgPerKmPaisa": None, "minPerKmPaisa": None, "maxPerKmPaisa": None}
        return {
            "count": len(rates),
            "avgPerKmPaisa": round(sum(rates) / len(rates), 2),
            "minPerKmPaisa": round(min(rates), 2),
            "maxPerKmPaisa": round(max(rates), 2),
        }

    return {
        "sampleSize": len(per_km),
        "overall": _stats(per_km),
        "bands": {label: _stats(banded.get(label, [])) for _, _, label in FARE_TREND_BANDS},
        "filters": {"pickup": pickup, "drop": drop, "vehicleType": vehicleType},
    }


# ==========================================
# 27. COMPLIANCE VIEW (P2-39, spec T11)
# ==========================================

@router.get("/compliance")
async def transport_compliance(uid: str = Depends(_transporter)):
    """The caller transporter's strikes, active cooldowns/restrictions, and
    the penalty matrix the platform enforces (config-backed where a config
    exists, hardcoded rules annotated otherwise)."""
    user = await get_user(uid) or {}
    strikes = await query(f"users/{uid}/strikes", [], limit=1000)
    strikes.sort(key=lambda s: s.get("at", ""), reverse=True)

    now = datetime.now(timezone.utc)
    muted_until = user.get("chatMutedUntil")
    muted_active = False
    if muted_until:
        try:
            parsed = datetime.fromisoformat(str(muted_until))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            muted_active = now < parsed
        except ValueError:
            muted_active = False

    penalties = await _transport_penalties()
    return {
        "userId": uid,
        "strikes": strikes,
        "strikeCount": len(strikes),
        "noShowStrikes": int(user.get("noShowStrikes") or 0),
        "cooldowns": {
            "chatMutedUntil": muted_until if muted_active else None,
            "loadBoardSuspended": bool(user.get("loadBoardSuspended")),
            "bookingRestricted": bool(user.get("bookingRestricted")),
            "suspended": bool(user.get("suspended")),
        },
        "penaltyMatrix": {
            "cancelWindowHours": penalties["cancelWindowHours"],
            "strikesToSuspend": penalties["strikesToSuspend"],
            "farmerCancelPenaltyPct": penalties["farmerCancelPenaltyPct"],
            "farmerLateCancelPenaltyPct": penalties["farmerLateCancelPenaltyPct"],
            "transporterCompensationPct": penalties["transporterCompensationPct"],
            # Hardcoded rule enforced in this router (PATCH cancel inside the
            # pickup window records a no-show strike; strikesToSuspend strikes
            # suspend load-board access):
            "transporterCancelInsideWindow": "no_show_strike",
            "version": penalties.get("version"),
            "effectiveFrom": penalties.get("effectiveFrom"),
        },
    }
