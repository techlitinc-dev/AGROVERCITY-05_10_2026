"""D8 — paused milk clients must not accept deliveries.

Backend enforcement (single + bulk): a paused client rejects status
"delivered" with 409 CLIENT_PAUSED; skipped/paused day-register markers stay
allowed; resume restores the flow; history is untouched; cross-vendor stays
404; the duplicate guard still prevents retry duplicates.
"""
from tests.test_diary import auth
from tests.test_milk_vendor import client_payload, make_client, seed_vendor, setup_vendor

DAY = "2026-12-03"


async def _pause(client, token, client_id):
    res = await client.post(f"/v1/milk-vendor/clients/{client_id}/pause", json={}, headers=auth(token))
    assert res.status_code == 200, res.text


async def _resume(client, token, client_id):
    res = await client.post(f"/v1/milk-vendor/clients/{client_id}/resume", json={}, headers=auth(token))
    assert res.status_code == 200, res.text


async def _deliver(client, token, client_id, status="delivered", **over):
    return await client.post(
        "/v1/milk-vendor/deliveries",
        json={"clientId": client_id, "deliveryDate": DAY, "status": status, **over},
        headers=auth(token),
    )


async def test_active_client_accepts_delivery(client, user_store):
    token = seed_vendor(user_store, "mv-p1")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 201


async def test_paused_client_rejects_delivered_409(client, user_store):
    token = seed_vendor(user_store, "mv-p2")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    await _pause(client, token, created["id"])
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    # extra deliveries are also "delivered" records
    res = await _deliver(client, token, created["id"], extra=True)
    assert res.status_code == 409


async def test_paused_client_allows_day_register_markers(client, user_store):
    token = seed_vendor(user_store, "mv-p3")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    await _pause(client, token, created["id"])
    res = await _deliver(client, token, created["id"], status="skipped")
    assert res.status_code == 201


async def test_bulk_save_rejects_paused_client(client, user_store):
    token = seed_vendor(user_store, "mv-p4")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    await _pause(client, token, created["id"])
    res = await client.post(
        "/v1/milk-vendor/deliveries/bulk",
        json={"deliveryDate": DAY, "entries": [{"clientId": created["id"], "status": "delivered"}]},
        headers=auth(token),
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"


async def test_resume_restores_delivery_flow(client, user_store):
    token = seed_vendor(user_store, "mv-p5")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    await _pause(client, token, created["id"])
    assert (await _deliver(client, token, created["id"])).status_code == 409
    await _resume(client, token, created["id"])
    assert (await _deliver(client, token, created["id"])).status_code == 201


async def test_duplicate_retry_guard_still_works(client, user_store):
    token = seed_vendor(user_store, "mv-p6")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    assert (await _deliver(client, token, created["id"])).status_code == 201
    dup = await _deliver(client, token, created["id"])
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_DELIVERY"


async def test_history_survives_pause(client, user_store):
    token = seed_vendor(user_store, "mv-p7")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    assert (await _deliver(client, token, created["id"], deliveryDate="2026-12-01")).status_code == 201
    await _pause(client, token, created["id"])
    res = await client.get(
        f"/v1/milk-vendor/deliveries?clientId={created['id']}&from=2026-12-01&to=2026-12-01",
        headers=auth(token),
    )
    assert res.status_code == 200
    rows = res.json().get("data") or res.json().get("deliveries") or res.json()
    assert any(d.get("deliveryDate") == "2026-12-01" for d in rows)


async def test_cross_vendor_paused_client_still_404(client, user_store):
    token_a = seed_vendor(user_store, "mv-p8")
    token_b = seed_vendor(user_store, "mv-p9")
    product = await setup_vendor(client, token_a)
    await setup_vendor(client, token_b)
    created = await make_client(client, token_a, product["id"])
    await _pause(client, token_a, created["id"])
    res = await _deliver(client, token_b, created["id"])
    assert res.status_code == 404


async def test_pause_landing_mid_request_still_blocks_delivery(client, user_store, monkeypatch):
    """Race: the pause lands after create_delivery read the client doc but
    before the delivery write commits — the write must still be refused."""
    import app.routers.milk_vendor as mvr

    token = seed_vendor(user_store, "mv-race1")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    orig = mvr._duplicate_delivery

    async def pausing_dup(*args, **kwargs):
        user_store[f"milk_clients/{created['id']}"]["status"] = "paused"
        return await orig(*args, **kwargs)

    monkeypatch.setattr(mvr, "_duplicate_delivery", pausing_dup)
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    assert not any(k.startswith("milk_deliveries/") for k in user_store)


async def test_pause_landing_mid_request_allows_skipped_marker(client, user_store, monkeypatch):
    """The day-register markers stay allowed even when the pause lands inside
    the request window."""
    import app.routers.milk_vendor as mvr

    token = seed_vendor(user_store, "mv-race2")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    orig = mvr._duplicate_delivery

    async def pausing_dup(*args, **kwargs):
        user_store[f"milk_clients/{created['id']}"]["status"] = "paused"
        return await orig(*args, **kwargs)

    monkeypatch.setattr(mvr, "_duplicate_delivery", pausing_dup)
    res = await _deliver(client, token, created["id"], status="skipped")
    assert res.status_code == 201


async def test_pause_landing_mid_bulk_blocks_delivered_entries(client, user_store, monkeypatch):
    """Same race through the bulk day-save path."""
    import app.routers.milk_vendor as mvr

    token = seed_vendor(user_store, "mv-race3")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    orig = mvr._duplicate_delivery

    async def pausing_dup(*args, **kwargs):
        user_store[f"milk_clients/{created['id']}"]["status"] = "paused"
        return await orig(*args, **kwargs)

    monkeypatch.setattr(mvr, "_duplicate_delivery", pausing_dup)
    res = await client.post(
        "/v1/milk-vendor/deliveries/bulk",
        json={"deliveryDate": DAY, "entries": [{"clientId": created["id"], "status": "delivered"}]},
        headers=auth(token),
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    assert not any(k.startswith("milk_deliveries/") for k in user_store)
