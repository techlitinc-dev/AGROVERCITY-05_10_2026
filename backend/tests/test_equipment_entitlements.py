"""2026-12-22 (user decision): plan limits and prices removed permanently —
every tier on equipmentRental allows an unlimited fleet and every named SaaS
capability (analytics, maintenance suite, priority listing, operator
management, API) is open on every tier."""
from app.services.billing import seed_plans
from tests.test_equipment_owner import MACHINE_BODY, _owner_token
from tests.test_users import _auth


async def _token(client, user_store):
    await seed_plans()
    resp = await _owner_token(client)
    return resp


async def _subscribe(client, token, plan_id):
    resp = await client.post(
        "/v1/billing/subscribe", json={"planId": plan_id}, headers=_auth(token)
    )
    assert resp.status_code == 201
    return resp.json()


async def test_free_tier_allows_unlimited_machines(client, user_store):
    token = await _token(client, user_store)
    resp = await client.post("/v1/equipment", json=MACHINE_BODY, headers=_auth(token))
    assert resp.status_code == 201

    # well past the old Free cap of 1 — no 402
    for _ in range(4):
        resp = await client.post("/v1/equipment", json=MACHINE_BODY, headers=_auth(token))
        assert resp.status_code == 201


async def test_pro_tier_also_unlimited(client, user_store):
    token = await _token(client, user_store)
    await _subscribe(client, token, "equipmentRental_pro")
    for _ in range(7):
        resp = await client.post("/v1/equipment", json=MACHINE_BODY, headers=_auth(token))
        assert resp.status_code == 201


async def test_enterprise_unlimited_fleet(client, user_store):
    token = await _token(client, user_store)
    await _subscribe(client, token, "equipmentRental_enterprise")
    for _ in range(8):
        resp = await client.post("/v1/equipment", json=MACHINE_BODY, headers=_auth(token))
        assert resp.status_code == 201


async def test_analytics_open_on_every_tier(client, user_store):
    token = await _token(client, user_store)
    resp = await client.get("/v1/equipment/owner/analytics", headers=_auth(token))
    assert resp.status_code == 200
    assert "fleetSize" in resp.json()


async def test_enterprise_plan_features_listed(client, user_store):
    await seed_plans()
    resp = await client.get("/v1/billing/plans", params={"persona": "equipmentRental"})
    plans = {p["planId"]: p for p in resp.json()["data"]}
    assert "equipmentRental_enterprise" in plans
    assert plans["equipmentRental_enterprise"]["limits"] == {}
    assert "operatorManagement" in plans["equipmentRental_enterprise"]["features"]
    assert "apiAccess" in plans["equipmentRental_enterprise"]["features"]
    # limits removed permanently on every tier
    assert plans["equipmentRental_free"]["limits"] == {}
    assert plans["equipmentRental_pro"]["limits"] == {}
