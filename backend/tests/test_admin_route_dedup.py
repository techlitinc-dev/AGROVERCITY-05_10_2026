"""D14 — shadowed admin GET routes: canonical-contract acceptance tests.

Each affected path had two registered handlers (first-registered wins), so
the intended contract was unreachable. These tests pin the canonical
contract for:

- D14-b  GET /v1/admin/users          (admin.list_users — gateway contract)
- D14-a  GET /v1/admin/nurseries
- D14-c  GET /v1/admin/land/listings

plus a global guard: every method/path pair must have exactly one handler.
"""
from tests.test_diary import seed_user

ADMIN_HEADERS = {"Authorization": "Bearer admin-token"}
PLAIN_HEADERS = {"Authorization": "Bearer plain-token"}


# ---------------------------------------------------------------------------
# D14-b — GET /v1/admin/users
# ---------------------------------------------------------------------------

def _seed_directory(user_store):
    seed_user(user_store, uid="u-mh-1", name="Asha Patil", state="Maharashtra", district="Pune")
    seed_user(user_store, uid="u-mh-2", name="Bala Patil", state="Maharashtra", district="Nashik")
    seed_user(user_store, uid="u-gj-1", name="Chirag Shah", state="Gujarat", district="Surat")


async def test_admin_users_state_filter(client, user_store):
    _seed_directory(user_store)
    resp = await client.get("/v1/admin/users", params={"state": "maharashtra"}, headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    ids = {u["id"] for u in resp.json()["data"]}
    assert ids == {"u-mh-1", "u-mh-2"}


async def test_admin_users_district_filter(client, user_store):
    _seed_directory(user_store)
    resp = await client.get("/v1/admin/users", params={"district": "Pune"}, headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    assert [u["id"] for u in resp.json()["data"]] == ["u-mh-1"]


async def test_admin_users_state_and_district_combined(client, user_store):
    _seed_directory(user_store)
    resp = await client.get(
        "/v1/admin/users", params={"state": "Maharashtra", "district": "Nashik"}, headers=ADMIN_HEADERS
    )
    assert [u["id"] for u in resp.json()["data"]] == ["u-mh-2"]
    resp = await client.get(
        "/v1/admin/users", params={"state": "Gujarat", "district": "Pune"}, headers=ADMIN_HEADERS
    )
    assert resp.json()["data"] == []
    assert resp.json()["total"] == 0


async def test_admin_users_list_hides_credential_fields(client, user_store):
    seed_user(user_store, uid="u-sec-1", mpinHash="$2b$12$secrethashvalue")
    resp = await client.get("/v1/admin/users", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    row = next(u for u in resp.json()["data"] if u["id"] == "u-sec-1")
    for secret in ("mpinHash", "passwordHash", "otpHash", "otp", "sessionToken"):
        assert secret not in row
    assert row["name"] == "Ram Patil"


async def test_admin_users_directory_contract_preserved(client, user_store):
    _seed_directory(user_store)
    resp = await client.get("/v1/admin/users", params={"pageSize": 2, "page": 1}, headers=ADMIN_HEADERS)
    body = resp.json()
    for key in ("users", "data", "page", "pageSize", "limit", "total", "totalPages"):
        assert key in body
    assert body["pageSize"] == 2
    assert body["total"] == 3
    assert body["totalPages"] == 2
    assert len(body["data"]) == 2

    resp = await client.get("/v1/admin/users", params={"q": "chirag"}, headers=ADMIN_HEADERS)
    assert [u["id"] for u in resp.json()["data"]] == ["u-gj-1"]

    resp = await client.get("/v1/admin/users", params={"role": "farmer"}, headers=ADMIN_HEADERS)
    assert resp.json()["total"] == 3

    resp = await client.get("/v1/admin/users", params={"kyc_status": "verified"}, headers=ADMIN_HEADERS)
    assert resp.json()["total"] == 3

    resp = await client.get("/v1/admin/users", params={"order": "asc"}, headers=ADMIN_HEADERS)
    assert resp.status_code == 200


async def test_admin_users_requires_admin(client, user_store):
    resp = await client.get("/v1/admin/users", headers=PLAIN_HEADERS)
    assert resp.status_code == 403
    resp = await client.get("/v1/admin/users")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# D14-a — GET /v1/admin/nurseries
# ---------------------------------------------------------------------------

async def test_admin_nurseries_bare_list_sorted(client, user_store):
    user_store["nurseries/nur-old"] = {
        "id": "nur-old", "nurseryName": "Old Nursery", "status": "verified",
        "verified": True, "createdAt": "2026-01-01T00:00:00+00:00",
    }
    user_store["nurseries/nur-new"] = {
        "id": "nur-new", "nurseryName": "New Nursery", "status": "pending",
        "verified": False, "createdAt": "2026-11-01T00:00:00+00:00",
    }
    resp = await client.get("/v1/admin/nurseries", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    # canonical contract: bare array (website admin panel + roleplay tests)
    assert isinstance(body, list)
    assert [n["id"] for n in body] == ["nur-new", "nur-old"]
    row = body[0]
    for field in ("id", "nurseryName", "status", "verified"):
        assert field in row


async def test_admin_nurseries_empty_state(client, user_store):
    resp = await client.get("/v1/admin/nurseries", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    assert resp.json() == []


async def test_admin_nurseries_requires_admin(client, user_store):
    resp = await client.get("/v1/admin/nurseries", headers=PLAIN_HEADERS)
    assert resp.status_code == 403
    resp = await client.get("/v1/admin/nurseries")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# D14-c — GET /v1/admin/land/listings
# ---------------------------------------------------------------------------

def _seed_listings(user_store):
    user_store["land_listings/ll-open"] = {
        "id": "ll-open", "landlordId": "u-ll-1", "village": "Pimpri",
        "district": "Pune", "state": "Maharashtra", "status": "open",
        "areaAcres": 2.5, "expectedRentRupees": 30000,
        "createdAt": "2026-10-01T00:00:00+00:00",
    }
    user_store["land_listings/ll-leased"] = {
        "id": "ll-leased", "landlordId": "u-ll-2", "village": "Wakad",
        "district": "Pune", "state": "Maharashtra", "status": "leased",
        "areaAcres": 4.0, "expectedRentRupees": 55000,
        "createdAt": "2026-11-01T00:00:00+00:00",
    }


async def test_admin_land_listings_status_and_region_filters(client, user_store):
    _seed_listings(user_store)
    resp = await client.get("/v1/admin/land/listings", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    # newest first
    assert [r["id"] for r in body["data"]] == ["ll-leased", "ll-open"]
    row = body["data"][0]
    for field in ("id", "landlordId", "village", "district", "status", "areaAcres"):
        assert field in row

    resp = await client.get("/v1/admin/land/listings", params={"status": "open"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["ll-open"]

    resp = await client.get("/v1/admin/land/listings", params={"region": "wakad"}, headers=ADMIN_HEADERS)
    assert [r["id"] for r in resp.json()["data"]] == ["ll-leased"]

    resp = await client.get("/v1/admin/land/listings", params={"status": "rejected"}, headers=ADMIN_HEADERS)
    assert resp.json()["data"] == []
    assert resp.json()["total"] == 0


async def test_admin_land_listings_requires_admin(client, user_store):
    resp = await client.get("/v1/admin/land/listings", headers=PLAIN_HEADERS)
    assert resp.status_code == 403
    resp = await client.get("/v1/admin/land/listings")
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Global guard — no method/path pair may be registered twice (D13/D14 class)
# ---------------------------------------------------------------------------

def test_no_duplicate_route_registrations():
    """D13/D14 regression guard: no method/path pair may be served by two
    DIFFERENT endpoint functions (first-registered wins, so the loser is
    unreachable dead code). A few test modules re-include an already-mounted
    router into the shared app at import time (e.g. test_product_alerts);
    those re-registrations point at the SAME function and are benign, so only
    cross-function conflicts fail."""
    from app.main import app

    seen = {}

    def walk(routes, prefix=""):
        for r in routes:
            if type(r).__name__ == "_IncludedRouter":
                walk(r.original_router.routes, prefix + (getattr(r.include_context, "prefix", "") or ""))
            elif hasattr(r, "routes") and not hasattr(r, "methods"):
                walk(r.routes, prefix + getattr(r, "prefix", ""))
            elif hasattr(r, "methods"):
                for method in r.methods:
                    key = (method, prefix + r.path)
                    seen.setdefault(key, []).append(r.endpoint)

    walk(app.routes)
    conflicts = {
        key: [f"{f.__module__}.{f.__name__}" for f in funcs]
        for key, funcs in seen.items()
        if len({id(f) for f in funcs}) > 1
    }
    assert conflicts == {}, f"shadowed route registrations: {conflicts}"
