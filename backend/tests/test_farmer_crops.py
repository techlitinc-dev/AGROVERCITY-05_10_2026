import pytest

from app.routers import farmer_crops as farmer_crops_module
from tests.test_diary import auth, seed_user


class _FakeSnapshot:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = data

    def to_dict(self):
        return dict(self._data)


class _FakeQuery:
    """Minimal stand-in for collection().where().limit().stream() — Batch 4."""

    def __init__(self, store, collection, filters=(), limit_n=None):
        self._store = store
        self._collection = collection
        self._filters = tuple(filters)
        self._limit = limit_n

    def where(self, filter=None, **kwargs):
        f = filter
        field = getattr(f, "field_path", None)
        value = getattr(f, "value", None)
        return _FakeQuery(self._store, self._collection, self._filters + ((field, value),), self._limit)

    def limit(self, n):
        return _FakeQuery(self._store, self._collection, self._filters, n)

    async def stream(self):
        prefix = f"{self._collection}/"
        out = []
        for key, doc in self._store.items():
            if not key.startswith(prefix) or "/" in key[len(prefix):]:
                continue
            if all(doc.get(f) == v for f, v in self._filters):
                out.append(_FakeSnapshot(key[len(prefix):], doc))
        if self._limit is not None:
            out = out[: self._limit]
        for snap in out:
            yield snap


class _FakeDb:
    def __init__(self, store):
        self._store = store

    def collection(self, name):
        return _FakeQuery(self._store, name)


@pytest.fixture(autouse=True)
def _fake_firestore_db(monkeypatch, user_store):
    # Batch 4: GET /farmer/crops queries Firestore directly via get_db(),
    # bypassing the conftest helper fakes — bind it to the same in-memory
    # store so these tests are hermetic and event-loop independent.
    monkeypatch.setattr(farmer_crops_module, "get_db", lambda: _FakeDb(user_store))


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
