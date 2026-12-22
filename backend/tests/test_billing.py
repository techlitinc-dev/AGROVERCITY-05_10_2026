import hashlib
import hmac
import json

from app.core.config import settings
from app.services.billing import seed_plans
from tests.test_diary import auth, seed_user
from tests.test_equipment_owner import MACHINE_BODY
from tests.test_transport import VEHICLE_BODY


async def test_plans_seeded_and_listed(client, user_store):
    await seed_plans()
    resp = await client.get("/v1/billing/plans", params={"persona": "transport"})
    assert resp.status_code == 200
    plans = {p["planId"]: p for p in resp.json()["data"]}
    assert {"transport_free", "transport_pro"} <= set(plans)
    assert plans["transport_pro"]["priceMonthlyPaisa"] == 0  # prices removed 2026-12-22
    assert plans["transport_pro"]["commission"] == "10%"


async def test_free_tier_allows_unlimited_machines_and_upgrade_still_records(client, user_store):
    """2026-12-22: plan limits removed permanently — the free tier no longer
    caps machines; subscribing to a paid tier still records a subscription."""
    await seed_plans()
    token = seed_user(user_store, uid="uid-eq", active_profile="equipmentRental")
    headers = auth(token)

    resp = await client.post("/v1/equipment", json=MACHINE_BODY, headers=headers)
    assert resp.status_code == 201

    # well past the old Free cap of 1 — still no 402
    for i in range(4):
        resp = await client.post(
            "/v1/equipment",
            json={**MACHINE_BODY, "registrationNo": f"REG-FREE-{i}"},
            headers=headers,
        )
        assert resp.status_code == 201

    subscribed = await client.post(
        "/v1/billing/subscribe",
        json={"planId": "equipmentRental_pro"},
        headers=headers,
    )
    assert subscribed.status_code == 201
    assert subscribed.json()["status"] == "active"

    # well past the old Pro cap of 5 — still no 402
    for i in range(6):
        resp = await client.post(
            "/v1/equipment",
            json={**MACHINE_BODY, "registrationNo": f"REG-PRO-{i}"},
            headers=headers,
        )
        assert resp.status_code == 201


async def test_transport_fleet_unlimited_on_all_tiers(client, user_store):
    """Direct-connect: fleet size is not paywalled — Free and Pro both allow
    unlimited vehicles (the old caps were 1 and 5)."""
    await seed_plans()
    token = seed_user(user_store, uid="uid-tr", active_profile="transport")
    headers = auth(token)

    resp = await client.post("/v1/transport/vehicles", json=VEHICLE_BODY, headers=headers)
    assert resp.status_code == 201

    # well past the old Free cap of 1 — still no 402
    for i in range(3):
        extra = await client.post(
            "/v1/transport/vehicles",
            json={**VEHICLE_BODY, "registrationNo": f"MH15 BB 000{i}"},
            headers=headers,
        )
        assert extra.status_code == 201

    subscribed = await client.post(
        "/v1/billing/subscribe", json={"planId": "transport_pro"}, headers=headers
    )
    assert subscribed.status_code == 201
    # well past the old Pro cap of 5 — still no 402
    for i in range(6):
        resp = await client.post(
            "/v1/transport/vehicles",
            json={**VEHICLE_BODY, "registrationNo": f"MH15 CC 000{i}"},
            headers=headers,
        )
        assert resp.status_code == 201


async def test_subscription_status_from_webhook(client, user_store, monkeypatch):
    monkeypatch.setattr(settings, "razorpay_webhook_secret", "whsec_test")
    user_store["subscriptions/sub_1"] = {
        "subId": "sub_1",
        "userId": "uid-1",
        "planId": "transport_pro",
        "status": "past_due",
        "provider": "razorpay_sub",
        "providerRef": "sub_test_1",
        "currentPeriodEnd": "2026-11-01T00:00:00+00:00",
        "createdAt": "2026-10-01T00:00:00+00:00",
    }
    body = json.dumps(
        {
            "id": "evt_sub_1",
            "event": "subscription.charged",
            "payload": {"subscription": {"entity": {"id": "sub_test_1"}}},
        }
    ).encode()
    signature = hmac.new(b"whsec_test", body, hashlib.sha256).hexdigest()
    resp = await client.post(
        "/v1/payments/webhook", content=body, headers={"X-Razorpay-Signature": signature}
    )
    assert resp.status_code == 200
    assert user_store["subscriptions/sub_1"]["status"] == "active"


async def test_farmer_core_loop_has_no_entitlement_checks(client, user_store):
    await seed_plans()
    token = seed_user(user_store, uid="uid-farmer-b", active_profile="farmer")
    entry = {
        "title": "Sold wheat",
        "category": "sale",
        "type": "income",
        "amount": 5000,
        "date": "2026-09-13",
        "cropName": "Wheat",
    }
    resp = await client.post("/v1/diary/entries", json=entry, headers=auth(token))
    assert resp.status_code == 201

    plans = await client.get("/v1/billing/plans", params={"persona": "farmer"})
    farmer_plan = plans.json()["data"][0]
    assert farmer_plan["priceMonthlyPaisa"] == 0
    assert farmer_plan["limits"] == {}
