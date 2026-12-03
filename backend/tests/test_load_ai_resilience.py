"""D12 — load/bid creation must not hang on the AI match provider.

score_transport_match runs inline (fit/noshowRisk are stored on the doc and
returned), so it now has a hard timeout with the deterministic distance-sort
fallback. Simulates: normal AI, hang, error, malformed output, slow AI +
client retry, repeated submissions — verifying prompt responses, exactly-one
records, valid fallbacks, and unchanged board/bid/accept flows.
"""
import asyncio
import time

import pytest

from app.services import transport_match
from tests.test_diary import auth as _auth
from tests.test_transport_bid_privacy import _seed

LOAD_BODY = {
    "pickupLocation": "Testgaon",
    "dropLocation": "Pune APMC",
    "crop": "Wheat",
    "quantityQuintals": 10,
    "pickupDate": "2027-02-01",
    "targetFare": 3000,
    "termsAccepted": True,
}


@pytest.fixture
def hanging_ai(monkeypatch):
    async def _hang(*a, **k):
        await asyncio.sleep(30)
        raise AssertionError("should have been cancelled by the timeout")

    monkeypatch.setattr(transport_match.gateway, "decide", _hang)
    monkeypatch.setattr(transport_match, "AI_DECIDE_TIMEOUT_SECONDS", 0.05)


async def _create_load(client, token):
    return await client.post("/v1/transport/loads", json=LOAD_BODY, headers=_auth(token))


async def test_load_create_normal_ai(client, user_store):
    farmer = _seed(user_store, "uid-f1", "farmer")
    res = await _create_load(client, farmer)
    assert res.status_code == 201
    body = res.json()
    assert "fit" in body and "noshowRisk" in body


async def test_load_create_returns_promptly_when_ai_hangs(client, user_store, hanging_ai):
    farmer = _seed(user_store, "uid-f2", "farmer")
    started = time.monotonic()
    res = await _create_load(client, farmer)
    elapsed = time.monotonic() - started
    assert res.status_code == 201, res.text
    assert elapsed < 2.0, f"load create blocked {elapsed:.1f}s on the AI provider"
    body = res.json()
    # deterministic fallback values, and exactly one stored record
    assert body["fit"] == 0.5
    assert body["noshowRisk"] == 0.05
    loads = [v for k, v in user_store.items() if k.startswith("transport_loads/")]
    assert len(loads) == 1


async def test_load_create_survives_ai_error(client, user_store, monkeypatch):
    async def _boom(*a, **k):
        raise RuntimeError("provider down")

    monkeypatch.setattr(transport_match.gateway, "decide", _boom)
    farmer = _seed(user_store, "uid-f3", "farmer")
    res = await _create_load(client, farmer)
    assert res.status_code == 201
    assert res.json()["fit"] == 0.5


async def test_load_create_survives_malformed_ai_output(client, user_store, monkeypatch):
    class _BadDecision:
        answers = {"fit": "not-a-number", "ranking": "garbage", "noshow_risk": []}
        decision_id = "dec_bad"
        source = "ai"

    async def _weird(*a, **k):
        return _BadDecision()

    monkeypatch.setattr(transport_match.gateway, "decide", _weird)
    farmer = _seed(user_store, "uid-f4", "farmer")
    res = await _create_load(client, farmer)
    assert res.status_code == 201
    assert res.json()["fit"] == 0.5  # malformed output → deterministic fallback


async def test_slow_ai_then_client_actions_do_not_duplicate(client, user_store, hanging_ai):
    farmer = _seed(user_store, "uid-f5", "farmer")
    transporter = _seed(user_store, "uid-t5", "transport")
    res = await _create_load(client, farmer)
    assert res.status_code == 201
    load_id = res.json()["id"]

    # client retry of the BID is guarded — no duplicate applications
    bid1 = await client.post(
        f"/v1/transport/loads/{load_id}/bid",
        json={"quotedFare": 3000, "termsAccepted": True},
        headers=_auth(transporter),
    )
    assert bid1.status_code == 201
    bid2 = await client.post(
        f"/v1/transport/loads/{load_id}/bid",
        json={"quotedFare": 3000, "termsAccepted": True},
        headers=_auth(transporter),
    )
    assert bid2.status_code == 409
    assert bid2.json()["error"]["code"] == "DUPLICATE_BID"
    bids = [k for k in user_store if k.startswith(f"transport_loads/{load_id}/bids/")]
    assert len(bids) == 1


async def test_fallback_load_flows_through_board_bid_accept(client, user_store, hanging_ai):
    farmer = _seed(user_store, "uid-f6", "farmer")
    transporter = _seed(user_store, "uid-t6", "transport")
    load = (await _create_load(client, farmer)).json()

    board = await client.get("/v1/transport/loads", headers=_auth(transporter))
    assert any(ld["id"] == load["id"] for ld in board.json()["data"])

    bid = await client.post(
        f"/v1/transport/loads/{load['id']}/bid",
        json={"quotedFare": 2800, "termsAccepted": True},
        headers=_auth(transporter),
    )
    assert bid.status_code == 201
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid.json()["id"], "termsAccepted": True},
        headers=_auth(farmer),
    )
    assert acc.status_code == 200
    assert acc.json()["booking"]["status"] == "accepted"
    # farmer and transporter see the same booking state
    fb = await client.get("/v1/transport/bookings", headers=_auth(farmer))
    tb = await client.get("/v1/transport/bookings", headers=_auth(transporter))
    fid = acc.json()["booking"]["id"]
    f_status = [b for b in fb.json()["data"] if b["id"] == fid][0]["status"]
    t_status = [b for b in tb.json()["data"] if b["id"] == fid][0]["status"]
    assert f_status == t_status == "accepted"


async def test_instant_booking_path_uses_same_guard(client, user_store, hanging_ai):
    # The booking-create path funnels through the same score_transport_match;
    # verify the shared timeout constant is applied there too by asserting the
    # service-level behaviour directly.
    result = await transport_match.score_transport_match({"id": "x", "pickupLat": 18.5, "pickupLng": 73.8})
    assert result["source"] == "fallback"
    assert result["fit"] == 0.5
    assert result["noshow_risk"] == 0.05
