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
