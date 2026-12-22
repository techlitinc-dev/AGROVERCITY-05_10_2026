"""Cross-persona user activity feed for the superadmin notification bell.

Reads a small newest-first slice (single-field order_by, no composite index)
from each persona's action collections, resolves actor display names in one
concurrent batch, and normalizes events into a single timeline.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any

from app.core.db import get_doc, latest
from app.services import course_access

PER_SOURCE_LIMIT = 25

PERSONA_LABELS = {
    "farmer": "Farmer",
    "agriVyapari": "Agri Vyapari",
    "gurukulInstructor": "Gurukul Instructor",
    "transporter": "Transporter",
    "equipmentOwner": "Equipment Owner",
    "farmLandlord": "Farm Landlord",
    "agriMarketSeller": "Agri Market Seller",
    "milkVendor": "Milk Vendor",
    "womenHub": "Women Hub",
    "platform": "Platform",
}

_PERSONA_ALIASES = {
    "farmer": "farmer",
    "broker": "agriVyapari",
    "agrivyapari": "agriVyapari",
    "agri_vyapari": "agriVyapari",
    "vyapari": "agriVyapari",
    "instructor": "gurukulInstructor",
    "gurukulinstructor": "gurukulInstructor",
    "gurukul_instructor": "gurukulInstructor",
    "transport": "transporter",
    "transporter": "transporter",
    "equipmentowner": "equipmentOwner",
    "equipment_owner": "equipmentOwner",
    "farmlandlord": "farmLandlord",
    "farm_landlord": "farmLandlord",
    "seller": "agriMarketSeller",
    "agrimarketseller": "agriMarketSeller",
    "agri_market_seller": "agriMarketSeller",
    "dairymanager": "milkVendor",
    "milkvendor": "milkVendor",
    "milk_vendor": "milkVendor",
    "milkseller": "milkVendor",
    "womenhub": "womenHub",
    "women_hub": "womenHub",
}


def normalize_persona(raw: Any) -> str:
    if raw in PERSONA_LABELS:
        return str(raw)
    key = str(raw or "").strip().lower()
    return _PERSONA_ALIASES.get(key, "farmer")


def _ts(doc: dict, field: str) -> str:
    val = doc.get(field) or doc.get("createdAt") or ""
    return str(val) if val else ""


def _doc_key(d: dict) -> str:
    return str(d.get("id") or d.get("caseId") or d.get("bookingId") or "")


def _clip(text: Any, n: int = 120) -> str:
    s = str(text or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _money(val: Any) -> str:
    if val is None or val == "":
        return ""
    try:
        return f"₹{float(val):,.0f}"
    except (TypeError, ValueError):
        return f"₹{val}"


def _user_name(user: dict | None, fallback: str = "User") -> str:
    if not user:
        return fallback
    return (
        user.get("name")
        or user.get("fullName")
        or user.get("businessName")
        or user.get("phone")
        or fallback
    )


def _user_persona(user: dict | None) -> str:
    if not user:
        return "farmer"
    return normalize_persona(user.get("activeProfile") or user.get("primaryProfile"))


async def _read(collection: str, ts_field: str) -> list[dict]:
    try:
        return await latest(collection, order_field=ts_field, limit=PER_SOURCE_LIMIT)
    except Exception:
        return []


def _user_events(rows: list[dict]) -> list[dict]:
    out = []
    for d in rows:
        if d.get("isAdmin") or d.get("adminRole") or str(d.get("id", "")).startswith("admin-"):
            continue
        uid = d.get("id")
        if not uid:
            continue
        persona = _user_persona(d)
        place = d.get("village") or d.get("district") or d.get("state") or d.get("phone") or ""
        name = _user_name(d)
        out.append({
            "docKey": f"user_signup:{uid}",
            "ts": _ts(d, "createdAt"),
            "persona": persona,
            "kind": "user_signup",
            "actorId": uid,
            "actorName": name,
            "title": f"New {PERSONA_LABELS.get(persona, persona)} registered",
            "detail": _clip(f"{name}{' · ' + place if place else ''}"),
            "status": d.get("kycStatus") or "",
            "link": f"/users/{uid}",
            "needsAction": False,
        })
    return out


def _persona_added_events(rows: list[dict]) -> list[dict]:
    out = []
    for d in rows:
        if d.get("isAdmin") or d.get("adminRole") or str(d.get("id", "")).startswith("admin-"):
            continue
        uid = d.get("id")
        added_map = d.get("personaAddedAt") or {}
        if not uid or not isinstance(added_map, dict):
            continue
        place = d.get("village") or d.get("district") or d.get("state") or d.get("phone") or ""
        for raw_persona, added_ts in added_map.items():
            if not added_ts:
                continue
            persona = normalize_persona(raw_persona)
            label = PERSONA_LABELS.get(persona, persona)
            out.append({
                "docKey": f"persona_added:{uid}:{persona}:{added_ts}",
                "ts": str(added_ts),
                "persona": persona,
                "kind": "persona_added",
                "actorId": uid,
                "actorName": _user_name(d),
                "title": f"{label} persona added",
                "detail": _clip(f"{place} · Added to existing account" if place else "Added to existing account"),
                "status": d.get("kycStatus") or "",
                "link": f"/users/{uid}",
                "needsAction": False,
            })
    return out


def _teacher_profile_events(rows: list[dict]) -> list[dict]:
    out = []
    for d in rows:
        uid = d.get("userId") or d.get("id")
        if not uid:
            continue
        out.append({
            "docKey": f"instructor_profile_created:{uid}",
            "ts": _ts(d, "createdAt"),
            "persona": "gurukulInstructor",
            "kind": "persona_added",
            "actorId": uid,
            "actorName": "",
            "fallbackName": d.get("name") or "Instructor",
            "title": "Gurukul Instructor profile created",
            "detail": _clip(d.get("qualification") or d.get("institution") or "Instructor profile saved"),
            "status": "verified" if d.get("isVerified") else "pending",
            "link": f"/users/{uid}",
            "needsAction": False,
        })
    return out


def _certificate_events(rows: list[dict]) -> list[dict]:
    out = []
    for d in rows:
        uid = d.get("userId") or ""
        cid = d.get("courseId") or ""
        pid = d.get("id") or (f"{uid}_{cid}" if uid and cid else "")
        if not pid:
            continue
        status = course_access.certificate_status(d)
        if status == course_access.CERT_STATUS_NONE:
            continue
        out.append({
            "docKey": f"certificate_verification:{pid}",
            "ts": _ts(d, "certificateRequestedAt"),
            "persona": "gurukulInstructor",
            "kind": "certificate_verification",
            "actorId": d.get("instructorId") or "",
            "actorName": "",
            "title": f"Course certificate — {d.get('studentName') or 'Student'}",
            "detail": _clip(f"{d.get('courseTitle') or 'Course'} · {status.replace('_', ' ')}"),
            "status": status,
            "link": "/common/courses",
            "needsAction": status == course_access.CERT_STATUS_PENDING,
        })
    return out


def _simple_events(
    rows: list[dict],
    *,
    ts_field: str,
    persona: str,
    kind: str,
    actor_field: str,
    name_field: str | None,
    title_fn,
    detail_fn,
    link: str,
    action_fn,
) -> list[dict]:
    out = []
    for d in rows:
        doc_key = _doc_key(d)
        if not doc_key:
            continue
        status = str(d.get("status") or d.get("moderationStatus") or "")
        out.append({
            "docKey": f"{kind}:{doc_key}",
            "ts": _ts(d, ts_field),
            "persona": normalize_persona(d.get("persona")) if persona == "auto" else persona,
            "kind": kind,
            "actorId": d.get(actor_field) or "",
            "actorName": (d.get(name_field) if name_field else None) or "",
            "title": title_fn(d),
            "detail": detail_fn(d),
            "status": status,
            "link": link,
            "needsAction": bool(action_fn(d)),
        })
    return out


async def build_activity_feed(limit: int = 80) -> dict:
    specs = [
        ("users", "createdAt", _user_events),
        ("users", "updatedAt", _persona_added_events),
        ("teacher_profiles", "createdAt", _teacher_profile_events),
        ("kyc_cases", "submittedAt", lambda r: _simple_events(
            r, ts_field="submittedAt", persona="auto", kind="kyc_submitted",
            actor_field="userId", name_field=None,
            title_fn=lambda d: f"KYC submitted ({len(d.get('docs') or [])} document(s))",
            detail_fn=lambda d: "Waiting for KYC review" if d.get("status") not in ("verified", "approved") else "KYC reviewed",
            link="/kyc",
            action_fn=lambda d: d.get("status") not in ("verified", "approved", "rejected"),
        )),
        ("market_lots", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="farmer", kind="produce_posted",
            actor_field="farmerId", name_field=None,
            title_fn=lambda d: f"Produce posted — {d.get('crop', 'Crop')} ({d.get('quantityQuintals', '')} qtl)",
            detail_fn=lambda d: f"Expected {_money(d.get('expectedRate'))}/qtl · {d.get('village') or d.get('location') or ''}",
            link="/ops/lots",
            action_fn=lambda d: d.get("status") == "pending_review",
        )),
        ("broker_deals", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="agriVyapari", kind="deal_created",
            actor_field="brokerId", name_field="brokerName",
            title_fn=lambda d: f"Deal offer to farmer — {d.get('crop') or d.get('commodity') or 'Produce'}",
            detail_fn=lambda d: f"Status: {d.get('status') or 'negotiating'}",
            link="/personas/agri-vyapari",
            action_fn=lambda d: False,
        )),
        ("demands", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="agriVyapari", kind="demand_posted",
            actor_field="buyerId", name_field="buyerName",
            title_fn=lambda d: f"Requirement posted — {d.get('crop') or d.get('commodity') or d.get('title') or 'Produce'}",
            detail_fn=lambda d: f"Qty: {d.get('quantityQuintals') or d.get('quantity') or '—'} · {d.get('state') or ''}",
            link="/ops/vyapari_requirements",
            action_fn=lambda d: False,
        )),
        ("orders", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="agriMarketSeller", kind="order_placed",
            actor_field="userId", name_field=None,
            title_fn=lambda d: f"Marketplace order placed ({_money(d.get('finalTotal') or d.get('total'))})",
            detail_fn=lambda d: f"{len(d.get('items') or [])} item(s) · {d.get('paymentMethod') or ''} · {d.get('status') or ''}",
            link="/ops/marketplace_orders",
            action_fn=lambda d: False,
        )),
        ("courses", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="gurukulInstructor", kind="course_submitted",
            actor_field="instructorId", name_field="instructorName",
            title_fn=lambda d: f"Course submitted — {d.get('title', 'Untitled course')}",
            detail_fn=lambda d: f"{d.get('category') or ''} · {d.get('status') or ''}",
            link="/common/courses",
            action_fn=lambda d: d.get("moderationStatus") in ("pending_review", "pending")
            or d.get("status") in ("pendingReview", "pending_review"),
        )),
        ("course_purchases", "certificateRequestedAt", _certificate_events),
        ("transport_bookings", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="transporter", kind="transport_booking",
            actor_field="userId", name_field="farmerName",
            title_fn=lambda d: f"Transport booking — {d.get('commodity') or d.get('vehicleType') or 'Load'}",
            detail_fn=lambda d: f"{d.get('pickup') or ''} → {d.get('drop') or ''} · {_money(d.get('fare'))} · {d.get('status') or ''}",
            link="/ops/transport_bookings",
            action_fn=lambda d: d.get("status") in ("requested", "pending"),
        )),
        ("transport_loads", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="farmer", kind="transport_load",
            actor_field="userId", name_field="farmerName",
            title_fn=lambda d: f"Load posted — {d.get('crop') or 'Produce'} ({d.get('quantityQuintals', '')} qtl)",
            detail_fn=lambda d: f"{d.get('pickupLocation') or ''} → {d.get('dropLocation') or ''} · bids: {d.get('bidsCount', 0)}",
            link="/ops/transporter_load_board",
            action_fn=lambda d: False,
        )),
        ("equipment_bookings", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="equipmentOwner", kind="equipment_booking",
            actor_field="userId", name_field="farmerName",
            title_fn=lambda d: f"Equipment booking — {d.get('slotName') or d.get('date') or 'Machine'}",
            detail_fn=lambda d: f"{_money(d.get('priceRupees'))} · {d.get('status') or ''}",
            link="/ops/equipment_owner_bookings",
            action_fn=lambda d: d.get("status") == "pending",
        )),
        ("equipment_damage_claims", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="equipmentOwner", kind="equipment_claim",
            actor_field="ownerId", name_field=None,
            title_fn=lambda d: f"Equipment damage claim — {_money(d.get('estimatedRepairCostRupees'))}",
            detail_fn=lambda d: _clip(f"{d.get('equipmentName') or ''} · {d.get('description') or ''}"),
            link="/ops/equipment_damage_claims",
            action_fn=lambda d: d.get("status") != "resolved",
        )),
        ("equipment_disputes", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="equipmentOwner", kind="dispute_opened",
            actor_field="openedBy", name_field=None,
            title_fn=lambda d: f"Equipment dispute opened — {d.get('category') or 'Claim'}",
            detail_fn=lambda d: _clip(d.get("description") or f"Claim {_money(d.get('claimRupees'))}"),
            link="/ops/disputes",
            action_fn=lambda d: d.get("status") == "open",
        )),
        ("deal_disputes", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="agriVyapari", kind="dispute_opened",
            actor_field="createdBy", name_field=None,
            title_fn=lambda d: f"Deal dispute opened — {d.get('category') or 'Deal issue'}",
            detail_fn=lambda d: _clip(d.get("reason") or "Deal disputed"),
            link="/ops/disputes",
            action_fn=lambda d: d.get("status") == "open",
        )),
        ("land_listings", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="farmLandlord", kind="land_listing",
            actor_field="landlordId", name_field="landlordName",
            title_fn=lambda d: f"Land listed for lease — {d.get('village') or d.get('location') or 'Land'}",
            detail_fn=lambda d: f"{d.get('areaAcres') or d.get('area') or '—'} acre · {_money(d.get('expectedRentRupees'))}/mo",
            link="/ops/farm_landlord_listings",
            action_fn=lambda d: d.get("landDocumentsStatus") == "pending",
        )),
        ("lease_requests", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="farmLandlord", kind="lease_request",
            actor_field="farmerId", name_field="farmerName",
            title_fn=lambda d: "Lease request sent to landlord",
            detail_fn=lambda d: f"{_money(d.get('proposedRentRupees') or d.get('offeredRentRupees'))}/mo · {d.get('durationMonths') or 12} mo · {d.get('status') or ''}",
            link="/ops/farm_landlord_lease_requests",
            action_fn=lambda d: d.get("status") == "pending",
        )),
        ("support_conversations", "createdAt", lambda r: _simple_events(
            r, ts_field="createdAt", persona="auto", kind="support_chat",
            actor_field="uid", name_field=None,
            title_fn=lambda d: f"Support chat — {d.get('category') or 'Help request'}",
            detail_fn=lambda d: _clip(f"{d.get('question') or ''} ({d.get('outcome') or ''})"),
            link="/personas/farmer/chats",
            action_fn=lambda d: d.get("outcome") not in ("resolved", "answered"),
        )),
    ]

    results = await asyncio.gather(*(_read(col, ts_field) for col, ts_field, _ in specs))
    events: list[dict] = []
    for (_, _, mapper), rows in zip(specs, results):
        for e in mapper(rows):
            e["id"] = e.pop("docKey")
            events.append(e)

    missing_uids = sorted({
        e["actorId"]
        for e in events
        if e["actorId"] and (not e["actorName"] or e["persona"] == "auto")
    })
    user_map: dict[str, dict] = {}
    if missing_uids:
        users = await asyncio.gather(*(get_doc("users", uid) for uid in missing_uids))
        user_map = {u["id"]: u for u in users if u and u.get("id")}

    now_iso = datetime.now(timezone.utc).isoformat()
    explicit_added = {
        e["actorId"] for e in events if e["id"].startswith("persona_added:")
    }
    instructor_signups = {
        e["actorId"] for e in events if e["kind"] == "user_signup" and e["persona"] == "gurukulInstructor"
    }
    kept: list[dict] = []
    for e in events:
        user = user_map.get(e["actorId"])
        if e["id"].startswith("instructor_profile_created:"):
            if e["actorId"] in explicit_added or e["actorId"] in instructor_signups:
                continue
            if user and (user.get("isAdmin") or user.get("adminRole")):
                continue
        if not e["actorName"]:
            e["actorName"] = _user_name(user, e.get("fallbackName") or "User")
        e.pop("fallbackName", None)
        if e["persona"] == "auto":
            e["persona"] = _user_persona(user)
        if not e["ts"]:
            e["ts"] = now_iso
        kept.append(e)

    events = kept
    events.sort(key=lambda e: e["ts"], reverse=True)
    trimmed = events[:limit]
    for e in trimmed:
        e["personaLabel"] = PERSONA_LABELS.get(e["persona"], e["persona"])
    return {
        "data": trimmed,
        "total": len(trimmed),
        "serverTime": now_iso,
    }
