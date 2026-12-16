"""SOP-08 / SOP-09 — superadmin transport-fleet & dispatch and equipment
yantra-slot logistics (docs/superadmin-instructions/08 & 09).

Endpoints (all under /v1/admin, admin-token gated):
- GET    /transport/bookings                          active+historical bookings
- GET    /transport/bookings/{booking_id}/route       road route (shares the app routeCache)
- PUT    /transport/bookings/{booking_id}/status      manual trip-status intervention
- PUT    /equipment/{equipment_id}/verify             approve machine for public booking
- GET    /equipment/bookings                          slot bookings + waitlist entries
- GET    /equipment/demand-posts                      farmer machinery demand posts + owner quotes
- DELETE /equipment/bookings/{booking_id}             admin force-cancellation w/ refund

The transport status machine (ALLOWED_TRANSITIONS) is imported from the real
router; equipment cancel reuses the real slot-release + waitlist-promotion and
the refunds-ledger convention from the equipment routers. Every mutation
requires X-Audit-Reason (admin_mutation_context) and writes an audit_logs row.
"""
import hashlib
import uuid
from datetime import datetime, timezone

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.db import get_doc, query, set_doc
from app.routers.equipment import promote_waitlist_head
from app.routers.transport import ALLOWED_TRANSITIONS
from app.services.admin_auth import admin_context, admin_mutation_context, current_admin_user
from app.services.audit import log_admin_action
from app.services.chat import ensure_transport_room
from app.services.geo import GeoProviderError, get_geo
from app.services.notifications import send_fcm_to_user
from app.services.notify import notify_user
from app.services.rating_prompts import open_rating_prompt

router = APIRouter(prefix="/admin", tags=["admin"])

# Waypoint labels mirror routers/transport.py update_booking.
_WAYPOINT_LABELS = {
    "accepted": "स्वीकृत",
    "enRoute": "रास्ते में",
    "delivered": "डिलीवर पूर्ण",
    "cancelled": "रद्द",
}


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _admin_id(admin: dict) -> str:
    return admin.get("id") or admin.get("uid") or "admin"


# ===========================================================================
# SOP-08 — transport bookings oversight
# ===========================================================================

@router.get("/transport/bookings")
async def list_transport_bookings(
    status: str | None = Query(None, description="booking status filter; 'all' = no filter"),
    search: str | None = Query(None, description="matches id, parties, route, commodity, vehicle"),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Active + historical transport_bookings, newest first, enveloped."""
    docs = await query("transport_bookings", [], limit=2000)
    if status and status != "all":
        docs = [d for d in docs if d.get("status") == status]
    if search:
        needle = search.lower()
        keys = ("id", "userId", "transporterId", "pickup", "drop", "commodity", "vehicleNo", "driverName")
        docs = [
            d for d in docs
            if any(needle in str(d.get(k) or "").lower() for k in keys)
        ]
    docs.sort(key=lambda d: d.get("createdAt") or "", reverse=True)
    total = len(docs)
    start = (page - 1) * pageSize
    rows = docs[start:start + pageSize]
    # Lot snapshot enrichment, identical to routers/transport.py list_bookings.
    for d in rows:
        if d.get("lotId"):
            lot = await get_doc("market_lots", d["lotId"])
            d["lot"] = (
                {"crop": lot["crop"], "quantityQuintals": lot["quantityQuintals"], "expectedRate": lot["expectedRate"]}
                if lot
                else None
            )
    return {"data": rows, "page": page, "pageSize": pageSize, "total": total}


class TransportBookingStatusIn(BaseModel):
    status: str = Field(..., description="accepted | enRoute | delivered | cancelled")
    reason: str | None = Field(None, description="optional detail; X-Audit-Reason is the audit reason")
    transporterId: str | None = None
    vehicleId: str | None = None
    vehicleNo: str | None = None
    driverName: str | None = None
    driverPhone: str | None = None
    podPhotos: list[str] | None = None
    receiverName: str | None = None
    receiverPhone: str | None = None
    damageNotes: str | None = None


@router.put("/transport/bookings/{booking_id}/status")
async def intervene_transport_booking_status(
    booking_id: str,
    body: TransportBookingStatusIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Manual trip-status intervention. Legality comes from the real status
    machine in routers/transport.py (ALLOWED_TRANSITIONS); side effects mirror
    update_booking: waypoint log, chat unlock on accept, party notifications,
    POD capture + two-way rating prompts on delivery, cancellation reason."""
    booking = await get_doc("transport_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    current = booking.get("status")
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if body.status not in allowed:
        _error(409, "ILLEGAL_TRANSITION", f"cannot move from {current} to {body.status}")

    previous = {"status": current}
    now = _now()
    admin_id = _admin_id(ctx["admin"])
    detail_reason = (body.reason or "").strip() or ctx["reason"]

    if body.status == "accepted":
        if body.transporterId:
            booking["transporterId"] = body.transporterId
        for field in ("vehicleId", "vehicleNo", "driverName", "driverPhone"):
            value = getattr(body, field)
            if value:
                booking[field] = value
        if booking.get("transporterId") and booking.get("userId"):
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
    elif body.status == "enRoute":
        if booking.get("userId"):
            await notify_user(
                booking["userId"],
                type="trip_enroute",
                title="Vehicle en route / गाड़ी निकली",
                body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {booking.get('vehicleNo') or 'vehicle'} is heading to pickup",
                deepLink=f"/farmer/transport/{booking_id}",
            )
    elif body.status == "delivered":
        if body.podPhotos and body.receiverName and body.receiverName.strip():
            booking["pod"] = {
                "photos": body.podPhotos,
                "receiverName": body.receiverName.strip(),
                "receiverPhone": body.receiverPhone,
                "damageNotes": body.damageNotes,
                "deliveredAt": now,
            }
        await open_rating_prompt(
            booking.get("userId"), booking.get("transporterId"), booking_id, "transport_delivery"
        )
        await open_rating_prompt(
            booking.get("transporterId"), booking.get("userId"), booking_id, "transport_shipper"
        )
        if booking.get("userId"):
            await notify_user(
                booking["userId"],
                type="trip_delivered",
                title="Delivered / डिलीवर हुआ",
                body="Proof of delivery filed — inspect and rate your transporter",
                deepLink=f"/farmer/transport/{booking_id}",
            )
    elif body.status == "cancelled":
        booking["cancellationReason"] = detail_reason
        booking["cancelledBy"] = "admin"
        for party in (booking.get("userId"), booking.get("transporterId")):
            if not party:
                continue
            await notify_user(
                party,
                type="booking_cancelled",
                title="Booking cancelled by admin / बुकिंग एडमिन द्वारा रद्द",
                body=f"{booking.get('commodity') or booking.get('vehicleType', 'Trip')} — {detail_reason}",
                deepLink=(
                    f"/transporter/trips/{booking_id}"
                    if party == booking.get("transporterId")
                    else f"/farmer/transport/{booking_id}"
                ),
            )

    booking["status"] = body.status
    waypoints = booking.get("waypointsLog") or []
    label = _WAYPOINT_LABELS.get(body.status, body.status)
    if body.status == "cancelled":
        label = f"{label}: {detail_reason}"
    waypoints.append({
        "waypoint": body.status,
        "label": label,
        "time": now,
        "by": "admin",
        "adminId": admin_id,
    })
    booking["waypointsLog"] = waypoints
    booking["updatedAt"] = now
    await set_doc("transport_bookings", booking_id, booking)

    await log_admin_action(
        ctx["admin"], "transport", "booking.status", booking_id,
        previous, {"status": body.status, "reason": detail_reason},
        ctx["reason"], ctx["ip"],
    )
    return {"success": True, "booking": booking}


# ===========================================================================
# SOP-09 — equipment verification, bookings & force cancellation
# ===========================================================================

class EquipmentVerifyIn(BaseModel):
    notes: str | None = Field(None, description="optional verification note")


@router.put("/equipment/{equipment_id}/verify")
async def verify_equipment(
    equipment_id: str,
    body: EquipmentVerifyIn | None = None,
    ctx: dict = Depends(admin_mutation_context),
):
    """Approve a machine for public booking. The public browse surface
    (routers/equipment.py list_equipment) only shows docStatus == 'verified'
    machines, so verification flips docStatus following the equipment_owner.py
    field convention (docStatus / rejectionReason)."""
    equipment = await get_doc("equipment", equipment_id)
    if equipment is None:
        _error(404, "EQUIPMENT_NOT_FOUND", "equipment not found")
    if equipment.get("docStatus") == "verified":
        _error(409, "ALREADY_VERIFIED", "equipment is already verified")
    previous = {"docStatus": equipment.get("docStatus"), "rejectionReason": equipment.get("rejectionReason")}
    equipment["docStatus"] = "verified"
    equipment["rejectionReason"] = None
    equipment["verifiedAt"] = _now()
    equipment["verifiedBy"] = _admin_id(ctx["admin"])
    if body and body.notes:
        equipment["verificationNotes"] = body.notes
    equipment["updatedAt"] = _now()
    await set_doc("equipment", equipment_id, equipment)

    owner_id = equipment.get("ownerId")
    if owner_id:
        await send_fcm_to_user(
            owner_id,
            "मशीन सत्यापित",
            f"{equipment.get('name', 'मशीन')} अब सार्वजनिक बुकिंग के लिए सत्यापित है",
            {"type": "equipment_verified", "equipmentId": equipment_id},
        )
    await log_admin_action(
        ctx["admin"], "equipment", "equipment.verified", equipment_id,
        previous, {"docStatus": "verified"}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "equipment": equipment}


@router.get("/equipment/bookings")
async def list_equipment_bookings(
    status: str | None = Query(None, description="booking status filter, or 'waitlist' for waitlist entries only; 'all' = both"),
    search: str | None = Query(None, description="matches id, farmer, machine, slot"),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """equipment_bookings (all statuses) plus waitlist entries from
    equipment_waitlists, newest first, enveloped."""
    equipment_index = {e["id"]: e for e in await query("equipment", [], limit=1000)}
    bookings = await query("equipment_bookings", [], limit=2000)

    rows: list[dict] = []
    if not status or status in ("all", "waitlist"):
        slots = {s["id"]: s for s in await query("equipment_slots", [], limit=2000)}
        for entry in await query("equipment_waitlists", [], limit=1000):
            slot = slots.get(entry.get("slotId")) or {}
            rows.append({
                **entry,
                "entryType": "waitlist",
                "equipmentId": slot.get("equipmentId"),
                "date": slot.get("date"),
                "slotName": slot.get("slotName"),
                "slotStatus": slot.get("status"),
                "equipmentName": (equipment_index.get(slot.get("equipmentId") or "") or {}).get("name"),
            })
    if status != "waitlist":
        for b in bookings:
            if status and status != "all" and b.get("status") != status:
                continue
            eq = equipment_index.get(b.get("equipmentId") or "") or {}
            rows.append({
                **b,
                "entryType": "booking",
                "equipmentName": eq.get("name"),
                "ownerId": eq.get("ownerId"),
            })

    if search:
        needle = search.lower()
        keys = ("id", "userId", "farmerName", "equipmentId", "equipmentName", "slotName", "date")
        rows = [r for r in rows if any(needle in str(r.get(k) or "").lower() for k in keys)]

    rows.sort(key=lambda r: r.get("createdAt") or "", reverse=True)
    total = len(rows)
    start = (page - 1) * pageSize
    return {"data": rows[start:start + pageSize], "page": page, "pageSize": pageSize, "total": total}


@router.get("/equipment/demand-posts")
async def list_equipment_demand_posts(
    status: str | None = Query(None, description="open / closed / matched / cancelled; 'all' or empty = all"),
    machineType: str | None = Query(None, description="case-insensitive machine type filter"),
    search: str | None = Query(None, description="matches id, farmer, machine, village, notes"),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Farmer machinery demand posts (equipment_demand_posts) with owner quotes,
    newest first, enveloped."""
    docs = await query("equipment_demand_posts", [], limit=2000)
    if status and status != "all":
        docs = [d for d in docs if str(d.get("status") or "").lower() == status.lower()]
    if machineType:
        docs = [d for d in docs if machineType.lower() in str(d.get("machineType") or "").lower()]
    for d in docs:
        d["quoteCount"] = len(d.get("quotes") or [])
    if search:
        needle = search.lower()
        keys = ("id", "userId", "userName", "machineType", "village", "notes")
        docs = [d for d in docs if any(needle in str(d.get(k) or "").lower() for k in keys)]

    docs.sort(key=lambda d: d.get("createdAt") or "", reverse=True)
    total = len(docs)
    start = (page - 1) * pageSize
    return {"data": docs[start:start + pageSize], "page": page, "pageSize": pageSize, "total": total}


class EquipmentBookingCancelIn(BaseModel):
    refund: bool = Field(True, description="record a full auto-refund of paid amounts on the booking")
    refundAmountRupees: float | None = Field(None, description="partial refund override; defaults to paid − refunded")
    reason: str | None = Field(None, description="optional detail; X-Audit-Reason is the audit reason")


@router.delete("/equipment/bookings/{booking_id}")
async def admin_cancel_equipment_booking(
    booking_id: str,
    body: EquipmentBookingCancelIn | None = None,
    ctx: dict = Depends(admin_mutation_context),
):
    """Admin force cancellation with refund. Follows the real cancel semantics:
    404 on a missing booking, 409 when already cancelled, slot release with
    waitlist promotion (routers/equipment.py), a refunds-ledger entry in the
    routers/equipment_rental.py convention, and party notifications. The
    farmer-side 2-hour CANCEL_WINDOW_CLOSED gate is an admin override and does
    not apply. The booking is marked cancelledBy=admin with full audit."""
    booking = await get_doc("equipment_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    if booking.get("status") == "cancelled":
        _error(409, "ILLEGAL_TRANSITION", "booking is already cancelled")

    previous = {"status": booking.get("status")}
    now = _now()
    admin_id = _admin_id(ctx["admin"])
    reason = ((body.reason if body else None) or "").strip() or ctx["reason"]

    # Refund flag: auto-refund everything paid (minus already-refunded), using
    # the refunds[] convention from routers/equipment_rental.py.
    refunded_rupees = 0.0
    refund_entry = None
    if body is None or body.refund:
        paid = round(sum(float(p.get("amountRupees") or 0) for p in booking.get("payments") or []), 2)
        already = round(sum(float(r.get("amountRupees") or 0) for r in booking.get("refunds") or []), 2)
        refundable = round(paid - already, 2)
        amount = body.refundAmountRupees if (body and body.refundAmountRupees is not None) else refundable
        amount = round(min(max(float(amount or 0), 0.0), refundable), 2)
        if amount > 0:
            refund_entry = {
                "id": f"eqr_{uuid.uuid4().hex[:10]}",
                "amountRupees": amount,
                "reason": f"admin force-cancel: {reason}",
                "by": admin_id,
                "at": now,
            }
            booking.setdefault("refunds", []).append(refund_entry)
            refunded_rupees = amount
    if refund_entry is not None:
        booking["refundIssued"] = True

    booking["status"] = "cancelled"
    booking["cancelledBy"] = "admin"
    booking["cancellationReason"] = reason
    booking["adminCancelledBy"] = admin_id
    booking["adminCancelledAt"] = now
    booking["updatedAt"] = now
    await set_doc("equipment_bookings", booking_id, booking)

    # Slot release with waitlist promotion — identical to the farmer cancel
    # and owner reject flows. Promotion failure still releases the slot.
    promoted_user_id = None
    slot = await get_doc("equipment_slots", booking.get("slotId") or "")
    equipment = await get_doc("equipment", booking.get("equipmentId") or "")
    if slot is not None and equipment is not None:
        try:
            promoted = await promote_waitlist_head(slot, equipment)
            promoted_user_id = promoted["userId"] if promoted is not None else None
        except Exception:  # noqa: BLE001 — force-cancel must still release the slot
            promoted = None
        if promoted is None:
            slot["status"] = "available"
            slot["bookedByName"] = None
            await set_doc("equipment_slots", slot["id"], slot)

    # Party notifications.
    machine_label = (equipment or {}).get("name") or booking.get("equipmentId") or "मशीन"
    if booking.get("userId"):
        await send_fcm_to_user(
            booking["userId"],
            "बुकिंग रद्द की गई",
            f"{machine_label} की बुकिंग प्लेटफ़ॉर्म द्वारा रद्द की गई: {reason}",
            {"type": "equipment_booking_cancelled", "bookingId": booking_id, "reason": reason},
        )
    owner_id = (equipment or {}).get("ownerId")
    if owner_id:
        await notify_user(
            owner_id,
            type="equipment_booking_cancelled",
            title="Booking cancelled by admin / बुकिंग एडमिन द्वारा रद्द",
            body=f"{machine_label} · {booking.get('date', '')} {booking.get('slotName', '')} — {reason}",
            deepLink=f"/dashboard/p/equipment/bookings/{booking_id}",
        )

    await log_admin_action(
        ctx["admin"], "equipment", "booking.admin-cancel", booking_id,
        previous,
        {
            "status": "cancelled",
            "cancelledBy": "admin",
            "reason": reason,
            "refundedRupees": refunded_rupees,
            "promotedUserId": promoted_user_id,
        },
        ctx["reason"], ctx["ip"],
    )
    return {
        "success": True,
        "bookingId": booking_id,
        "status": "cancelled",
        "cancelledBy": "admin",
        "refundedRupees": refunded_rupees,
        "promotedUserId": promoted_user_id,
    }


# ===========================================================================
# P1-32: Transport fare engine config (SOP-08 §3)
# ===========================================================================

class TransportPricingRulesIn(BaseModel):
    baseFares: Optional[dict[str, float]] = None
    perKmRates: Optional[dict[str, float]] = None
    surgeCapMultiplier: Optional[float] = Field(default=None, le=2.5, ge=1.0)
    surgeWindows: Optional[list[str]] = None
    freeWaitingMinutes: Optional[int] = Field(default=None, ge=15)
    waitingRatePerHalfHourRupees: Optional[float] = Field(default=None, ge=0)


@router.get("/transport/pricing-rules")
async def get_transport_pricing_rules(user: dict = Depends(current_admin_user)):
    """P1-32 (SOP-08 §3): Read transport fare engine pricing rules (base fares, per-km rates, surge caps)."""
    rules = await get_doc("platform_config", "transport_pricing")
    if not rules:
        rules = {
            "id": "transport_pricing",
            "baseFares": {"pickup": 1200.0, "truck_mini": 1800.0, "truck_heavy": 3500.0, "tractor_trailer": 1500.0},
            "perKmRates": {"pickup": 16.0, "truck_mini": 22.0, "truck_heavy": 38.0, "tractor_trailer": 20.0},
            "surgeCapMultiplier": 1.5,
            "surgeWindows": ["06:00-10:00", "17:00-21:00"],
            "freeWaitingMinutes": 60,
            "waitingRatePerHalfHourRupees": 150.0,
            "updatedAt": _now(),
        }
    return rules


@router.put("/transport/pricing-rules")
async def update_transport_pricing_rules(
    body: TransportPricingRulesIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """P1-32 (SOP-08 §3): Update transport fare engine config."""
    existing = await get_doc("platform_config", "transport_pricing") or {}
    new_rules = {
        **existing,
        **body.model_dump(exclude_none=True),
        "id": "transport_pricing",
        "updatedAt": _now(),
        "updatedBy": ctx["admin"].get("id"),
    }
    await set_doc("platform_config", "transport_pricing", new_rules)
    await log_admin_action(
        ctx["admin"], "transport", "UPDATE_PRICING_RULES", "transport_pricing",
        existing, new_rules, ctx["reason"], ctx["ip"],
    )
    return new_rules


# ===========================================================================
# Transport bookings & negotiation monitor (SOP-08 §3)
# ===========================================================================

# Vehicle document validity fields carried on owner vehicle docs
# (models/transport.py OwnerVehicleRequest); surfaced on the admin fleet list.
_VEHICLE_VALIDITY_FIELDS = (
    "pucExpiry",
    "fitnessExpiry",
    "insuranceExpiry",
    "permitExpiry",
    "permitType",
    "rcStatus",
    "docStatus",
    "docReview",
    "rejectionReason",
)

_GRACE_CONFIG_DOC = "transport_grace_window"
_GRACE_DEFAULTS = {
    "pickupGraceMinutes": 60,
    "dropGraceMinutes": 60,
    "autoCancelEnabled": False,
}
_PICKUP_STUCK_STATUSES = {"requested", "accepted", "arrivedPickup"}


@router.get("/transport/bookings/{booking_id}")
async def get_transport_booking_detail(
    booking_id: str,
    user: dict = Depends(current_admin_user),
):
    """Full trip detail for the dispatch monitor: the booking doc plus every
    related record — negotiation offers (`transport_bookings/{id}/offers`,
    written by the transport counter-offer flow), per-trip expenses
    (`transport_bookings/{id}/expenses`), waypoint history, last location ping,
    POD photos, fare and escrow fields."""
    booking = await get_doc("transport_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")

    offers = await query(f"transport_bookings/{booking_id}/offers", [], limit=200)
    offers.sort(key=lambda o: o.get("createdAt") or o.get("at") or "", reverse=True)
    expenses = await query(f"transport_bookings/{booking_id}/expenses", [], limit=200)
    expenses.sort(key=lambda e: e.get("createdAt") or "", reverse=True)

    parties = {}
    for uid in (booking.get("userId"), booking.get("transporterId")):
        if uid and uid not in parties:
            party = await get_doc("users", uid) or {}
            parties[uid] = {
                "id": uid,
                "name": party.get("name"),
                "phone": party.get("phone"),
            }

    if booking.get("lotId"):
        lot = await get_doc("market_lots", booking["lotId"])
        booking["lot"] = (
            {"crop": lot["crop"], "quantityQuintals": lot["quantityQuintals"], "expectedRate": lot["expectedRate"]}
            if lot
            else None
        )

    escrow = booking.get("escrow") or {}
    pod = booking.get("pod") or {}
    return {
        "booking": booking,
        "offers": offers,
        "expenses": expenses,
        "waypointsLog": booking.get("waypointsLog") or [],
        "lastLocation": booking.get("lastLocation"),
        "pod": pod or None,
        "podPhotos": pod.get("photos") or booking.get("podPhotos") or [],
        "escrow": escrow or None,
        "fare": booking.get("fare"),
        "payments": booking.get("payments") or [],
        "parties": parties,
    }


@router.get("/transport/bookings/{booking_id}/route")
async def get_transport_booking_route(
    booking_id: str,
    ctx: dict = Depends(admin_context),
):
    """Pickup→drop road route for the dispatch map. Mirrors
    routers/transport.py get_booking_route one-to-one — same provider call,
    same response fields, same routeCache persistence on the booking doc
    (legs are never persisted) — so console and app share one cache.
    Coords resolve from pickupGeo/dropGeo, falling back to the
    pickupCoords/dropCoords fields older instant bookings carry."""
    booking = await get_doc("transport_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    pickup = booking.get("pickupGeo") or booking.get("pickupCoords")
    drop = booking.get("dropGeo") or booking.get("dropCoords")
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
        "computedAt": _now(),
        "coordsKey": coords_key,
    }
    await set_doc("transport_bookings", booking_id, booking)
    return {**route, "bookingId": booking_id, "coordsKey": coords_key}


def _phone_tail(value) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    return digits[-10:] if len(digits) >= 10 else ""


def _vehicle_brief(vehicle: dict) -> dict:
    return {
        "id": vehicle.get("id"),
        "registrationNo": vehicle.get("registrationNo") or vehicle.get("vehicleNo") or "",
        "vehicleType": vehicle.get("vehicleType") or vehicle.get("type") or "",
        "capacityTonnes": vehicle.get("capacityTonnes"),
    }


@router.get("/transport/drivers")
async def list_all_transport_drivers(
    search: str | None = Query(None, description="matches id, name, phone, licence, transporter, vehicle"),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Every fleet-driver record across transporters (`users` docs with the
    driver profile and `fleetOwnerId`) plus drivers listed only on a vehicle,
    joined with the fleet owner's name/phone and assigned vehicles."""
    users_by_id = {u["id"]: u for u in await query("users", [], limit=2000) if u.get("id")}
    vehicles = await query("vehicles", [], limit=2000)

    def _is_driver(doc: dict) -> bool:
        profiles = doc.get("linkedProfiles") or []
        return "driver" in profiles or doc.get("primaryProfile") == "driver"

    team_drivers = [d for d in users_by_id.values() if _is_driver(d)]
    rows = []
    for driver in team_drivers:
        owner = users_by_id.get(driver.get("fleetOwnerId") or "") or {}
        d_phone = _phone_tail(driver.get("phone"))
        d_name = str(driver.get("name") or "").strip().lower()
        assigned = [
            v for v in vehicles
            if v.get("ownerId") == driver.get("fleetOwnerId")
            and (
                (d_phone and _phone_tail(v.get("driverPhone")) == d_phone)
                or (d_name and str(v.get("driverName") or "").strip().lower() == d_name)
            )
        ]
        rows.append(
            {
                "id": driver.get("id"),
                "name": driver.get("name"),
                "phone": driver.get("phone"),
                "licenceNo": driver.get("licenceNo") or driver.get("driverLicense") or "",
                "notes": driver.get("notes") or "",
                "active": driver.get("active", True),
                "status": driver.get("status", "active"),
                "fleetOwnerId": driver.get("fleetOwnerId"),
                "transporterName": owner.get("name"),
                "transporterPhone": owner.get("phone"),
                "assignedVehicles": [_vehicle_brief(v) for v in assigned],
                "vehicleIds": [v.get("id") for v in assigned],
                "source": "team",
                "editable": True,
                "createdAt": driver.get("createdAt"),
            }
        )

    for vehicle in vehicles:
        v_name = str(vehicle.get("driverName") or "").strip()
        v_phone_raw = str(vehicle.get("driverPhone") or "").strip()
        if not v_name and not v_phone_raw:
            continue
        v_phone = _phone_tail(v_phone_raw)
        v_name_l = v_name.lower()
        v_owner = vehicle.get("ownerId")
        already_listed = any(
            (v_phone and _phone_tail(d.get("phone")) == v_phone)
            or (v_owner == d.get("fleetOwnerId") and v_name_l and str(d.get("name") or "").strip().lower() == v_name_l)
            for d in team_drivers
        )
        if already_listed:
            continue
        owner = users_by_id.get(v_owner or "") or {}
        rows.append(
            {
                "id": f"vehdrv_{vehicle.get('id')}",
                "name": v_name or "Unnamed driver",
                "phone": v_phone_raw,
                "licenceNo": vehicle.get("driverLicense") or "",
                "notes": "",
                "active": vehicle.get("active", True),
                "status": "active" if vehicle.get("active", True) else "suspended",
                "fleetOwnerId": v_owner,
                "transporterName": owner.get("name"),
                "transporterPhone": owner.get("phone"),
                "assignedVehicles": [_vehicle_brief(vehicle)],
                "vehicleIds": [vehicle.get("id")],
                "source": "vehicle",
                "editable": False,
                "createdAt": vehicle.get("createdAt"),
            }
        )

    if search:
        needle = search.lower()
        keys = ("id", "name", "phone", "licenceNo", "transporterName", "transporterPhone", "fleetOwnerId")
        rows = [
            r for r in rows
            if any(needle in str(r.get(k) or "").lower() for k in keys)
            or any(needle in str(v.get("registrationNo") or "").lower() for v in r.get("assignedVehicles") or [])
        ]
    rows.sort(key=lambda r: r.get("createdAt") or "", reverse=True)
    total = len(rows)
    start = (page - 1) * pageSize
    return {"data": rows[start:start + pageSize], "page": page, "pageSize": pageSize, "total": total}


@router.get("/transport/vehicles")
async def list_all_transport_vehicles(
    status: str | None = Query(None, description="docStatus filter: pending | verified | rejected | suspended | all"),
    vehicleType: str | None = Query(None, description="case-insensitive vehicle type filter"),
    search: str | None = Query(None, description="matches id, registration number, owner, driver"),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    user: dict = Depends(current_admin_user),
):
    """Fleet-wide vehicle registry with document validity fields
    (insuranceExpiry / permitExpiry / fitnessExpiry / pucExpiry / rcStatus),
    pricing, document links, availability, and assigned driver details.

    `status=pending` keeps the operations-desk meaning of "awaiting a
    decision": any docStatus other than verified / suspended / rejected."""
    vehicles = await query("vehicles", [], limit=2000)
    users_by_id = {u["id"]: u for u in await query("users", [], limit=2000) if u.get("id")}

    rows = []
    for vehicle in vehicles:
        if status and status != "all":
            if status == "pending":
                if vehicle.get("docStatus") in ("verified", "suspended", "rejected"):
                    continue
            elif vehicle.get("docStatus") != status:
                continue
        v_type = vehicle.get("vehicleType") or vehicle.get("type") or ""
        if vehicleType and vehicleType.lower() not in v_type.lower():
            continue
        owner = users_by_id.get(vehicle.get("ownerId") or "") or {}
        row = {
            **{field: vehicle.get(field) for field in _VEHICLE_VALIDITY_FIELDS},
            "id": vehicle.get("id"),
            "ownerId": vehicle.get("ownerId"),
            "ownerName": owner.get("name"),
            "ownerPhone": owner.get("phone"),
            "ownerVillage": owner.get("village"),
            "vehicleType": vehicle.get("vehicleType") or v_type,
            "vehicleNo": vehicle.get("vehicleNo") or vehicle.get("registrationNo") or "",
            "type": vehicle.get("type") or v_type,
            "registrationNo": vehicle.get("registrationNo") or vehicle.get("vehicleNo") or "",
            "docStatus": vehicle.get("docStatus"),
            "capacityTonnes": vehicle.get("capacityTonnes"),
            "perKmRate": vehicle.get("perKmRate"),
            "baseFare": vehicle.get("baseFare"),
            "availableNow": bool(vehicle.get("availableNow")),
            "rcDocUrl": vehicle.get("rcDocUrl"),
            "insuranceDocUrl": vehicle.get("insuranceDocUrl"),
            "assignedDriverName": vehicle.get("driverName"),
            "driverPhone": vehicle.get("driverPhone"),
            "driverLicense": vehicle.get("driverLicense") or "",
            "homeLocation": vehicle.get("homeLocation"),
            "suspensionReason": vehicle.get("suspensionReason") or "",
            "updatedAt": vehicle.get("updatedAt"),
            "createdAt": vehicle.get("createdAt"),
        }
        rows.append(row)
    if search:
        needle = search.lower()
        keys = ("id", "registrationNo", "ownerName", "ownerPhone", "vehicleType", "ownerId", "assignedDriverName", "driverPhone")
        rows = [r for r in rows if any(needle in str(r.get(k) or "").lower() for k in keys)]
    rows.sort(key=lambda r: r.get("createdAt") or "", reverse=True)
    total = len(rows)
    start = (page - 1) * pageSize
    return {"data": rows[start:start + pageSize], "page": page, "pageSize": pageSize, "total": total}


# ===========================================================================
# Pickup grace window config + stuck-pickup exception monitor (SOP-08 §3)
# ===========================================================================

class GraceWindowIn(BaseModel):
    pickupGraceMinutes: Optional[int] = Field(default=None, ge=0, le=1440)
    dropGraceMinutes: Optional[int] = Field(default=None, ge=0, le=1440)
    autoCancelEnabled: Optional[bool] = None


async def _grace_window() -> dict:
    doc = await get_doc("platform_config", _GRACE_CONFIG_DOC)
    if not doc:
        return dict(_GRACE_DEFAULTS)
    merged = {**_GRACE_DEFAULTS, **{k: doc[k] for k in _GRACE_DEFAULTS if k in doc}}
    return merged


@router.get("/platform-config/grace-window")
async def get_grace_window(user: dict = Depends(current_admin_user)):
    """Pickup/drop grace window config used by the pickup-exception monitor."""
    cfg = await _grace_window()
    stored = await get_doc("platform_config", _GRACE_CONFIG_DOC) or {}
    return {
        **cfg,
        "updatedAt": stored.get("updatedAt"),
        "updatedBy": stored.get("updatedBy"),
    }


@router.put("/platform-config/grace-window")
async def update_grace_window(
    body: GraceWindowIn,
    ctx: dict = Depends(admin_mutation_context),
):
    existing = await get_doc("platform_config", _GRACE_CONFIG_DOC) or {}
    new_cfg = {
        **existing,
        **body.model_dump(exclude_none=True),
        "id": _GRACE_CONFIG_DOC,
        "updatedAt": _now(),
        "updatedBy": ctx["admin"].get("id"),
    }
    await set_doc("platform_config", _GRACE_CONFIG_DOC, new_cfg)
    await log_admin_action(
        ctx["admin"], "transport", "UPDATE_GRACE_WINDOW", _GRACE_CONFIG_DOC,
        existing, new_cfg, ctx["reason"], ctx["ip"],
    )
    return new_cfg


def _parse_dt(value) -> "datetime | None":
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@router.get("/exceptions/pickup")
async def list_pickup_exceptions(
    user: dict = Depends(current_admin_user),
):
    """Bookings stuck past the configured pickup grace: status in
    requested/accepted/arrivedPickup and the scheduled pickup slot
    (`pickupTime`, falling back to `date`) older than pickupGraceMinutes."""
    grace = await _grace_window()
    grace_minutes = int(grace.get("pickupGraceMinutes") or 0)
    now = datetime.now(timezone.utc)

    rows = []
    for booking in await query("transport_bookings", [], limit=2000):
        if booking.get("status") not in _PICKUP_STUCK_STATUSES:
            continue
        scheduled = _parse_dt(booking.get("pickupTime") or booking.get("date"))
        if scheduled is None:
            continue
        overdue = now - scheduled
        overdue_minutes = int(overdue.total_seconds() // 60)
        if overdue_minutes <= grace_minutes:
            continue
        rows.append(
            {
                "bookingId": booking.get("id"),
                "status": booking.get("status"),
                "pickup": booking.get("pickup"),
                "drop": booking.get("drop"),
                "commodity": booking.get("commodity"),
                "vehicleNo": booking.get("vehicleNo"),
                "driverName": booking.get("driverName"),
                "driverPhone": booking.get("driverPhone"),
                "userId": booking.get("userId"),
                "transporterId": booking.get("transporterId"),
                "scheduledPickupAt": booking.get("pickupTime") or booking.get("date"),
                "minutesOverdue": overdue_minutes,
                "graceMinutes": grace_minutes,
                "autoCancelEnabled": bool(grace.get("autoCancelEnabled")),
            }
        )
    rows.sort(key=lambda r: r["minutesOverdue"], reverse=True)
    return {"data": rows, "total": len(rows), "graceMinutes": grace_minutes, "generatedAt": _now()}


# ===========================================================================
# Superadmin console (Module 04.03) — equipment listings & booking requests
# Full management: add/edit listings, suspend/reject listings, and
# approve/decline/edit booking requests — all behind admin_mutation_context.
# ===========================================================================

class EquipmentListingIn(BaseModel):
    ownerId: str = ""
    name: str = Field(..., min_length=2)
    type: str = ""
    capacity: str = ""
    location: str = ""
    hourlyRate: float | None = Field(None, ge=0)
    active: bool = True
    docStatus: str = "pending"
    notes: str = ""


@router.post("/equipment", status_code=201)
async def admin_create_equipment(
    body: EquipmentListingIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Register an equipment listing on behalf of an owner."""
    equipment_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({
        "id": equipment_id,
        "createdBy": "admin",
        "adminId": _admin_id(ctx["admin"]),
        "createdAt": _now(),
        "updatedAt": _now(),
    })
    await set_doc("equipment", equipment_id, doc)
    await log_admin_action(
        ctx["admin"], "equipment", "equipment.create", equipment_id,
        None, {"name": body.name, "ownerId": body.ownerId}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "equipment": doc}


@router.put("/equipment/{equipment_id}")
async def admin_update_equipment(
    equipment_id: str,
    body: EquipmentListingIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Edit an equipment listing (details, rate, availability)."""
    equipment = await get_doc("equipment", equipment_id)
    if equipment is None:
        _error(404, "EQUIPMENT_NOT_FOUND", "equipment not found")
    previous = {k: equipment.get(k) for k in ("name", "type", "capacity", "location", "hourlyRate", "active", "docStatus")}
    doc = {**equipment, **body.model_dump(), "id": equipment_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_id(ctx["admin"]), "at": _now(), "action": "update"}}
    await set_doc("equipment", equipment_id, doc)
    await log_admin_action(
        ctx["admin"], "equipment", "equipment.update", equipment_id,
        previous, body.model_dump(), ctx["reason"], ctx["ip"],
    )
    return {"success": True, "equipment": doc}


class EquipmentSuspendIn(BaseModel):
    reason: str = Field("", description="suspension reason; recorded on the listing and in the audit log")


@router.post("/equipment/{equipment_id}/suspend")
async def admin_suspend_equipment(
    equipment_id: str,
    body: EquipmentSuspendIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Suspend a listing from public booking (docStatus -> suspended)."""
    equipment = await get_doc("equipment", equipment_id)
    if equipment is None:
        _error(404, "EQUIPMENT_NOT_FOUND", "equipment not found")
    previous = {"docStatus": equipment.get("docStatus"), "active": equipment.get("active")}
    equipment["docStatus"] = "suspended"
    equipment["suspensionReason"] = body.reason or ctx["reason"]
    equipment["active"] = False
    equipment["updatedAt"] = _now()
    await set_doc("equipment", equipment_id, equipment)
    owner_id = equipment.get("ownerId")
    if owner_id:
        await notify_user(
            owner_id,
            type="equipment_suspended",
            title="Listing suspended / लिस्टिंग निलंबित",
            body=f"{equipment.get('name', 'Listing')} — {equipment['suspensionReason']}",
            deepLink=f"/dashboard/p/equipment/my",
        )
    await log_admin_action(
        ctx["admin"], "equipment", "equipment.suspend", equipment_id,
        previous, {"docStatus": "suspended", "reason": equipment["suspensionReason"]}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "equipment": equipment}


@router.post("/equipment/{equipment_id}/reject")
async def admin_reject_equipment(
    equipment_id: str,
    body: EquipmentSuspendIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Reject an unverified listing application (docStatus -> rejected)."""
    equipment = await get_doc("equipment", equipment_id)
    if equipment is None:
        _error(404, "EQUIPMENT_NOT_FOUND", "equipment not found")
    previous = {"docStatus": equipment.get("docStatus"), "rejectionReason": equipment.get("rejectionReason")}
    equipment["docStatus"] = "rejected"
    equipment["rejectionReason"] = body.reason or ctx["reason"]
    equipment["updatedAt"] = _now()
    await set_doc("equipment", equipment_id, equipment)
    owner_id = equipment.get("ownerId")
    if owner_id:
        await notify_user(
            owner_id,
            type="equipment_rejected",
            title="Listing rejected / लिस्टिंग अस्वीकृत",
            body=f"{equipment.get('name', 'Listing')} — {equipment['rejectionReason']}",
            deepLink="/dashboard/p/equipment/my",
        )
    await log_admin_action(
        ctx["admin"], "equipment", "equipment.reject", equipment_id,
        previous, {"docStatus": "rejected", "reason": equipment["rejectionReason"]}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "equipment": equipment}


class EquipmentBookingReviewIn(BaseModel):
    reason: str = ""


@router.post("/equipment/bookings/{booking_id}/approve")
async def admin_approve_equipment_booking(
    booking_id: str,
    body: EquipmentBookingReviewIn | None = None,
    ctx: dict = Depends(admin_mutation_context),
):
    """Approve (accept) a pending booking request."""
    booking = await get_doc("equipment_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    previous = {"status": booking.get("status")}
    reason = (body.reason if body else "") or ctx["reason"]
    booking["status"] = "accepted"
    booking["adminReview"] = {"decision": "approved", "reason": reason, "by": _admin_id(ctx["admin"]), "at": _now()}
    booking["updatedAt"] = _now()
    await set_doc("equipment_bookings", booking_id, booking)
    if booking.get("userId"):
        await send_fcm_to_user(
            booking["userId"],
            "बुकिंग स्वीकृत",
            "आपकी मशीन बुकिंग प्लेटफ़ॉर्म द्वारा स्वीकृत की गई",
            {"type": "equipment_booking_approved", "bookingId": booking_id},
        )
    await log_admin_action(
        ctx["admin"], "equipment", "booking.approve", booking_id,
        previous, {"status": "accepted"}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "booking": booking}


@router.post("/equipment/bookings/{booking_id}/decline")
async def admin_decline_equipment_booking(
    booking_id: str,
    body: EquipmentBookingReviewIn | None = None,
    ctx: dict = Depends(admin_mutation_context),
):
    """Decline (reject) a pending booking request and release the slot."""
    booking = await get_doc("equipment_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    previous = {"status": booking.get("status")}
    reason = (body.reason if body else "") or ctx["reason"]
    booking["status"] = "rejected"
    booking["adminReview"] = {"decision": "rejected", "reason": reason, "by": _admin_id(ctx["admin"]), "at": _now()}
    booking["updatedAt"] = _now()
    await set_doc("equipment_bookings", booking_id, booking)
    slot = await get_doc("equipment_slots", booking.get("slotId") or "")
    if slot is not None and slot.get("status") == "booked":
        slot["status"] = "available"
        slot["bookedByName"] = None
        await set_doc("equipment_slots", slot["id"], slot)
    if booking.get("userId"):
        await send_fcm_to_user(
            booking["userId"],
            "बुकिंग अस्वीकृत",
            f"आपकी मशीन बुकिंग अस्वीकृत की गई: {reason}",
            {"type": "equipment_booking_rejected", "bookingId": booking_id, "reason": reason},
        )
    await log_admin_action(
        ctx["admin"], "equipment", "booking.decline", booking_id,
        previous, {"status": "rejected", "reason": reason}, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "booking": booking}


class EquipmentBookingEditIn(BaseModel):
    date: str | None = None
    slotId: str | None = None
    rentRupees: float | None = Field(None, ge=0)
    status: str | None = None
    notes: str | None = None


@router.put("/equipment/bookings/{booking_id}")
async def admin_update_equipment_booking(
    booking_id: str,
    body: EquipmentBookingEditIn,
    ctx: dict = Depends(admin_mutation_context),
):
    """Correct booking details (date/slot/rent/status) with an audit trail."""
    booking = await get_doc("equipment_bookings", booking_id)
    if booking is None:
        _error(404, "BOOKING_NOT_FOUND", "booking not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if not changes:
        _error(422, "NO_CHANGES", "provide at least one field to update")
    previous = {k: booking.get(k) for k in changes}
    doc = {**booking, **changes, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_id(ctx["admin"]), "at": _now(), "action": "update", "reason": ctx["reason"]}}
    await set_doc("equipment_bookings", booking_id, doc)
    await log_admin_action(
        ctx["admin"], "equipment", "booking.update", booking_id,
        previous, changes, ctx["reason"], ctx["ip"],
    )
    return {"success": True, "booking": doc}
