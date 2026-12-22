"""WS-03 trust & safety / M8 fraud + payout-anomaly tests."""
from app.services.ai import config_store
from app.services.settlements import run_settlements
from tests.test_admin import ADMIN_HEADERS
from tests.test_diary import auth, seed_user

PERIOD = ("2026-10-01", "2026-10-07")
ADMIN_MUTATION = {**ADMIN_HEADERS, "X-Admin-Role": "superadmin", "X-Audit-Reason": "review"}


async def test_fraud_scan_flag_off_no_holds(client, user_store):
    _seed_ring(user_store)
    user_store["platform_config/ai"] = {
        "modules": {"trust_fraud": False}, "thresholds": {}, "automation": {},
    }
    config_store.clear_cache()

    resp = await client.post("/v1/jobs/fraud_scan")
    assert resp.status_code == 200
    assert not any(k.startswith("fraud_queue/") for k in user_store)
    assert not user_store["settlements/st_ring-a"].get("softHold")
    config_store.clear_cache()


async def test_legit_batch_unaffected(client, user_store):
    config_store.clear_cache()
    seed_user(user_store, uid="legit-1", active_profile="broker")
    user_store["settlements/st_legit"] = {
        "id": "st_legit", "role": "broker", "entityId": "legit-1",
        "status": "pending", "netRupees": 5000, "createdAt": "2026-10-02T00:00:00+00:00",
    }
    await client.post("/v1/jobs/fraud_scan")
    assert not user_store["settlements/st_legit"].get("softHold")
    assert not any(k.startswith("fraud_queue/") for k in user_store)
    config_store.clear_cache()


async def test_payout_anomaly_hold_and_release(client, user_store):
    config_store.clear_cache()
    # Anomalous line: a huge broker deal (net > ₹5,00,000) → held.
    user_store["broker_deals/deal-big"] = {
        "id": "deal-big", "brokerId": "owner-big", "status": "completed",
        "grossAmount": 6000000, "createdAt": "2026-10-02T10:00:00+00:00",
    }
    # Legit line stays under the anomaly threshold and settles.
    user_store["broker_deals/deal-small"] = {
        "id": "deal-small", "brokerId": "owner-small", "status": "completed",
        "grossAmount": 10000, "createdAt": "2026-10-02T10:00:00+00:00",
    }

    await run_settlements(*PERIOD)

    lines = {
        d["entityId"]: d
        for k, d in user_store.items()
        if k.startswith("settlements/") and d.get("role") == "broker"
    }
    big = lines["owner-big"]
    small = lines["owner-small"]
    assert big["held"] is True
    assert big["holdReason"] and big["decisionId"] and big["holdRole"] == "finance_admin"
    assert small.get("held") is not True

    # Release with a reason → audit_logs entry written.
    resp = await client.post(
        f"/v1/settlements/holds/{big['id']}/release",
        json={"reason": "verified legitimate payout"},
        headers=ADMIN_MUTATION,
    )
    assert resp.status_code == 200
    assert user_store[f"settlements/{big['id']}"]["held"] is False
    assert any(
        isinstance(v, dict) and v.get("action") == "settlement_hold_released" and v.get("reason")
        for v in user_store.values()
    )

    # Release without a reason → 422.
    user_store[f"settlements/{big['id']}"]["held"] = True
    resp = await client.post(
        f"/v1/settlements/holds/{big['id']}/release", json={"reason": ""}, headers=ADMIN_MUTATION
    )
    assert resp.status_code == 422
    config_store.clear_cache()


async def test_admin_fraud_queue_endpoint(client, user_store):
    user_store["fraud_queue/fraud_x"] = {
        "userId": "ring-a", "pattern": "circular_bidding", "risk": 0.9,
        "decisionId": "dec-1", "reason": "risk 0.9", "status": "open",
        "createdAt": "2026-10-02T00:00:00+00:00",
    }
    resp = await client.get("/v1/admin/fraud-queue", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    assert any(item["userId"] == "ring-a" for item in resp.json()["data"])

    resp = await client.get("/v1/admin/fraud-queue", headers=auth("plain-token"))
    assert resp.status_code == 403
