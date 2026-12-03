"""D7 — shop suspension must reach the owner's inbox.

Root cause: the admin status endpoint called notify_user with positional
args; type/title are keyword-only, so the TypeError was swallowed by the
blanket except and no notification was ever created. Fixed call + no
duplicate notices on repeated same-state requests; notification failure
still never blocks moderation.
"""
import asyncio

from tests.test_admin_extensions import ADMIN_MUTATION_HEADERS
from tests.test_diary import auth as _auth
from tests.test_transport_bid_privacy import _seed

OWNER = "uid-ams-owner"


def _seed_shop(user_store, uid=OWNER, name="QA Agri Store"):
    _seed(user_store, uid, "agriMarketSeller")
    user_store[f"seller_shop_profiles/{uid}"] = {
        "ownerUid": uid,
        "shopName": name,
        "status": "active",
        "createdAt": "2026-12-01T00:00:00+00:00",
    }


def _inbox(user_store, uid=OWNER):
    return [v for k, v in user_store.items() if k.startswith("notifications/") and v.get("userId") == uid]


async def _suspend(client, uid=OWNER, status="suspended"):
    return await client.put(
        f"/v1/admin/ams/shops/{uid}/status",
        json={"status": status, "reason": "policy review"},
        headers=ADMIN_MUTATION_HEADERS,
    )


async def test_suspend_notifies_owner_inbox(client, user_store):
    _seed_shop(user_store)
    res = await _suspend(client)
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "suspended"
    notes = [n for n in _inbox(user_store) if n.get("type") == "shop_status"]
    assert len(notes) == 1
    assert notes[0]["title"] == "Shop suspended"
    assert "QA Agri Store" in notes[0]["body"]
    assert notes[0]["data"]["deepLink"] == "/agriMarketSeller/shop"
    assert notes[0]["read"] is False


async def test_repeated_suspend_does_not_duplicate_notice(client, user_store):
    _seed_shop(user_store)
    assert (await _suspend(client)).status_code == 200
    assert (await _suspend(client)).status_code == 200  # already suspended
    notes = [n for n in _inbox(user_store) if n.get("type") == "shop_status"]
    assert len(notes) == 1


async def test_reactivate_sends_approval_notice(client, user_store):
    _seed_shop(user_store)
    await _suspend(client)
    res = await _suspend(client, status="active")
    assert res.status_code == 200
    titles = [n["title"] for n in _inbox(user_store) if n.get("type") == "shop_status"]
    assert titles.count("Shop suspended") == 1
    assert titles.count("Shop approved") == 1


async def test_missing_shop_404_and_no_notice(client, user_store):
    res = await _suspend(client, uid="uid-ghost")
    assert res.status_code == 404
    assert _inbox(user_store, "uid-ghost") == []


async def test_other_users_do_not_receive_the_notice(client, user_store):
    _seed_shop(user_store)
    _seed(user_store, "uid-bystander", "agriMarketSeller")
    await _suspend(client)
    assert _inbox(user_store, "uid-bystander") == []


async def test_notify_failure_never_blocks_suspension(client, user_store, monkeypatch):
    from app.routers import agri_market_seller as ams

    async def _boom(*a, **k):
        raise RuntimeError("notify pipeline down")

    monkeypatch.setattr(ams, "notify_user", _boom)
    _seed_shop(user_store)
    res = await _suspend(client)
    assert res.status_code == 200
    assert user_store[f"seller_shop_profiles/{OWNER}"]["status"] == "suspended"


async def test_suspend_returns_promptly_when_ai_hangs(client, user_store, monkeypatch):
    import time

    from app.services import notify

    async def _hang(*a, **k):
        await asyncio.sleep(30)

    monkeypatch.setattr(notify.gateway, "generate", _hang)
    monkeypatch.setattr(notify.gateway, "decide", _hang)
    monkeypatch.setattr(notify, "_AI_TIMEOUT", 0.05)
    _seed_shop(user_store)
    started = time.monotonic()
    res = await _suspend(client)
    assert res.status_code == 200
    assert time.monotonic() - started < 2.0
    assert len([n for n in _inbox(user_store) if n.get("type") == "shop_status"]) == 1
    await notify.flush_notifications(timeout=5.0)
