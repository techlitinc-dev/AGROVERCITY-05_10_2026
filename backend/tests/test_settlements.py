from app.core.config import settings
from tests.test_diary import auth, seed_user

PERIOD = {"periodStart": "2026-09-07", "periodEnd": "2026-09-13"}


def _seed_transport(user_store, owner_uid, bookings):
    """Delivered transport bookings — under direct-connect these must NOT
    accrue a transport settlement bucket (fares settle directly between
    farmer and transporter)."""
    for i, fare in enumerate(bookings):
        vehicle_id = f"veh-{owner_uid}"
        user_store[f"vehicles/{vehicle_id}"] = {"id": vehicle_id, "ownerId": owner_uid}
        user_store[f"transport_bookings/b-{owner_uid}-{i}"] = {
            "id": f"b-{owner_uid}-{i}",
            "status": "delivered",
            "fare": fare,
            "vehicleId": vehicle_id,
            "date": "2026-09-08",
        }


async def test_job_ignores_transport_fares_under_direct_connect(client, user_store):
    _seed_transport(user_store, "uid-t1", [800, 1200])
    resp = await client.post("/v1/jobs/settlements/run", json=PERIOD)
    assert resp.status_code == 200
    assert resp.json()["created"] == 0
    assert not any(k.startswith("settlements/st_transport_") for k in user_store)




async def test_cron_secret_required(client, user_store, monkeypatch):
    monkeypatch.setattr(settings, "cron_secret", "s3cret")
    resp = await client.post("/v1/jobs/settlements/run", json=PERIOD)
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "CRON_UNAUTHORIZED"
    resp = await client.post(
        "/v1/jobs/settlements/run", json=PERIOD, headers={"X-Cron-Secret": "wrong"}
    )
    assert resp.status_code == 401
    resp = await client.post(
        "/v1/jobs/settlements/run", json=PERIOD, headers={"X-Cron-Secret": "s3cret"}
    )
    assert resp.status_code == 200




