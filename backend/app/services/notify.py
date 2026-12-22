"""Trade notification emitter (WS-02).

Writes an inbox doc per event (web bell + inbox read from this collection) and
sends a per-token push. Dispatch is filtered by the user's notification
preferences (G6), a code-enforced quiet-hours window (21:00–06:30 local), digest
mode, and an AI timing/copy layer (`notify.timing.v1` / `notify.copy.v1`) with
deterministic fallbacks — a notification is never lost when AI is disabled.
"""

import asyncio
import logging
import uuid
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from app.core.cache import cache_get, cache_set
from app.core.db import get_doc, query, set_doc
from app.services.ai import gateway, privacy
from app.services.notifications import push_to_tokens, send_fcm_to_user
from app.services.sms import get_template_id, send_sms

log = logging.getLogger(__name__)

NOTIFY_TIMING_MODULE = "notify_timing"
NOTIFY_COPY_MODULE = "notify_copy"

INBOX_DEEP_LINK = "/dashboard/p/notifications"

# Default in-app route per notification type. Mirrors the strings the phase-01
# task engine emits for the same action; notify_user falls back to this map when
# the caller passes no explicit deepLink.
DEEP_LINKS: dict[str, str] = {
    "booking_confirmed": "/dashboard/p/purchases",
    "booking_cancelled": "/dashboard/p/purchases",
    "call_missed": "/calls/{id}",
    "chat_message": "/dashboard/p/chats",
    "chat_unlocked": "/dashboard/p/chats",
    "damage_dispute_opened": "/dashboard/p/equipment/claims",
    "deal_completed": "/dashboard/p/farmer/deals",
    "deal_offer_expired": "/dashboard/p/farmer/deals",
    "deal_counter_offer": "/dashboard/p/farmer/deals",
    "deal_accepted": "/dashboard/p/farmer/deals",
    "deal_offer_received": "/dashboard/p/farmer/deals",
    "deal_contract_issued": "/dashboard/p/myContracts",
    "deal_in_transit": "/dashboard/p/farmer/deals",
    "delivered": "/dashboard/p/purchases",
    "dispatched": "/transporter/trips",
    "dispute_resolved": "/dashboard/p/equipment/claims",
    "escrow_funded": "/dashboard/p/purchases",
    "handover_verified": "/dashboard/p/purchases",
    "incoming_call": "/calls/{id}",
    "instant_booking": "/transporter/trips/{id}",
    "kyc_expiring": "/dashboard/profile",
    "offer_countered": "/dashboard/p/myOffers",
    "offer_expired": "/dashboard/p/myOffers",
    "offer_received": "/dashboard/p/myOffers",
    "offer_rejected": "/dashboard/p/myOffers",
    "offer_withdrawn": "/dashboard/p/myOffers",
    "payment_received": "/dashboard/p/purchases",
    "payment_successful": "/dashboard/p/purchases",
    "request_accepted": "/dashboard/p/purchases",
    "pickup_scheduled": "/transporter/trips",
    "price_alert": "/dashboard/p/mandi",
    "qc_disputed": "/dashboard/p/purchases",
    "rated": "/dashboard/profile",
    "trip_delivered": "/transporter/trips",
    "trip_enroute": "/transporter/trips",
    "trip_milestone": "/transporter/trips",
    "urgent_load_nearby": "/transporter/loads",
    "weighbridge_recorded": "/dashboard/p/purchases",
    "contract_offer_received": "/dashboard/p/myContracts",
    "contract_cancelled": "/dashboard/p/myContracts",
    "contract_declined": "/dashboard/p/myContracts",
    "contract_accepted": "/dashboard/p/myContracts",
    "rfq_matched": "/dashboard/p/seller/export-rfqs",
    "quote_accepted": "/dashboard/p/purchases",
    "quote_withdrawn": "/dashboard/p/seller/export-quotes",
    "order_status": "/dashboard/p/seller/orders",
    "course_booking": "/dashboard/p/instructor/courses",
    "certificate_issued": "/dashboard/p/courses",
    "certificate_pending": "/dashboard/p/courses",
    "certificate_rejected": "/dashboard/p/courses",
    "payout_released": "/dashboard/p/earnings",
    "dispute_update": "/dashboard/p/disputes",
    "doubt_message": "/dashboard/p/chats",
    "course_published": "/dashboard/p/courses",
    "equipment_booking": "/dashboard/p/equipment",
    "equipment_booking_approved": "/dashboard/p/equipment",
    "equipment_booking_rejected": "/dashboard/p/equipment",
    "equipment_payment": "/dashboard/p/equipment",
    "equipment_refund": "/dashboard/p/equipment",
    "equipment_contract": "/dashboard/p/equipment",
    "equipment_dispute": "/dashboard/p/equipment",
    # Vyapari hub — lot moderation, pickup reminders, saved-search alerts
    "lot_moderated": "/dashboard/p/myLots",
    "pickup_reminder_24h": "/dashboard/p/purchases",
    "pickup_reminder_2h": "/dashboard/p/purchases",
    "saved_search_alert": "/dashboard/p/browseLots",
}

# Notification type -> preference category (task 2.9). Default "trade".
TYPE_CATEGORY: dict[str, str] = {
    "vaccination_due": "tasks",
    "chat_message": "social",
    "chat_unlocked": "social",
    "rated": "social",
    "payment_received": "payments",
    "payment_successful": "payments",
    "escrow_funded": "payments",
    "payout_released": "payments",
    "certificate_issued": "social",
    "certificate_pending": "social",
    "certificate_rejected": "social",
    "doubt_message": "social",
    "course_published": "marketing",
    "equipment_payment": "payments",
    "equipment_refund": "payments",
    "marketing": "marketing",
    "promo": "marketing",
    "lot_moderated": "tasks",
    "pickup_reminder_24h": "tasks",
    "pickup_reminder_2h": "tasks",
    "saved_search_alert": "marketing",
}

DEFAULT_PREFS: dict = {
    "categories": {"tasks": True, "trade": True, "payments": True, "social": True, "marketing": True},
    "channels": {"push": True, "sms": True, "inApp": True},
    "quietHoursOverride": False,
    "digestMode": False,
}

QUIET_START = time(21, 0)
QUIET_END = time(6, 30)


def in_quiet_hours(now_local: datetime) -> bool:
    """True between 21:00 and 06:30 local."""
    current = now_local.time()
    return current >= QUIET_START or current < QUIET_END


def user_local_now(user: dict, now: datetime | None = None) -> datetime:
    """Current time in the user's timezone (default Asia/Kolkata)."""
    tz_name = (user or {}).get("timezone") or "Asia/Kolkata"
    try:
        zone = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001 — unknown timezone falls back
        zone = ZoneInfo("Asia/Kolkata")
    return (now or datetime.now(timezone.utc)).astimezone(zone)


async def get_prefs(uid: str) -> dict:
    doc = await get_doc(f"users/{uid}/notification_prefs", "current") or {}
    return {
        "categories": {**DEFAULT_PREFS["categories"], **(doc.get("categories") or {})},
        "channels": {**DEFAULT_PREFS["channels"], **(doc.get("channels") or {})},
        "quietHoursOverride": bool(doc.get("quietHoursOverride", False)),
        "digestMode": bool(doc.get("digestMode", False)),
    }


async def _timing_decision(uid: str, type: str, user: dict) -> dict:
    """`notify.timing.v1` (suggest) — decides send-now vs channel. Fallback is
    immediate push so AI-off never loses a notification."""
    state = privacy.sanitize_state(
        {
            "user_pseudo_id": privacy.hash_user_id(uid),
            "type": type,
            "local_time": user_local_now(user).strftime("%H:%M"),
        }
    )
    try:
        answers = (await gateway.decide(state, "notify.timing.v1", module=NOTIFY_TIMING_MODULE)).answers
    except Exception:  # noqa: BLE001 — gateway outage falls back to immediate push
        return {"send_now": True, "channel": "push"}
    return answers or {"send_now": True, "channel": "push"}


async def _vernacular_copy(type: str, fallback_text: str, lang: str) -> str:
    """`notify.copy.v1` one-liner, cached per (task_type, lang, day)."""
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"notify_copy:{type}:{lang}:{day}"
    cached = await cache_get(key)
    if cached is not None:
        return cached
    prompt = f"Write a one-line {lang} push notification for a '{type}' event. Base text: {fallback_text}"
    try:
        text = await gateway.generate(
            prompt,
            {"module": NOTIFY_COPY_MODULE, "fallback_text": fallback_text, "language": lang},
        )
    except Exception as exc:  # noqa: BLE001 — copy failure falls back to the static template
        log.warning("notify copy generation failed (%s) — using template", exc)
        text = fallback_text
    text = text or fallback_text
    await cache_set(key, text, 86400)
    return text


async def _enqueue_digest(uid: str, type: str, title: str, body: str, deep_link: str | None) -> None:
    digest_id = f"dig_{uuid.uuid4().hex[:12]}"
    await set_doc(
        "notifications_digest",
        digest_id,
        {
            "id": digest_id,
            "uid": uid,
            "type": type,
            "title": title,
            "body": body,
            "deepLink": deep_link,
            "queuedAt": datetime.now(timezone.utc).isoformat(),
            "status": "queued",
        },
    )


# --- Background push/SMS fan-out (D6) ----------------------------------------
# AI copy generation, AI timing decisions and push/SMS delivery used to run
# inline inside notify_user, so a degraded AI provider stalled business
# requests for minutes (observed 75 s – 9.5 min). They now run on ONE bounded
# in-process queue with a single worker: hard per-AI-call timeouts, an overall
# per-notification timeout, bounded retries, and a static-template fallback.
# Overflow drops the fan-out with a warning — it never blocks the caller and
# never creates unbounded tasks.

_AI_TIMEOUT = 4.0  # hard cap per external AI call
_FANOUT_TIMEOUT = 20.0  # overall cap per notification fan-out
_MAX_ATTEMPTS = 2  # bounded retries per notification
_QUEUE_MAX = 1000  # bounded queue

_fanout_state: dict = {"loop": None, "queue": None, "worker": None}


async def _fanout_worker_loop() -> None:
    queue = _fanout_state["queue"]
    while True:
        try:
            payload = queue.get_nowait()
        except asyncio.QueueEmpty:
            return  # drained — worker exits; respawned on the next dispatch
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                await asyncio.wait_for(_deliver_fanout(payload), _FANOUT_TIMEOUT)
                break
            except Exception as exc:  # noqa: BLE001 — one bad row must not kill the worker
                log.warning(
                    "notification fan-out failed (attempt %d/%d, type=%s): %s",
                    attempt,
                    _MAX_ATTEMPTS,
                    payload.get("type"),
                    exc,
                )


def _ensure_fanout_worker() -> "asyncio.Queue[dict]":
    loop = asyncio.get_running_loop()
    if _fanout_state["loop"] is not loop:
        # New event loop (e.g. next test) — old queue/worker are unusable.
        _fanout_state.update(loop=loop, queue=asyncio.Queue(maxsize=_QUEUE_MAX), worker=None)
    worker = _fanout_state["worker"]
    if worker is None or worker.done():
        _fanout_state["worker"] = loop.create_task(_fanout_worker_loop())
    return _fanout_state["queue"]


def _dispatch_fanout(payload: dict) -> None:
    """Enqueue push/SMS fan-out; never blocks and never raises into the caller."""
    try:
        queue = _ensure_fanout_worker()
        queue.put_nowait(payload)
    except asyncio.QueueFull:
        log.warning("notification queue full — dropping push fan-out (type=%s)", payload.get("type"))
    except RuntimeError:
        log.warning("notification fan-out skipped: no running event loop (type=%s)", payload.get("type"))


async def flush_notifications(timeout: float = 10.0) -> None:
    """Wait for the fan-out queue to drain (tests / graceful shutdown)."""
    loop = asyncio.get_running_loop()
    if _fanout_state["loop"] is not loop or _fanout_state["queue"] is None:
        return
    queue = _fanout_state["queue"]

    async def _drain() -> None:
        while True:
            worker = _fanout_state["worker"]
            if not queue.empty() and (worker is None or worker.done()):
                _ensure_fanout_worker()
                worker = _fanout_state["worker"]
            if queue.empty() and (worker is None or worker.done()):
                return
            await asyncio.sleep(0.01)

    await asyncio.wait_for(_drain(), timeout)


async def _deliver_fanout(p: dict) -> None:
    """The slow half of notify_user: AI copy + AI timing, then SMS/push."""
    uid, ntype, title = p["uid"], p["type"], p["title"]
    fallback = p["body"] or title
    try:
        copy_body = await asyncio.wait_for(_vernacular_copy(ntype, fallback, p["lang"]), _AI_TIMEOUT)
    except Exception:  # noqa: BLE001 — includes TimeoutError; static template fallback
        copy_body = fallback
    try:
        timing = await asyncio.wait_for(_timing_decision(uid, ntype, p["user"]), _AI_TIMEOUT)
    except Exception:  # noqa: BLE001 — timing outage → deliver now via push
        timing = {"send_now": True, "channel": "push"}
    channel = str(timing.get("channel") or "push")
    if not timing.get("send_now", True) or channel == "digest":
        await _enqueue_digest(uid, ntype, title, copy_body, p["data"].get("deepLink"))
        return
    if channel == "skip":
        return
    if channel == "sms" and p["sms_allowed"] and p["phone"]:
        template_id = await get_template_id(ntype) or ntype
        try:
            await send_sms(p["phone"], template_id, {"title": title, "body": copy_body})
            return
        except Exception as exc:  # noqa: BLE001 — SMS failure falls back to push
            log.warning("sms send failed (%s) — falling back to push", exc)
    await push_to_tokens(uid, title, copy_body, p["data"])


async def run_notifications_digest() -> dict:
    """Drain the digest queue: one summary push per user, then mark items sent."""
    queued = await query("notifications_digest", [("status", "==", "queued")], limit=1000)
    by_uid: dict[str, list[dict]] = {}
    for item in queued:
        by_uid.setdefault(item.get("uid") or "", []).append(item)

    users = 0
    sent = 0
    for uid, items in by_uid.items():
        if not uid:
            continue
        count = len(items)
        await send_fcm_to_user(
            uid,
            "Your daily update / आपका दैनिक अपडेट",
            f"{count} updates waiting / {count} अपडेट बाकी",
            {"type": "digest", "deepLink": INBOX_DEEP_LINK, "count": count},
        )
        for item in items:
            item["status"] = "sent"
            await set_doc("notifications_digest", item.get("id"), item)
            sent += 1
        users += 1
    return {"users": users, "queued": len(queued), "sent": sent}


async def notify_user(
    uid: str,
    *,
    type: str,
    title: str,
    body: str = "",
    deepLink: str | None = None,
    urgent: bool = False,
) -> None:
    """Emit one notification. `deepLink` opens the inbox's target action.

    D6: only the fast Firestore work runs inline (preferences, quiet-hours /
    digest routing, the in-app inbox row). AI copy generation, AI timing
    decisions and push/SMS delivery go to the bounded background fan-out queue
    — business requests never wait on external AI or push networks again."""
    if not uid:
        return

    user = await get_doc("users", uid) or {}
    prefs = await get_prefs(uid)
    category = TYPE_CATEGORY.get(type, "trade")
    resolved_link = deepLink or DEEP_LINKS.get(type)

    data: dict = {"type": type}
    if resolved_link:
        data["deepLink"] = resolved_link

    lang = user.get("language") or user.get("locale") or "en"

    push_allowed = bool(prefs["categories"].get(category, True)) and bool(
        prefs["channels"].get("push", True)
    )
    inapp_allowed = bool(prefs["channels"].get("inApp", True))

    # Hard constraint in code (not the prompt): quiet hours hold non-urgent.
    if not urgent and (
        (in_quiet_hours(user_local_now(user)) and not prefs["quietHoursOverride"])
        or prefs["digestMode"]
    ):
        await _enqueue_digest(uid, type, title, body or title, resolved_link)
    elif push_allowed:
        _dispatch_fanout(
            {
                "uid": uid,
                "type": type,
                "title": title,
                "body": body,
                "lang": lang,
                "phone": user.get("phone"),
                "sms_allowed": bool(prefs["channels"].get("sms", True)),
                "user": user,
                "data": data,
            }
        )

    if inapp_allowed:
        doc = {
            "id": f"ntf_{uuid.uuid4().hex[:12]}",
            "userId": uid,
            "title": title,
            "body": body or title,
            "type": type,
            "data": data,
            "read": False,
            "createdAt": datetime.now(timezone.utc).isoformat(),
        }
        await set_doc("notifications", doc["id"], doc)
