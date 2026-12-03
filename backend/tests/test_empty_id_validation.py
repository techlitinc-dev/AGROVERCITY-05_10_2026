"""D4 — empty/blank document IDs are rejected with 4xx before Firestore.

Covers the three confirmed 500 sites: transport accept-bid (bidId), milk
client create (defaultProductId), milk delivery create (clientId) — plus
positive controls that the valid flows still work.
"""
from tests.test_diary import auth as _auth
from tests.test_milk_vendor import client_payload, make_client, seed_vendor, setup_vendor
from tests.test_transport_bid_privacy import _seed, _setup_load_with_two_bids


async def test_accept_bid_empty_bid_id_422_not_500(client, user_store):
    owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    for bad in ("", "   "):
        res = await client.post(
            f"/v1/transport/loads/{load['id']}/accept-bid",
            json={"bidId": bad, "termsAccepted": True},
            headers=_auth(owner),
        )
        assert res.status_code == 422, res.text
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_accept_bid_unknown_bid_id_still_404(client, user_store):
    owner, _ta, _tb, load, _ba, _bb = await _setup_load_with_two_bids(client, user_store)
    res = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": "bid_does_not_exist", "termsAccepted": True},
        headers=_auth(owner),
    )
    assert res.status_code == 404


async def test_accept_bid_valid_flow_still_works(client, user_store):
    owner, _ta, _tb, load, bid_a, _bb = await _setup_load_with_two_bids(client, user_store)
    res = await client.post(
        f"/v1/transport/loads/{load['id']}/accept-bid",
        json={"bidId": bid_a["id"], "termsAccepted": True},
        headers=_auth(owner),
    )
    assert res.status_code == 200
    assert res.json()["booking"]["status"] == "accepted"


async def test_milk_client_missing_product_id_422_not_500(client, user_store):
    token = seed_vendor(user_store, "mv-d4a")
    await setup_vendor(client, token)
    for missing in ({}, {"defaultProductId": ""}, {"defaultProductId": "   "}):
        payload = client_payload(**missing)
        payload.setdefault("defaultProductId", missing.get("defaultProductId", ""))
        res = await client.post("/v1/milk-vendor/clients", json=payload, headers=_auth(token))
        assert res.status_code == 422, res.text
        assert res.json()["error"]["code"] == "INVALID_PRODUCT"


async def test_milk_client_valid_create_still_works(client, user_store):
    token = seed_vendor(user_store, "mv-d4b")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    assert created["id"].startswith("mvc_")


async def test_milk_delivery_empty_client_id_404_not_500(client, user_store):
    token = seed_vendor(user_store, "mv-d4c")
    await setup_vendor(client, token)
    for bad in ("", "   "):
        res = await client.post(
            "/v1/milk-vendor/deliveries",
            json={"clientId": bad, "deliveryDate": "2026-12-03", "status": "delivered"},
            headers=_auth(token),
        )
        assert res.status_code == 404, res.text
        assert res.json()["error"]["code"] == "CLIENT_NOT_FOUND"


async def test_milk_delivery_valid_flow_still_works(client, user_store):
    token = seed_vendor(user_store, "mv-d4d")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    res = await client.post(
        "/v1/milk-vendor/deliveries",
        json={"clientId": created["id"], "deliveryDate": "2026-12-03", "status": "delivered"},
        headers=_auth(token),
    )
    assert res.status_code == 201
