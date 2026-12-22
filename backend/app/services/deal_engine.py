"""Shared broker-deal engine helpers.

Historically these lived in `app.routers.broker` (the broker persona was
removed from the platform); the farmer-facing deal surfaces
(`app.routers.farmer_deals`) still run on the same deal collections, so the
engine helpers live here now. Deals themselves are no longer creatable — no
active persona creates them — but farmer-side views/respond/dispute endpoints
remain functional over existing (legacy) deal documents.
"""

import re
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app.core.db import query, set_doc

# counter-offer rounds cap — at 3 the deal locks to accept/decline.
COUNTER_ROUND_CAP = 3
MAX_EVIDENCE_PER_DEAL = 20
# Evidence on a disputed deal is frozen until the dispute resolves.
DISPUTE_SLA_HOURS = 72
# the typed vault opens to both parties only after the deal is accepted.
VAULT_OPEN_STATUSES = ("accepted", "in_transit", "completed")


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


def _last10(phone: str) -> str:
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    return digits[-10:]


def _mask_plate(number: str) -> str:
    """Mask an Indian vehicle plate for display — keep the first two
    segments (state + RTO code) and the last segment, mask the middle:
    "MH 12 AB 3456" -> "MH 12 •• 3456". The full plate stays stored."""
    segments = str(number or "").split()
    if len(segments) >= 3:
        return " ".join([segments[0], segments[1], "••", segments[-1]])
    if len(segments) == 2:
        return f"{segments[0]} •• {segments[1]}"
    return "••"


def _serialize_deal(deal: dict) -> dict:
    """Single deal serializer — masks the vehicle plate everywhere a deal doc
    leaves the API (detail, list, farmer side)."""
    out = dict(deal)
    vehicle = out.get("vehicle")
    if vehicle and vehicle.get("vehicleNumber"):
        masked = dict(vehicle)
        masked["vehicleNumber"] = _mask_plate(masked["vehicleNumber"])
        out["vehicle"] = masked
    return out


async def _assert_counter_round_available(deal_id: str):
    """At 3 counter rounds the deal locks to accept/decline."""
    messages = await query("deal_messages", [("dealId", "==", deal_id)], limit=500)
    rounds = sum(1 for m in messages if m.get("amountOffer") is not None)
    if rounds >= COUNTER_ROUND_CAP:
        _error(
            409,
            "COUNTER_LIMIT_REACHED",
            f"counter limit reached ({COUNTER_ROUND_CAP} rounds) — the deal is locked to accept or decline",
        )


MODERATION_PATTERNS = [
    ("phone", re.compile(r"(\+?91[\s-]?)?[6-9]\d{9}")),
    ("upi_id", re.compile(r"[a-zA-Z0-9._-]{2,}@(upi|ybl|okhdfcbank|okicici|oksbi|paytm|phonepe)", re.I)),
    ("external_link", re.compile(r"(https?://|www\.)", re.I)),
]
MODERATION_STRIKE_LIMIT = 3


async def moderate_deal_text(text: str, uid: str):
    """Server-side moderation for deal messages: phone numbers, UPI IDs and
    external links are rejected and strike-laddered per sender."""
    if not text:
        return
    hits = [label for label, pattern in MODERATION_PATTERNS if pattern.search(text)]
    if not hits:
        return
    from app.services.users import get_user

    user = await get_user(uid) or {}
    strikes = int(user.get("moderationStrikes", 0)) + 1
    user["moderationStrikes"] = strikes
    await set_doc("users", uid, user)
    if strikes >= MODERATION_STRIKE_LIMIT:
        user["messagingRestricted"] = True
        await set_doc("users", uid, user)
        _error(
            429,
            "MESSAGING_RESTRICTED",
            f"messaging restricted after {MODERATION_STRIKE_LIMIT} strikes — contact support",
        )
    _error(
        422,
        "MESSAGE_BLOCKED",
        "phone numbers, UPI IDs and external links are not allowed in deal chat",
        {"text": f"blocked: {', '.join(hits)}", "strikes": strikes},
    )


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
