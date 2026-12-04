"""G18 — superadmin women-hub businesses & enquiries directory (read-only)."""
from tests.test_diary import seed_user

ADMIN_HEADERS = {"Authorization": "Bearer admin-token"}
PLAIN_HEADERS = {"Authorization": "Bearer plain-token"}


def _seed(user_store):
    seed_user(user_store, uid="u-w1", name="Sunita Deshmukh")
    seed_user(user_store, uid="u-w2", name="Meena Joshi")
    user_store["women_businesses/wb-1"] = {
        "id": "wb-1", "ownerUid": "u-w1", "ownerName": "Sunita Deshmukh",
        "name": "Sunita Papad Udyog", "category": "Food Processing",
        "description": "Home-made papad and pickles",
        "photo": "https://example.test/p.jpg",
        "serviceArea": "Pimpri", "workingDays": "Mon-Sat", "workingTime": "9-5",
        "location": "Pimpri, Pune", "village": "Pimpri", "district": "Pune",
        "lat": 18.6, "lng": 73.8,
        "status": "active", "ratingAvg": 4.5, "ratingCount": 3,
        "createdAt": "2026-11-01T00:00:00+00:00",
    }
    user_store["women_businesses/wb-2"] = {
        "id": "wb-2", "ownerUid": "u-w2", "ownerName": "Meena Joshi",
        "name": "Meena Boutique", "category": "Tailoring",
        "description": "Custom stitching", "photo": None,
        "serviceArea": "Wakad", "workingDays": "Mon-Fri", "workingTime": "10-6",
        "location": "Wakad, Pune", "village": "Wakad", "district": "Pune",
        "lat": None, "lng": None,
        "status": "paused", "ratingAvg": 0.0, "ratingCount": 0,
        "createdAt": "2026-12-01T00:00:00+00:00",
    }
    user_store["women_business_products/pr-1"] = {
        "id": "pr-1", "businessId": "wb-1", "ownerUid": "u-w1", "name": "Masala Papad",
    }
    user_store["women_business_enquiries/enq-1"] = {
        "id": "enq-1", "businessId": "wb-1", "fromUid": "u-f1", "fromName": "Ram Patil",
        "productId": "pr-1", "productName": "Masala Papad", "quantity": "5 kg",
        "message": "Rate for 5 kg?", "status": "pending", "response": None,
        "createdAt": "2026-12-02T00:00:00+00:00",
    }
    user_store["women_business_enquiries/enq-2"] = {
        "id": "enq-2", "businessId": "wb-2", "fromUid": "u-f2", "fromName": "Bala Farmer",
        "productId": None, "productName": "", "quantity": "",
        "message": "Blouse stitching charges?", "status": "responded",
        "response": "₹300 plain, ₹450 designer",
        "createdAt": "2026-12-03T00:00:00+00:00", "respondedAt": "2026-12-03T06:00:00+00:00",
    }


# ----------------------------------------------------------------- businesses

async def test_businesses_list_allowlist_counts_sort(client, user_store):
    _seed(user_store)
    resp = await client.get("/v1/admin/women-hub/businesses", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    # deterministic sort: newest first
    assert [r["id"] for r in body["data"]] == ["wb-2", "wb-1"]
    row = next(r for r in body["data"] if r["id"] == "wb-1")
    assert row["enquiryCount"] == 1
    assert row["productCount"] == 1
    assert row["ownerName"] == "Sunita Deshmukh"
    assert row["status"] == "active"
    # allowlist: no coordinates, photos, or long-form description in list rows
    for absent in ("lat", "lng", "photo", "description", "mpinHash"):
        assert absent not in row


async def test_businesses_filters_and_search(client, user_store):
    _seed(user_store)
    resp = await client.get("/v1/admin/women-hub/businesses", params={"status": "paused"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["wb-2"]

    resp = await client.get("/v1/admin/women-hub/businesses", params={"category": "food"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["wb-1"]

    resp = await client.get("/v1/admin/women-hub/businesses", params={"district": "pune"}, headers=ADMIN_HEADERS)
    assert resp.json()["total"] == 2
    resp = await client.get("/v1/admin/women-hub/businesses", params={"district": "nashik"}, headers=ADMIN_HEADERS)
    assert resp.json()["total"] == 0

    resp = await client.get("/v1/admin/women-hub/businesses", params={"q": "papad"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["wb-1"]
    resp = await client.get("/v1/admin/women-hub/businesses", params={"q": "sunita"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["wb-1"]


async def test_businesses_pagination(client, user_store):
    _seed(user_store)
    resp = await client.get("/v1/admin/women-hub/businesses", params={"pageSize": 1, "page": 2}, headers=ADMIN_HEADERS)
    body = resp.json()
    assert body["total"] == 2
    assert len(body["data"]) == 1
    assert body["data"][0]["id"] == "wb-1"
    resp = await client.get("/v1/admin/women-hub/businesses", params={"pageSize": 101}, headers=ADMIN_HEADERS)
    assert resp.status_code == 422


async def test_business_detail_summary_and_recent(client, user_store):
    _seed(user_store)
    resp = await client.get("/v1/admin/women-hub/businesses/wb-1", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    biz = body["business"]
    assert biz["description"] == "Home-made papad and pickles"
    assert biz["workingDays"] == "Mon-Sat"
    assert biz["productCount"] == 1
    assert biz["enquiryCount"] == 1
    assert biz["pendingEnquiries"] == 1
    assert biz["respondedEnquiries"] == 0
    assert "lat" not in biz and "lng" not in biz
    assert [e["id"] for e in body["recentEnquiries"]] == ["enq-1"]
    assert body["recentEnquiries"][0]["businessName"] == "Sunita Papad Udyog"

    resp = await client.get("/v1/admin/women-hub/businesses/wb-nope", headers=ADMIN_HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------ enquiries

async def test_enquiries_list_join_filters_search(client, user_store):
    _seed(user_store)
    resp = await client.get("/v1/admin/women-hub/enquiries", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    # newest first
    assert [r["id"] for r in body["data"]] == ["enq-2", "enq-1"]
    row = next(r for r in body["data"] if r["id"] == "enq-1")
    assert row["businessName"] == "Sunita Papad Udyog"
    assert row["fromName"] == "Ram Patil"
    assert row["status"] == "pending"
    for absent in ("fromUid_mpin", "mpinHash", "photo"):
        assert absent not in row

    resp = await client.get("/v1/admin/women-hub/enquiries", params={"status": "responded"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["enq-2"]

    resp = await client.get("/v1/admin/women-hub/enquiries", params={"businessId": "wb-1"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["enq-1"]

    resp = await client.get("/v1/admin/women-hub/enquiries", params={"q": "blouse"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["enq-2"]
    resp = await client.get("/v1/admin/women-hub/enquiries", params={"q": "papad udyog"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["enq-1"]
    resp = await client.get("/v1/admin/women-hub/enquiries", params={"q": "no-such-thing"}, headers=ADMIN_HEADERS)
    assert resp.json()["total"] == 0


async def test_directory_requires_superadmin(client, user_store):
    _seed(user_store)
    for path in ("/v1/admin/women-hub/businesses", "/v1/admin/women-hub/businesses/wb-1", "/v1/admin/women-hub/enquiries"):
        assert (await client.get(path, headers=PLAIN_HEADERS)).status_code == 403
        assert (await client.get(path)).status_code == 401
