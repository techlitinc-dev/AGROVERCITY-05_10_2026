"""D6 — notification fan-out off the request path.

Proves with artificial AI delay/failure: business endpoints return promptly,
exactly one record is written, the inbox row still lands synchronously, AI
failure falls back to static text, push failure never breaks the business
result, and client retries cannot duplicate effects.
"""
import asyncio
import time

import pytest

from app.services import notify
from tests.test_diary import auth as _auth
from tests.test_transport_bid_privacy import _seed, _setup_load_with_two_bids


@pytest.fixture
def slow_ai(monkeypatch):
    """AI provider that hangs well beyond the fan-out timeouts."""
    async def _sleep_generate(*a, **k):
        await asyncio.sleep(5)
        return "should never be used"

    async def _sleep_decide(*a, **k):
        await asyncio.sleep(5)
        return {}

    monkeypatch.setattr(notify.gateway, "generate", _sleep_generate)
    monkeypatch.setattr(notify.gateway, "decide", _sleep_decide)
    monkeypatch.setattr(notify, "_AI_TIMEOUT", 0.05)
    return True


async def test_accept_bid_returns_promptly_under_slow_ai(client, user_store, slow_ai):
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    started = time.monotonic()
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    elapsed = time.monotonic() - started
    assert acc.status_code == 200, acc.text
    assert elapsed < 2.0, f"accept-bid blocked {elapsed:.1f}s on notification fan-out"
    booking = acc.json()["booking"]
    assert booking["status"] == "accepted"
    await notify.flush_notifications(timeout=5.0)


async def test_exactly_one_record_and_idempotent_retry(client, user_store, slow_ai):
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert acc.status_code == 200
    booking_id = acc.json()["booking"]["id"]
    # client retry after a timeout must not create a second effect
    retry = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert retry.status_code == 409
    assert retry.json()["error"]["code"] == "LOAD_NOT_OPEN"
    bookings = [v for k, v in user_store.items() if k.startswith("transport_bookings/")]
    assert len(bookings) == 1
    assert bookings[0]["id"] == booking_id
    await notify.flush_notifications(timeout=5.0)


async def test_inbox_row_written_synchronously(client, user_store, slow_ai):
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert acc.status_code == 200
    # In-app inbox rows are part of the fast path — present before any flush.
    inbox = [v for k, v in user_store.items() if k.startswith("notifications/")]
    assert any(n.get("userId") == "uid-ta" for n in inbox)
    await notify.flush_notifications(timeout=5.0)


async def test_ai_failure_falls_back_to_static_text(client, user_store, monkeypatch):
    async def _boom(*a, **k):
        raise RuntimeError("ai provider down")

    monkeypatch.setattr(notify.gateway, "generate", _boom)
    monkeypatch.setattr(notify.gateway, "decide", _boom)
    pushes = []

    async def _fake_push(uid, title, body, data):
        pushes.append({"uid": uid, "title": title, "body": body})

    monkeypatch.setattr(notify, "push_to_tokens", _fake_push)
    _seed(user_store, "uid-n1", "farmer")
    await notify.notify_user("uid-n1", type="offer_received", title="T", body="Raw fallback body")
    await notify.flush_notifications(timeout=5.0)
    assert pushes and pushes[0]["body"] == "Raw fallback body"


async def test_push_failure_never_breaks_business_result(client, user_store, monkeypatch):
    async def _boom_push(*a, **k):
        raise RuntimeError("fcm down")

    monkeypatch.setattr(notify, "push_to_tokens", _boom_push)
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert acc.status_code == 200
    assert acc.json()["booking"]["status"] == "accepted"
    await notify.flush_notifications(timeout=5.0)
    bookings = [v for k, v in user_store.items() if k.startswith("transport_bookings/")]
    assert len(bookings) == 1


async def test_queue_overflow_drops_fanout_but_never_blocks(client, user_store, monkeypatch):
    monkeypatch.setattr(notify, "_QUEUE_MAX", 3)

    async def _stuck(*a, **k):
        await asyncio.sleep(5)

    monkeypatch.setattr(notify, "_deliver_fanout", _stuck)
    _seed(user_store, "uid-n2", "farmer")
    # far more notifications than the queue can hold — none may raise
    for i in range(10):
        await notify.notify_user("uid-n2", type="offer_received", title=f"T{i}", body="B")
    inbox = [v for k, v in user_store.items() if k.startswith("notifications/")]
    assert len(inbox) == 10  # inbox rows are synchronous and complete
    worker = notify._fanout_state.get("worker")
    if worker is not None:
        worker.cancel()
