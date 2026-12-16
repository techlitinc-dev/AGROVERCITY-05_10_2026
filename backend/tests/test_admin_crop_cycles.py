"""Admin crop-cycle edit contract — partial updates from the ops edit form.

Regression: the edit form sends only the fields the operator filled (the
gateway drops empties); the PUT used to demand the full create body
(farmerId + crop required) so every edit failed with 422.
"""
ADMIN_HEADERS = {"Authorization": "Bearer admin-token"}
ADMIN_MUTATION_HEADERS = {
    **ADMIN_HEADERS,
    "X-Admin-Role": "superadmin",
    "X-Audit-Reason": "crop cycle edit test",
}
PLAIN_HEADERS = {"Authorization": "Bearer plain-token"}


async def _seed_cycle(client):
    resp = await client.post(
        "/v1/admin/crop-cycles",
        json={"farmerId": "u-farmer-1", "crop": "Soybean", "season": "Rabi", "areaAcres": 2.5},
        headers=ADMIN_MUTATION_HEADERS,
    )
    assert resp.status_code == 201
    return resp.json()["id"]


async def test_partial_edit_without_farmer_id(client, user_store):
    cid = await _seed_cycle(client)
    resp = await client.put(
        f"/v1/admin/crop-cycles/{cid}", json={"stage": "harvested"}, headers=ADMIN_MUTATION_HEADERS
    )
    assert resp.status_code == 200
    doc = resp.json()
    assert doc["stage"] == "harvested"
    # untouched fields preserved, ownership unchanged
    assert doc["crop"] == "Soybean"
    assert doc["areaAcres"] == 2.5
    assert doc["userId"] == "u-farmer-1"
    assert doc["lastAdminAction"]["action"] == "update"


async def test_edit_can_reassign_owner_and_crop(client, user_store):
    cid = await _seed_cycle(client)
    resp = await client.put(
        f"/v1/admin/crop-cycles/{cid}",
        json={"farmerId": "u-farmer-2", "crop": "Wheat"},
        headers=ADMIN_MUTATION_HEADERS,
    )
    assert resp.status_code == 200
    doc = resp.json()
    assert doc["userId"] == "u-farmer-2"
    assert doc["crop"] == "Wheat"


async def test_edit_validation_and_404(client, user_store):
    cid = await _seed_cycle(client)
    # provided values are still validated
    resp = await client.put(
        f"/v1/admin/crop-cycles/{cid}", json={"crop": ""}, headers=ADMIN_MUTATION_HEADERS
    )
    assert resp.status_code == 422
    resp = await client.put(
        f"/v1/admin/crop-cycles/{cid}", json={"areaAcres": 0}, headers=ADMIN_MUTATION_HEADERS
    )
    assert resp.status_code == 422
    resp = await client.put(
        "/v1/admin/crop-cycles/nope", json={"stage": "growing"}, headers=ADMIN_MUTATION_HEADERS
    )
    assert resp.status_code == 404


async def test_create_still_requires_farmer_and_crop(client, user_store):
    resp = await client.post(
        "/v1/admin/crop-cycles", json={"crop": "Soybean"}, headers=ADMIN_MUTATION_HEADERS
    )
    assert resp.status_code == 422


async def test_edit_requires_admin_and_audit_reason(client, user_store):
    cid = await _seed_cycle(client)
    resp = await client.put(f"/v1/admin/crop-cycles/{cid}", json={"stage": "growing"}, headers=PLAIN_HEADERS)
    assert resp.status_code in (401, 403)
    # admin without the audit reason is refused by admin_action (400 AUDIT_REASON_REQUIRED)
    resp = await client.put(f"/v1/admin/crop-cycles/{cid}", json={"stage": "growing"}, headers=ADMIN_HEADERS)
    assert resp.status_code == 400


async def test_list_fills_blank_document_id_and_delete_soft_deletes_row(client, user_store):
    user_store["crop_cycles/uid-1_tomato_rabi"] = {
        "id": "",
        "userId": "uid-1",
        "crop": "tomato",
        "season": "rabi",
        "createdAt": "2026-12-15T05:00:00+00:00",
    }
    listed = await client.get("/v1/admin/crop-cycles", headers=ADMIN_HEADERS)
    assert listed.status_code == 200
    rows = listed.json()["data"]
    assert len(rows) == 1
    assert rows[0]["id"] == "uid-1_tomato_rabi"
    assert rows[0]["isDeleted"] is False

    deleted = await client.delete(
        f"/v1/admin/crop-cycles/{rows[0]['id']}", headers=ADMIN_MUTATION_HEADERS
    )
    assert deleted.status_code == 204
    stored = user_store["crop_cycles/uid-1_tomato_rabi"]
    assert stored["isDeleted"] is True
    assert stored["status"] == "deleted"
    assert stored["deletedByRole"] == "admin"
    assert stored["deleteReason"] == "crop cycle edit test"

    all_rows = (await client.get("/v1/admin/crop-cycles", headers=ADMIN_HEADERS)).json()
    assert all_rows["total"] == 1
    assert all_rows["data"][0]["isDeleted"] is True
    active_only = (await client.get("/v1/admin/crop-cycles?deleted=false", headers=ADMIN_HEADERS)).json()
    assert active_only["total"] == 0
    deleted_only = (await client.get("/v1/admin/crop-cycles?deleted=true", headers=ADMIN_HEADERS)).json()
    assert deleted_only["total"] == 1

    # deleted cycle cannot be edited or deleted again
    assert (await client.put(
        "/v1/admin/crop-cycles/uid-1_tomato_rabi", json={"stage": "growing"}, headers=ADMIN_MUTATION_HEADERS
    )).status_code == 404
    assert (await client.delete(
        "/v1/admin/crop-cycles/uid-1_tomato_rabi", headers=ADMIN_MUTATION_HEADERS
    )).status_code == 404


async def test_crop_rows_show_general_then_farmer_calculated_npk(client, user_store):
    from tests.test_diary import auth, seed_user

    user_store["users/u-farmer-1"] = {
        "id": "u-farmer-1",
        "name": "Test Farmer",
        "phone": "+919900000099",
        "primaryProfile": "farmer",
        "soilType": "black",
    }
    cid = await _seed_cycle(client)  # Soybean, 2.5 acres

    listed = await client.get("/v1/admin/crop-cycles", headers=ADMIN_HEADERS)
    row = next(r for r in listed.json()["data"] if r["id"] == cid)
    assert row["npk"]["source"] == "general"
    assert row["npk"]["soilType"] == "black"
    assert row["npk"]["ureaKgPerAcre"] == 87.0  # default target 100 / 0.46 / 2.5
    assert row["npk"]["dapKgPerAcre"] == 43.5
    assert row["npk"]["mopKgPerAcre"] == 33.3

    token = seed_user(user_store)
    user_store[f"crop_cycles/{cid}"]["userId"] = "uid-1"
    resp = await client.post(
        "/v1/advisory/npk",
        json={"n": 40, "p": 20, "k": 10, "crop": "Soybean", "soilType": "black"},
        headers=auth(token),
    )
    assert resp.status_code == 200

    listed = await client.get("/v1/admin/crop-cycles", headers=ADMIN_HEADERS)
    row = next(r for r in listed.json()["data"] if r["id"] == cid)
    assert row["npk"]["source"] == "calculated"
    assert row["npk"]["n"] == 40
    assert row["npk"]["ureaKgPerAcre"] == 52.2  # (100 - 40) / 0.46 / 2.5
    assert row["npk"]["calculatedAt"]
