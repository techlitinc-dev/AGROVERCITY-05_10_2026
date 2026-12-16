from tests.test_diary import auth, seed_user


# The GET endpoint now uses the shared, conftest-faked `query_with_ids`
# helper (Batch 4's raw-get_db chain — and the file-local fake for it — is
# gone), so these tests run on the standard in-memory store like every other
# router's tests.


def _cycle(uid, crop, season, created_at, **overrides):
    doc = {
        "id": f"{uid}_{crop}_{season}",
        "userId": uid,
        "crop": crop,
        "season": season,
        "createdAt": created_at,
    }
    doc.update(overrides)
    return doc


async def test_list_cycles_empty(client, user_store):
    token = seed_user(user_store)
    resp = await client.get("/v1/farmer/crops", headers=auth(token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"] == []
    assert body["total"] == 0


async def test_list_cycles_own_only_newest_first(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-1_onion_Kharif"] = _cycle(
        "uid-1", "onion", "Kharif", "2026-09-01T00:00:00+00:00"
    )
    user_store["crop_cycles/uid-1_wheat_Rabi"] = _cycle(
        "uid-1", "wheat", "Rabi", "2026-10-01T00:00:00+00:00"
    )
    user_store["crop_cycles/uid-2_soybean_Kharif"] = _cycle(
        "uid-2", "soybean", "Kharif", "2026-10-05T00:00:00+00:00"
    )
    resp = await client.get("/v1/farmer/crops", headers=auth(token))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2
    assert [d["crop"] for d in data] == ["wheat", "onion"]


async def test_patch_own_cycle(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-1_onion_Kharif"] = _cycle(
        "uid-1", "onion", "Kharif", "2026-09-01T00:00:00+00:00", stage="sowing"
    )
    resp = await client.patch(
        "/v1/farmer/crops/uid-1_onion_Kharif",
        json={"stage": "flowering", "status": "growing", "notes": "Lodging observed after rain"},
        headers=auth(token),
    )
    assert resp.status_code == 200
    doc = user_store["crop_cycles/uid-1_onion_Kharif"]
    assert doc["stage"] == "flowering"
    assert doc["status"] == "growing"
    assert doc["notes"] == "Lodging observed after rain"
    assert doc["updatedAt"]


async def test_patch_leaves_other_fields(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-1_onion_Kharif"] = _cycle(
        "uid-1", "onion", "Kharif", "2026-09-01T00:00:00+00:00", plannedDate="2026-09-05"
    )
    resp = await client.patch(
        "/v1/farmer/crops/uid-1_onion_Kharif",
        json={"stage": "harvest"},
        headers=auth(token),
    )
    assert resp.status_code == 200
    doc = user_store["crop_cycles/uid-1_onion_Kharif"]
    assert doc["crop"] == "onion"
    assert doc["plannedDate"] == "2026-09-05"


async def test_patch_foreign_cycle_404(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-2_onion_Kharif"] = _cycle(
        "uid-2", "onion", "Kharif", "2026-09-01T00:00:00+00:00"
    )
    resp = await client.patch(
        "/v1/farmer/crops/uid-2_onion_Kharif",
        json={"stage": "harvest"},
        headers=auth(token),
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CROP_CYCLE_NOT_FOUND"
    assert user_store["crop_cycles/uid-2_onion_Kharif"].get("stage") is None


async def test_patch_missing_cycle_404(client, user_store):
    token = seed_user(user_store)
    resp = await client.patch(
        "/v1/farmer/crops/nope",
        json={"stage": "sowing"},
        headers=auth(token),
    )
    assert resp.status_code == 404


async def test_unauthenticated_rejected(client, user_store):
    resp = await client.get("/v1/farmer/crops")
    assert resp.status_code in (401, 403)
    resp = await client.patch("/v1/farmer/crops/uid-1_onion_Kharif", json={"stage": "sowing"})
    assert resp.status_code in (401, 403)
    resp = await client.post("/v1/farmer/crops", json={"name": "wheat"})
    assert resp.status_code in (401, 403)


async def test_post_android_manual_crop_payload(client, user_store):
    """Android My Crops sends {name, nameMr, variety, acres} — must persist to crop_cycles."""
    token = seed_user(user_store)
    resp = await client.post(
        "/v1/farmer/crops",
        json={"name": "Soybean", "nameMr": "सोयाबीन", "variety": "JS 9560", "acres": 2.5},
        headers=auth(token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["crop"] == "Soybean"
    assert body["areaAcres"] == 2.5
    assert body["variety"] == "JS 9560"
    assert body["stage"] == "growing"
    assert body["fromPlanner"] is False

    listed = await client.get("/v1/farmer/crops", headers=auth(token))
    assert listed.json()["total"] == 1
    assert listed.json()["data"][0]["crop"] == "Soybean"

    # Retry with the same crop + season updates in place instead of duplicating
    again = await client.post(
        "/v1/farmer/crops",
        json={"name": "Soybean", "acres": 3.0},
        headers=auth(token),
    )
    assert again.status_code == 201
    assert again.json()["id"] == body["id"]
    assert again.json()["areaAcres"] == 3.0
    assert (await client.get("/v1/farmer/crops", headers=auth(token))).json()["total"] == 1


async def test_post_manual_crop_rejects_blank_name_and_bad_area(client, user_store):
    token = seed_user(user_store)
    resp = await client.post("/v1/farmer/crops", json={"name": "   "}, headers=auth(token))
    assert resp.status_code == 422
    assert resp.json()["error"]["fieldErrors"]["name"]
    resp = await client.post("/v1/farmer/crops", json={"name": "Wheat", "acres": 0}, headers=auth(token))
    assert resp.status_code == 422


async def test_delete_own_cycle_soft_deletes_and_hides_from_farmer(client, user_store):
    token = seed_user(user_store)
    created = await client.post("/v1/farmer/crops", json={"name": "Bajra", "acres": 1.5}, headers=auth(token))
    cycle_id = created.json()["id"]
    assert f"crop_cycles/{cycle_id}" in user_store

    resp = await client.delete(f"/v1/farmer/crops/{cycle_id}", headers=auth(token))
    assert resp.status_code == 204
    stored = user_store[f"crop_cycles/{cycle_id}"]
    assert stored["isDeleted"] is True
    assert stored["status"] == "deleted"
    assert stored["deletedByRole"] == "farmer"
    assert stored["deletedAt"]
    assert (await client.get("/v1/farmer/crops", headers=auth(token))).json()["total"] == 0

    # second delete returns 404
    assert (await client.delete(f"/v1/farmer/crops/{cycle_id}", headers=auth(token))).status_code == 404

    # re-adding the same crop + season revives it
    again = await client.post("/v1/farmer/crops", json={"name": "Bajra", "acres": 2.0}, headers=auth(token))
    assert again.status_code == 201
    revived = again.json()
    assert revived["id"] == cycle_id
    assert revived["status"] == "growing"
    assert "deletedAt" not in revived and "isDeleted" not in revived
    assert (await client.get("/v1/farmer/crops", headers=auth(token))).json()["total"] == 1


async def test_patch_status_deleted_soft_deletes_cycle(client, user_store):
    """Installed Android builds mark a crop deleted via PATCH {status: 'deleted'}."""
    token = seed_user(user_store)
    user_store["crop_cycles/uid-1_tomato_Rabi"] = _cycle(
        "uid-1", "tomato", "Rabi", "2026-12-15T05:00:00+00:00", status="growing", stage="growing"
    )
    resp = await client.patch(
        "/v1/farmer/crops/uid-1_tomato_Rabi",
        json={"status": "deleted"},
        headers=auth(token),
    )
    assert resp.status_code == 200
    stored = user_store["crop_cycles/uid-1_tomato_Rabi"]
    assert stored["isDeleted"] is True
    assert stored["deletedByRole"] == "farmer"
    assert stored["deletedAt"]
    assert (await client.get("/v1/farmer/crops", headers=auth(token))).json()["total"] == 0


async def test_delete_foreign_or_missing_cycle_404(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-2_onion_Kharif"] = _cycle(
        "uid-2", "onion", "Kharif", "2026-09-01T00:00:00+00:00"
    )
    resp = await client.delete("/v1/farmer/crops/uid-2_onion_Kharif", headers=auth(token))
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "CROP_CYCLE_NOT_FOUND"
    assert "crop_cycles/uid-2_onion_Kharif" in user_store

    resp = await client.delete("/v1/farmer/crops/nope", headers=auth(token))
    assert resp.status_code == 404


async def test_delete_unauthenticated_rejected(client, user_store):
    user_store["crop_cycles/uid-1_onion_Kharif"] = _cycle(
        "uid-1", "onion", "Kharif", "2026-09-01T00:00:00+00:00"
    )
    resp = await client.delete("/v1/farmer/crops/uid-1_onion_Kharif")
    assert resp.status_code in (401, 403)
    assert "crop_cycles/uid-1_onion_Kharif" in user_store


async def test_manual_add_reuses_existing_lowercase_season_cycle(client, user_store):
    token = seed_user(user_store)
    user_store["crop_cycles/uid-1_tomato_rabi"] = {
        "userId": "uid-1",
        "crop": "tomato",
        "season": "rabi",
        "fromPlanner": True,
        "createdAt": "2026-12-15T05:00:00+00:00",
    }
    resp = await client.post(
        "/v1/farmer/crops",
        json={"name": "tomato", "season": "RABI", "acres": 2.0},
        headers=auth(token),
    )
    assert resp.status_code == 201
    assert resp.json()["id"] == "uid-1_tomato_rabi"
    assert resp.json()["areaAcres"] == 2.0
    assert (await client.get("/v1/farmer/crops", headers=auth(token))).json()["total"] == 1
