"""D3 — load-bid privacy: GET /v1/transport/loads/{id}/bids is owner-scoped.

Owner (and platform admin) see every bid; any other caller only ever sees
their own applications; unrelated users get an empty list — competing quotes
and transporter identities are never exposed. Bid create/accept and the load
board are unaffected.
"""
from app.services.tokens import create_access_token
from tests.test_diary import auth as _auth
from tests.test_transport_bids import LOAD_BODY


def _seed(user_store, uid, profile, **extra):
    user_store[f"users/{uid}"] = {
        "id": uid,
        "name": f"User {uid}",
        "phone": f"+9199{abs(hash(uid)) % 10**8:08d}",
        "linkedProfiles": [profile],
        "activeProfile": profile,
        "primaryProfile": profile,
        "kycStatus": "verified",
        "mpinHash": None,
        "createdAt": "2026-09-16T00:00:00+00:00",
        **extra,
    }
    return create_access_token(uid)


async def _setup_load_with_two_bids(client, user_store):
    owner = _seed(user_store, "uid-owner", "farmer")
    body = {**LOAD_BODY, "pickupDate": "2027-01-15"}
    resp = await client.post("/v1/transport/loads", json=body, headers=_auth(owner))
    assert resp.status_code == 201, resp.text
    load = resp.json()

    ta = _seed(user_store, "uid-ta", "transport")
    tb = _seed(user_store, "uid-tb", "transport")
    bid_a = await client.post(
        f"/v1/transport/loads/{load['id']}/bid",
        json={"quotedFare": 2800, "termsAccepted": True},
        headers=_auth(ta),
    )
    assert bid_a.status_code == 201, bid_a.text
    bid_b = await client.post(
        f"/v1/transport/loads/{load['id']}/bid",
        json={"quotedFare": 2600, "termsAccepted": True},
        headers=_auth(tb),
    )
    assert bid_b.status_code == 201, bid_b.text
    return owner, ta, tb, load, bid_a.json(), bid_b.json()


async def test_owner_sees_all_bids(client, user_store):
    owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids", headers=_auth(owner))
    assert res.status_code == 200
    assert res.json()["total"] == 2


async def test_bidding_transporter_sees_only_own_bid(client, user_store):
    _owner, ta, _tb, load, bid_a, _bid_b = await _setup_load_with_two_bids(client, user_store)
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids", headers=_auth(ta))
    assert res.status_code == 200
    data = res.json()["data"]
    assert len(data) == 1
    assert data[0]["id"] == bid_a["id"]
    assert data[0]["transporterId"] == "uid-ta"


async def test_competing_transporter_cannot_see_other_quotes(client, user_store):
    _owner, _ta, tb, load, _ba, bid_b = await _setup_load_with_two_bids(client, user_store)
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids", headers=_auth(tb))
    fares = [b["quotedFare"] for b in res.json()["data"]]
    assert fares == [2600]  # own quote only — competitor's 2800 never exposed


async def test_unrelated_farmer_gets_no_bid_data(client, user_store):
    _owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    stranger = _seed(user_store, "uid-stranger", "farmer")
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids", headers=_auth(stranger))
    assert res.status_code == 200
    assert res.json() == {"loadId": load["id"], "data": [], "total": 0}


async def test_unauthenticated_rejected(client, user_store):
    owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids")
    assert res.status_code == 401


async def test_nonexistent_load_404(client, user_store):
    owner = _seed(user_store, "uid-owner2", "farmer")
    res = await client.get("/v1/transport/loads/load_nope/bids", headers=_auth(owner))
    assert res.status_code == 404


async def test_admin_sees_all_bids(client, user_store):
    _owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    admin = _seed(user_store, "uid-admin", "farmer", isAdmin=True)
    res = await client.get(f"/v1/transport/loads/{load['id']}/bids", headers=_auth(admin))
    assert res.status_code == 200
    assert res.json()["total"] == 2


async def test_bid_accept_flow_unaffected(client, user_store):
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    acc = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert acc.status_code == 200, acc.text
    assert acc.json()["booking"]["status"] == "accepted"


async def test_load_board_unaffected(client, user_store):
    _owner, ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    res = await client.get("/v1/transport/loads", headers=_auth(ta))
    assert res.status_code == 200
    assert any(ld["id"] == load["id"] for ld in res.json()["data"])
