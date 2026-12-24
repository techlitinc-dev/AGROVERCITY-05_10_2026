import logging
import uuid
from datetime import datetime, timezone

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.db import count, get_doc, latest, query, set_doc
from app.core.deps import current_user_id
from app.core.ratelimit import hit
from app.routers.purchases import TERMINAL_STATUSES
from app.services import chat_moderation
from app.services.ai import privacy
from app.services.chat import (
    contains_banned_content,
    ensure_batch_room,
    ensure_chat_room,
    ensure_direct_room,
    ensure_offer_room,
    first_name,
    record_strike,
)
from app.services.notify import notify_user
from app.services.users import get_user
from app.services.verification import is_identity_verified

router = APIRouter(prefix="/chat", tags=["chat"])

log = logging.getLogger(__name__)

MAX_TEXT_LEN = 500  # spec §4.2
MIN_MESSAGE_GAP_SECONDS = 2  # light rate limit (spec §4.2 rate-limits)
OFFER_TERMINAL_STATUSES = ("accepted", "rejected", "withdrawn", "expired")


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _clean_chat_image(uid: str, url: str) -> tuple[str, bytes | None]:
    """Fetch the image, strip EXIF, re-upload. Returns (cleaned_url, cleaned_bytes).

    Falls back to the original URL (and no bytes) when the fetch or the strip
    fails — this path makes no AI calls, so it works with the AI flag off.
    """
    import httpx

    from app.services.storage import signed_download_url, upload_user_file

    try:
        async with httpx.AsyncClient(timeout=10.0) as http:
            response = await http.get(url)
            response.raise_for_status()
            raw = response.content
    except Exception as exc:  # noqa: BLE001 — never block a chat send on the fetch
        log.warning("chat image fetch failed (%s) — storing original url", exc)
        return url, None
    try:
        cleaned = chat_moderation.strip_exif(raw)
        blob_path, _ = upload_user_file(uid, cleaned, "chat.jpg", "image/jpeg", prefix="chat")
        return signed_download_url(blob_path), cleaned
    except Exception as exc:  # noqa: BLE001 — keep the original if Pillow/storage fails
        log.warning("chat image exif strip failed (%s) — storing original url", exc)
        return url, None


async def _load_room(room_id: str, uid: str) -> tuple[dict, bool]:
    """Return (room, terminal). terminal=True → read-only archive.

    Rooms: `kind` "purchase" (booking-gated, spec §4.1), "offer"
    (negotiation thread), "direct" (simple 1:1), or "transport" (trip
    booking chat — unlocked by the ACCEPTED event). Deal closure still goes
    through the structured engines; chat is the coordination layer.
    """
    room = await get_doc("chat_rooms", room_id)
    if room is None:
        batch = await get_doc("course_batches", room_id)
        if batch is not None:
            room = await ensure_batch_room(batch, [])
        else:
            purchase = await get_doc("purchases", room_id)
            if purchase is not None:
                room = await ensure_chat_room(purchase)
            else:
                offer = await get_doc("offers", room_id)
                if offer is None:
                    _error(404, "ROOM_NOT_FOUND", "chat room not found")
                room = await ensure_offer_room(offer)
    kind = room.get("kind") or "purchase"
    if kind == "batch":
        # WS-02 task 2.35: batch group chat. The instructor is admin and confirmed
        # (`paid`) enrollments are the members; `memberIds` is refreshed on every
        # read so revoked enrollments lose access. A sealed room or a completed
        # batch makes the thread read-only.
        batch = await get_doc("course_batches", room.get("batchId") or room["id"]) or {}
        purchases = await query(
            "course_purchases", [("courseId", "==", batch.get("courseId"))], limit=2000
        )
        room["memberIds"] = [
            p.get("userId") for p in purchases if p.get("status") == "paid" and p.get("userId")
        ]
        await set_doc("chat_rooms", room["id"], room)
        if uid != room.get("instructorId") and uid not in room["memberIds"]:
            _error(403, "CHAT_LOCKED_FOR_BOOKING", "chat unlocks for confirmed enrollments only")
        terminal = bool(room.get("sealed")) or batch.get("status") == "completed"
        return room, terminal
    if uid not in (room.get("farmerId"), room.get("buyerId")):
        _error(403, "CHAT_LOCKED_FOR_BOOKING", "chat unlocks between deal parties only")
    if kind == "direct":
        terminal = False  # direct conversations never close
    elif kind == "offer":
        offer = await get_doc("offers", room_id) or {}
        terminal = offer.get("status") in OFFER_TERMINAL_STATUSES
    elif kind == "transport":
        booking = await get_doc("transport_bookings", room_id) or {}
        terminal = booking.get("status") in ("delivered", "cancelled")
    else:
        purchase = await get_doc("purchases", room_id) or {}
        terminal = purchase.get("status") in TERMINAL_STATUSES
    return room, terminal


def _side(room: dict, uid: str) -> str:
    return "farmer" if uid == room.get("farmerId") else "buyer"


async def _room_view(room: dict, uid: str) -> dict:
    is_farmer = uid == room.get("farmerId")
    unread = not (room.get("readByFarmer") if is_farmer else room.get("readByBuyer"))
    unread_count = 0
    if unread:
        # Aggregation COUNT (~1 billed read) instead of scanning every message
        # in the room to count the other party's messages.
        other_id = room.get("buyerId") if is_farmer else room.get("farmerId")
        if other_id:
            unread_count = await count(
                f"chat_rooms/{room['id']}/messages", [("fromId", "==", other_id)]
            )
    counterparty_id = room.get("buyerId") if is_farmer else room.get("farmerId")
    counterparty = await get_user(counterparty_id) if counterparty_id else None
    kind = room.get("kind") or "purchase"
    # Persona bucket so the chat UI can group threads per persona instead of
    # merging every persona's conversations into one flat list. The stamped
    # partyPersonas (set at room creation) win — they never change when a
    # party switches their active profile; the counterparty's live
    # activeProfile is only the fallback for legacy unscoped rooms.
    party_personas = room.get("partyPersonas") or {}
    my_persona = party_personas.get(uid) or ""
    if kind == "batch":
        persona_bucket = "academy"
    elif kind == "transport":
        persona_bucket = "transport"
    else:
        persona_bucket = (
            party_personas.get(counterparty_id)
            or (counterparty or {}).get("activeProfile")
            or kind
            or "direct"
        )
    return {
        **room,
        "kind": kind,
        "counterpartyName": room.get("buyerName") if is_farmer else room.get("farmerName"),
        "counterpartyTrustTier": (counterparty or {}).get("trustTier"),
        "counterpartyVerified": await is_identity_verified(counterparty),
        "counterpartyPersona": persona_bucket,
        "myPersona": my_persona,
        "unread": unread,
        "unreadCount": unread_count,
    }


@router.get("/rooms")
async def list_rooms(
    persona: str = Query(""),
    uid: str = Depends(current_user_id),
):
    """All my deal threads — offer negotiations + booking chats (spec G1:
    no user directory exists; threads appear only around a live offer or
    confirmed booking).

    2026-12-24: `?persona=` scopes the list to ONE persona's windows — a
    user logged into several personas gets strictly separate chat pages
    (rooms carry the persona pair stamped at creation; unscoped legacy
    rooms appear only in the unfiltered list, never mixed into a persona
    page)."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    as_farmer = await query("chat_rooms", [("farmerId", "==", uid)], limit=500)
    as_buyer = await query("chat_rooms", [("buyerId", "==", uid)], limit=500)
    rooms = as_farmer + as_buyer
    rooms.sort(key=lambda r: r.get("lastMessageAt") or r.get("createdAt", ""), reverse=True)
    # Concurrent room views — each is ~2 reads after the unread-count
    # aggregation, so the room list no longer serializes a full message scan
    # per room.
    views = await asyncio.gather(*[_room_view(r, uid) for r in rooms])
    if persona:
        views = [v for v in views if v.get("myPersona") == persona]
    return {"data": list(views), "total": len(views)}


@router.get("/rooms/{room_id}")
async def get_room(room_id: str, uid: str = Depends(current_user_id)):
    room, terminal = await _load_room(room_id, uid)
    return {**await _room_view(room, uid), "terminal": terminal}


class MessageIn(BaseModel):
    text: str = Field(default="", max_length=MAX_TEXT_LEN)
    imageUrl: str = ""
    # Voice notes (OGG/WebM from the in-app recorder).
    audioUrl: str = ""
    # WS-02 task 2.36(f): in-platform lesson cards (gated content module only).
    lessonCardId: str = ""


class DirectChatIn(BaseModel):
    """Open a simple direct chat scoped to a listing: the other party is the
    lot's farmer, the demand's buyer, a vehicle's owner, an accepted booking's
    transporter, a resale listing's seller, a mall product's seller, an export
    quote's counterparty, or the counterparty of an accepted purchase (chat
    opens only after the request is accepted). One stable room per user pair."""

    lotId: str = ""
    demandId: str = ""
    vehicleId: str = ""
    bookingId: str = ""
    listingId: str = ""
    productId: str = ""
    quoteId: str = ""
    purchaseId: str = ""
    # Equipment rental (2026-12-22): negotiation chat between the farmer and
    # the equipment owner for a live booking (pending / countered / booked) —
    # the booking-scoped /equipment/bookings/{id}/chat-room stays gated on
    # confirmation + e-sign; this is the pre-confirmation negotiation window.
    equipmentBookingId: str = ""
    # 2026-12-24: the caller's persona — the app passes whichever module
    # opened the chat so the room is stamped for that persona (a user with
    # several linked personas gets separate windows per persona). Falls back
    # to the caller's activeProfile when empty.
    persona: str = ""


@router.post("/direct")
async def open_direct_chat(body: DirectChatIn, uid: str = Depends(current_user_id)):
    if not (body.lotId or body.demandId or body.vehicleId or body.bookingId or body.listingId or body.productId or body.quoteId or body.purchaseId or body.equipmentBookingId):
        _error(422, "VALIDATION_ERROR", "lotId, demandId, vehicleId, bookingId, listingId, productId, quoteId, purchaseId or equipmentBookingId is required")
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    if body.purchaseId:
        # The chat window opens only after the request is accepted: a purchase
        # exists solely because an offer/request was accepted, and a cancelled
        # deal loses chat access again.
        purchase = await get_doc("purchases", body.purchaseId)
        if purchase is None:
            _error(404, "PURCHASE_NOT_FOUND", "purchase not found")
        if uid not in (purchase.get("buyerId"), purchase.get("farmerId")):
            _error(403, "PURCHASE_FORBIDDEN", "not a purchase participant")
        if purchase.get("status") == "cancelled":
            _error(409, "CHAT_NOT_AVAILABLE", "chat is closed for cancelled deals")
        room = await ensure_chat_room(purchase)
        return await _room_view(room, uid)
    initiator_persona = (body.persona or user.get("activeProfile") or "").strip()
    counterparty_persona = ""
    if body.lotId:
        lot = await get_doc("market_lots", body.lotId)
        if lot is None:
            _error(404, "LOT_NOT_FOUND", "lot not found")
        if lot.get("farmerId") == uid:
            _error(400, "OWN_LISTING", "this is your own listing")
        counterparty_id = lot["farmerId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = "farmer"
        crop = lot.get("crop", "")
    elif body.demandId:
        demand = await get_doc("demands", body.demandId)
        if demand is None:
            _error(404, "DEMAND_NOT_FOUND", "demand not found")
        if demand.get("buyerId") == uid:
            _error(400, "OWN_LISTING", "this is your own demand")
        counterparty_id = demand["buyerId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = counterparty.get("activeProfile") or "vyapari"
        crop = demand.get("crop", "")
    elif body.vehicleId:
        # Business inquiry to a vehicle owner (pre-booking). The booking-gated
        # trip chat (ensure_transport_room) takes over once a booking is accepted.
        vehicle = await get_doc("vehicles", body.vehicleId)
        if vehicle is None:
            _error(404, "VEHICLE_NOT_FOUND", "vehicle not found")
        if vehicle.get("ownerId") == uid:
            _error(400, "OWN_LISTING", "this is your own vehicle")
        counterparty_id = vehicle["ownerId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = "transporter"
        crop = vehicle.get("vehicleType", "")
    elif body.listingId:
        # Business inquiry to a resale listing's seller.
        listing = await get_doc("resale_listings", body.listingId)
        if listing is None:
            _error(404, "LISTING_NOT_FOUND", "resale listing not found")
        if listing.get("sellerId") == uid:
            _error(400, "OWN_LISTING", "this is your own listing")
        counterparty_id = listing["sellerId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = counterparty.get("activeProfile") or ""
        crop = listing.get("crop", "")
    elif body.productId:
        # Business inquiry to a Krishi Mall product's seller (products coll).
        product = await get_doc("products", body.productId)
        if product is None:
            _error(404, "PRODUCT_NOT_FOUND", "product not found")
        if product.get("sellerId") == uid:
            _error(400, "OWN_LISTING", "this is your own product")
        counterparty_id = product["sellerId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = "agriMarketSeller"
        crop = product.get("category", "")
    elif body.quoteId:
        # Export negotiation: the exporter and the quoting seller.
        quote = await get_doc("export_quotes", body.quoteId)
        if quote is None:
            _error(404, "QUOTE_NOT_FOUND", "export quote not found")
        if uid not in (quote.get("exporterId"), quote.get("sellerId")):
            _error(403, "QUOTE_FORBIDDEN", "you are not a party to this quote")
        if quote.get("exporterId") == quote.get("sellerId"):
            _error(400, "OWN_LISTING", "this is your own quote")
        counterparty_id = (
            quote["exporterId"] if uid == quote.get("sellerId") else quote["sellerId"]
        )
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = counterparty.get("activeProfile") or ""
        rfq = await get_doc("export_rfqs", quote.get("rfqId") or "") or {}
        crop = rfq.get("crop", "")
    elif body.equipmentBookingId:
        booking = await get_doc("equipment_bookings", body.equipmentBookingId)
        if booking is None:
            _error(404, "BOOKING_NOT_FOUND", "booking not found")
        equipment = await get_doc("equipment", booking.get("equipmentId") or "") or {}
        owner_id = equipment.get("ownerId", "")
        if uid not in (booking.get("userId"), owner_id):
            _error(403, "CHAT_FORBIDDEN", "only the booking parties can open this chat room")
        if booking.get("status") in ("cancelled", "rejected", "declined"):
            _error(409, "CHAT_NOT_AVAILABLE", "chat is closed for cancelled bookings")
        counterparty_id = owner_id if uid == booking.get("userId") else booking.get("userId", "")
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = "equipmentOwner" if uid == booking.get("userId") else "farmer"
        crop = equipment.get("name", "")
    else:
        booking = await get_doc("transport_bookings", body.bookingId)
        if booking is None:
            _error(404, "BOOKING_NOT_FOUND", "booking not found")
        if not booking.get("transporterId"):
            _error(
                409,
                "BOOKING_NOT_ACCEPTED",
                "this booking has no transporter yet — use the vehicle chat before acceptance",
            )
        if booking.get("transporterId") == uid:
            _error(400, "OWN_LISTING", "this is your own booking")
        counterparty_id = booking["transporterId"]
        counterparty = await get_user(counterparty_id) or {}
        counterparty_persona = "transporter"
        crop = booking.get("commodity") or booking.get("vehicleType", "")

    # WS-02 task 2.37: farmers cannot DM each other (instructions §WS-02 step 7).
    if user.get("activeProfile") == "farmer" and counterparty.get("activeProfile") == "farmer":
        _error(403, "FARMER_DM_BLOCKED", "farmers cannot message each other directly")

    room = await ensure_direct_room(
        counterparty_id,
        counterparty.get("name", ""),
        uid,
        user.get("name", ""),
        crop,
        owner_persona=counterparty_persona,
        initiator_persona=initiator_persona,
    )
    return await _room_view(room, uid)


@router.get("/rooms/{room_id}/messages")
async def list_messages(
    room_id: str,
    page: int = 1,
    pageSize: int = 30,
    uid: str = Depends(current_user_id),
):
    room, _terminal = await _load_room(room_id, uid)
    path = f"chat_rooms/{room['id']}/messages"
    start = (page - 1) * pageSize
    # Index-free pushdown: order+offset+limit on the subcollection and a
    # COUNT aggregation for the total — the old full-scan-then-slice cost up
    # to 1000 document reads per page view.
    docs = await latest(path, "createdAt", limit=pageSize, ascending=True, offset=start)
    total = await count(path)
    return {"data": docs, "page": page, "pageSize": pageSize, "total": total}


async def _post_batch_message(room: dict, body: "MessageIn", uid: str) -> dict:
    """WS-02 task 2.36: batch group chat posting rules (server-enforced).

    instructor broadcast-only; text + in-platform lesson cards only; blocked by
    a sealed room, the strike-ladder mute, or banned content (phone/UPI/URL)."""
    # (a) a dispute seals the room (frozen evidence snapshot).
    if room.get("sealed"):
        _error(409, "ROOM_SEALED", "this room is sealed for a dispute")
    # (b) broadcast-only: only the instructor (admin) may post.
    if uid != room.get("instructorId"):
        _error(403, "BATCH_BROADCAST_ONLY", "only the instructor can post in batch chat")
    # (c) no voice notes / files — text + lesson cards only.
    if body.imageUrl:
        _error(422, "ATTACHMENT_NOT_ALLOWED", "batch chat accepts text and lesson cards only")
    text = (body.text or "").strip()
    if not text and not body.lessonCardId:
        _error(422, "VALIDATION_ERROR", "message needs text or a lesson card")
    # (d) moderation regex + strike ladder (global rule 4).
    banned = contains_banned_content(text)
    if banned:
        await record_strike(uid, "batch_chat", banned)
        _error(422, "MODERATION_BLOCKED", "no phone numbers, UPI IDs or links in chat")
    # (e) strike-ladder mute.
    sender = await get_user(uid) or {}
    muted_until = sender.get("chatMutedUntil")
    if muted_until:
        try:
            if datetime.fromisoformat(muted_until) > datetime.now(timezone.utc):
                _error(429, "CHAT_MUTED", "you are muted — try again later")
        except ValueError:
            pass
    # (f) lesson cards must reference a real lesson in the batch's course.
    lesson_card_id = body.lessonCardId or None
    if lesson_card_id:
        batch = await get_doc("course_batches", room.get("batchId") or room["id"]) or {}
        course = await get_doc("courses", batch.get("courseId") or "") or {}
        lesson_ids = {
            lesson.get("id")
            for module in course.get("modules", [])
            for lesson in module.get("lessons", [])
        }
        if lesson_card_id not in lesson_ids:
            _error(404, "LESSON_CARD_NOT_FOUND", "lesson card not found")
    doc = {
        "id": f"msg_{uuid.uuid4().hex[:12]}",
        "fromId": uid,
        "fromName": first_name(sender.get("name", "")),
        "fromSide": "instructor",
        "text": text,
        "imageUrl": None,
        "lessonCardId": lesson_card_id,
        "createdAt": _now(),
    }
    await set_doc(f"chat_rooms/{room['id']}/messages", doc["id"], doc)
    room["lastMessageAt"] = doc["createdAt"]
    room["lastMessageText"] = text or "📎"
    room["readByFarmer"] = False
    room["readByBuyer"] = True
    await set_doc("chat_rooms", room["id"], room)
    for member_id in room.get("memberIds", []):
        if member_id and member_id != uid:
            await notify_user(
                member_id,
                type="chat_message",
                title="Batch announcement / बैच घोषणा",
                body=f"{doc['fromName']}: {(text or '📎')[:80]}",
                deepLink="/dashboard/p/batches",
            )
    return doc


@router.post("/rooms/{room_id}/messages", status_code=201)
async def post_message(room_id: str, body: MessageIn, uid: str = Depends(current_user_id)):
    await hit("chat", uid, 60, 60)
    room, terminal = await _load_room(room_id, uid)

    # WS-01 task 1.4 — strike-ladder enforcement (mute / suspension) before write.
    strike_state = await chat_moderation.get_strike_state(uid)
    if strike_state["suspended"]:
        _error(403, "CHAT_SUSPENDED", "chat suspended pending admin review")
    muted_until = strike_state["mutedUntil"]
    if muted_until:
        try:
            if datetime.fromisoformat(str(muted_until).replace("Z", "+00:00")) > datetime.now(timezone.utc):
                _error(403, "CHAT_MUTED", "chat muted for 24 hours")
        except ValueError:
            pass

    if (room.get("kind") or "purchase") == "batch":
        return await _post_batch_message(room, body, uid)
    if room.get("sealed"):
        _error(409, "CHAT_SEALED", "this thread is sealed by admin — chat is read-only")
    if terminal:
        _error(409, "CHAT_CLOSED", "this thread is closed — chat is read-only")
    text = (body.text or "").strip()
    if not text and not body.imageUrl and not body.audioUrl:
        _error(422, "VALIDATION_ERROR", "message needs text, an image or a voice note")

    # WS-01 task 1.4 — regex fast-path. A violating message is rejected (422)
    # and never stored; a strike is recorded on the ladder.
    if text:
        scan_result = chat_moderation.scan(text)
        if scan_result["violation"]:
            count = await chat_moderation.record_strike(uid, scan_result["kind"], None, room_id)
            _error(
                422,
                "CHAT_MODERATION_VIOLATION",
                f"message blocked: {scan_result['kind']}",
                {"count": count},
            )

        # WS-01 task 1.12 — M6 guardrail for messages the regex missed. Runs only
        # on the cost-saving pre-filter; any exception/timeout allows the message.
        if chat_moderation.needs_guardrail(text):
            state = privacy.build_chat_guardrail_state(text, uid)
            try:
                flagged = await chat_moderation.guardrail_check(state)
                if flagged:
                    count = await chat_moderation.record_strike(uid, "guardrail", None, room_id)
                    _error(
                        422,
                        "CHAT_MODERATION_VIOLATION",
                        "message blocked: guardrail",
                        {"count": count},
                    )
            except HTTPException:
                raise
            except Exception as exc:  # noqa: BLE001 — fail open, never lose a message
                log.warning("chat guardrail unavailable (%s) — allowing message", exc)

    # WS-01 task 1.8/1.9 — image messages: EXIF strip always (flag-off safe);
    # OCR through the regex scan only when the chat-guardrail flag is on.
    image_url = body.imageUrl or None
    if body.imageUrl:
        image_url, image_bytes = await _clean_chat_image(uid, body.imageUrl)
        if image_bytes and await chat_moderation.guardrail_enabled():
            extracted = await chat_moderation.ocr_scan(image_bytes)
            if extracted:
                ocr_result = chat_moderation.scan(extracted)
                if ocr_result["violation"]:
                    count = await chat_moderation.record_strike(uid, ocr_result["kind"], None, room_id)
                    _error(
                        422,
                        "CHAT_MODERATION_VIOLATION",
                        f"message blocked: {ocr_result['kind']}",
                        {"count": count},
                    )

    # Light rate limit: max one message every 2s per sender.
    recent = await query(f"chat_rooms/{room['id']}/messages", [("fromId", "==", uid)], limit=3)
    recent.sort(key=lambda m: m.get("createdAt", ""), reverse=True)
    if recent:
        try:
            last_at = datetime.fromisoformat(recent[0]["createdAt"])
            if (datetime.now(timezone.utc) - last_at).total_seconds() < MIN_MESSAGE_GAP_SECONDS:
                _error(429, "RATE_LIMITED", "please wait a moment between messages")
        except ValueError:
            pass
    sender = await get_user(uid) or {}
    doc = {
        "id": f"msg_{uuid.uuid4().hex[:12]}",
        "fromId": uid,
        "fromName": first_name(sender.get("name", "")),
        "fromSide": _side(room, uid),
        "text": text,
        "imageUrl": image_url,
        "audioUrl": body.audioUrl or None,
        "createdAt": _now(),
    }
    await set_doc(f"chat_rooms/{room['id']}/messages", doc["id"], doc)
    room["lastMessageAt"] = doc["createdAt"]
    room["lastMessageText"] = text or ("📷" if image_url else "🎤")
    if doc["fromSide"] == "farmer":
        room["readByFarmer"] = True
        room["readByBuyer"] = False
    else:
        room["readByBuyer"] = True
        room["readByFarmer"] = False
    await set_doc("chat_rooms", room["id"], room)
    # Ping the counterpart (content snippet stays in-app per spec C7).
    other = room.get("buyerId") if doc["fromSide"] == "farmer" else room.get("farmerId")
    kind = room.get("kind") or "purchase"
    if kind == "offer":
        path = f"/dashboard/p/myOffers/{room['id']}/chat"
    elif kind == "transport":
        path = f"/chat?room={room['id']}"
    elif kind == "direct":
        path = f"/dashboard/p/chats/{room['id']}"
    else:
        path = f"/dashboard/p/purchases/{room['id']}/chat"
    await notify_user(
        other,
        type="chat_message",
        title="New message / नया संदेश",
        body=f"{doc['fromName']}: {(text or ('📷' if image_url else '🎤'))[:80]}",
        deepLink=path,
    )
    return doc


@router.post("/rooms/{room_id}/read")
async def mark_read(room_id: str, uid: str = Depends(current_user_id)):
    room, _terminal = await _load_room(room_id, uid)
    if _side(room, uid) == "farmer":
        room["readByFarmer"] = True
    else:
        room["readByBuyer"] = True
    await set_doc("chat_rooms", room["id"], room)
    return {"ok": True}
