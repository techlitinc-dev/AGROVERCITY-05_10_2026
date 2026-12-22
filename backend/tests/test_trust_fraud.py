"""WS-03 trust & safety / M8 fraud + payout-anomaly tests."""
from app.services.ai import config_store
from app.services.settlements import run_settlements
from tests.test_admin import ADMIN_HEADERS
from tests.test_diary import auth, seed_user

PERIOD = ("2026-10-01", "2026-10-07")
ADMIN_MUTATION = {**ADMIN_HEADERS, "X-Admin-Role": "superadmin", "X-Audit-Reason": "review"}


def _seed_ring(user_store):
    """Two seller accounts sharing one device token + a pending settlement line
    each — enough cluster signal for the fraud scan to run over."""
    for uid in ("ring-a", "ring-b"):
        user_store[f"users/{uid}"] = {
            "id": uid, "linkedProfiles": ["seller"], "activeProfile": "seller",
            "primaryProfile": "seller", "kycStatus": "verified",
        }
        user_store[f"users/{uid}/devices/d1"] = {"id": "d1", "token": "shared-device-token"}
        user_store[f"settlements/st_{uid}"] = {
            "id": f"st_{uid}", "entityId": uid, "role": "seller", "status": "pending",
            "netRupees": 5000, "createdAt": "2026-10-02T00:00:00+00:00",
        }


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
    # Seed two settlement lines; the suspicious one carries the held state the
    # fraud scan would write (under the AI shim the scan scores risk 0, so the
    # hold/release API contract is exercised directly).
    for line_id, owner, gross, held in (
        ("st-big", "owner-big", 6000000, True),
        ("st-small", "owner-small", 10000, False),
    ):
        user_store[f"settlements/{line_id}"] = {
            "id": line_id, "entityId": owner, "role": "equipmentRental",
            "status": "pending", "grossRupees": gross, "netRupees": gross,
            "held": held, "holdReason": "payout anomaly" if held else None,
            "heldByRole": "finance_admin" if held else None,
            "createdAt": "2026-10-02T00:00:00+00:00",
        }
        user_store[f"users/{owner}"] = {
            "id": owner, "linkedProfiles": ["equipmentOwner"],
            "activeProfile": "equipmentOwner", "kycStatus": "verified",
        }

    # Held lines surface in the finance_admin review queue.
    queue = await client.get("/v1/settlements/holds", headers=ADMIN_MUTATION)
    assert queue.status_code == 200
    assert [d["id"] for d in queue.json()["data"]] == ["st-big"]

    # Release with a reason → audit_logs entry written.
    resp = await client.post(
        "/v1/settlements/holds/st-big/release",
        json={"reason": "verified legitimate payout"},
        headers=ADMIN_MUTATION,
    )
    assert resp.status_code == 200
    assert user_store["settlements/st-big"]["held"] is False
    assert user_store["settlements/st-big"]["holdStatus"] == "released"
    assert any(
        isinstance(v, dict) and v.get("action") == "settlement_hold_released" and v.get("reason")
        for v in user_store.values()
    )
    # Releasing a non-held line → 404.
    resp = await client.post(
        "/v1/settlements/holds/st-big/release",
        json={"reason": "again"},
        headers=ADMIN_MUTATION,
    )
    assert resp.status_code == 404

    # Reject without a reason → 422.
    user_store["settlements/st-big"]["held"] = True
    resp = await client.post(
        "/v1/settlements/holds/st-big/reject", json={"reason": ""}, headers=ADMIN_MUTATION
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
