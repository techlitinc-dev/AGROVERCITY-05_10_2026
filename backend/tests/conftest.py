import os

# Tests must stay hermetic: force the deterministic AI shim regardless of what
# AI_PROVIDER the local .env points at (pydantic-settings gives real env vars
# priority over the .env file). Must be set before any app import below.
os.environ["AI_PROVIDER"] = "shim"
# Sampling of write-only ai_decisions logs (1-in-N successful generate/image
# calls) is a production volume control; tests pin it to 1 so the logging
# contract stays deterministic.
os.environ["AI_LOG_SUCCESS_SAMPLE_RATE"] = "1"

import importlib
import copy
import pkgutil

import fakeredis.aioredis
import firebase_admin.auth as firebase_auth
import httpx
import pytest

import app.core as core_pkg
import app.data as data_pkg
import app.routers as routers_pkg
import app.services as services_pkg
from app.main import app


def _discover_db_modules():
    """Modules that hold direct references to Firestore helpers.

    WS-06: auto-discovery replaces the manual monkeypatch lists so adding a new
    router/service module needs zero conftest edits.
    """
    modules = []
    for package in (routers_pkg, services_pkg, data_pkg, core_pkg):
        for found in pkgutil.walk_packages(package.__path__, prefix=f"{package.__name__}."):
            try:
                modules.append(importlib.import_module(found.name))
            except Exception:
                continue
    return modules


_DB_MODULES = _discover_db_modules()

# Vehicle rate card for the fake store — mirrors scripts/seed_vehicle_catalog.py
# (the catalog lives in Firestore, not code, so tests need it seeded).
VEHICLE_CATALOG_SEED = [
    {"id": "vcat_tata_ace", "type": "Tata Ace", "baseFare": 500, "perKmRate": 35, "capacityTonnes": 0.75, "extended": False, "sortOrder": 1, "active": True},
    {"id": "vcat_bolero_maxi", "type": "Bolero Maxi", "baseFare": 800, "perKmRate": 45, "capacityTonnes": 1.5, "extended": False, "sortOrder": 2, "active": True},
    {"id": "vcat_tractor_trolley", "type": "Tractor Trolley", "baseFare": 1000, "perKmRate": 30, "capacityTonnes": 3.0, "extended": False, "sortOrder": 3, "active": True},
    {"id": "vcat_eicher_6_wheeler", "type": "Eicher 6-Wheeler", "baseFare": 1800, "perKmRate": 55, "capacityTonnes": 6.0, "extended": True, "sortOrder": 4, "active": True},
    {"id": "vcat_reefer_cold_van", "type": "Reefer Cold Van", "baseFare": 2200, "perKmRate": 65, "capacityTonnes": 3.5, "extended": True, "sortOrder": 5, "active": True},
    {"id": "vcat_10_wheeler_truck", "type": "10-Wheeler Truck", "baseFare": 3500, "perKmRate": 75, "capacityTonnes": 16.0, "extended": True, "sortOrder": 6, "active": True},
]


@pytest.fixture
def user_store():
    store = {}
    for vt in VEHICLE_CATALOG_SEED:
        store[f"vehicle_catalog/{vt['id']}"] = dict(vt)
    return store


@pytest.fixture
def fake_redis():
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture
async def client(monkeypatch, user_store, fake_redis):
    def _key(collection, doc_id):
        return f"{collection}/{doc_id}"

    async def fake_get_doc(collection, doc_id):
        return user_store.get(_key(collection, doc_id))

    async def fake_set_doc(collection, doc_id, data):
        doc = dict(data)
        # Test default: identity-verified unless a test seeds an explicit
        # kycStatus (e.g. "pending"/"unverified") on the user doc. Keeps the
        # marketplace KYC gates passing for the ~200 tests that create users
        # through the real registration endpoint.
        if collection == "users" and "kycStatus" not in doc:
            doc["kycStatus"] = "verified"
        user_store[_key(collection, doc_id)] = doc

    async def fake_query(collection, filters=None, limit=100):
        if filters is None:
            filters = []
        prefix = f"{collection}/"
        out = []
        for key, doc in user_store.items():
            if not key.startswith(prefix) or "/" in key[len(prefix):]:
                continue
            if all(doc.get(field) == value for field, op, value in filters if op == "=="):
                out.append(doc)
        return out[:limit]

    async def fake_query_cursor(
        collection, filters=None, order_field="createdAt", descending=True, cursor_value=None, limit=20
    ):
        if filters is None:
            filters = []
        prefix = f"{collection}/"
        out = []
        for key, doc in user_store.items():
            if not key.startswith(prefix) or "/" in key[len(prefix):]:
                continue
            if all(doc.get(field) == value for field, op, value in filters if op == "=="):
                out.append(doc)
        out.sort(key=lambda d: d.get(order_field) or "", reverse=descending)
        if cursor_value is not None:
            if descending:
                out = [d for d in out if (d.get(order_field) or "") < cursor_value]
            else:
                out = [d for d in out if (d.get(order_field) or "") > cursor_value]
        return out[:limit]

    async def fake_query_with_ids(collection, filters=None, limit=100):
        rows = await fake_query(collection, filters, limit)
        prefix = f"{collection}/"
        out = []
        for key, doc in user_store.items():
            if not key.startswith(prefix) or "/" in key[len(prefix):]:
                continue
            if filters and not all(doc.get(field) == value for field, op, value in filters if op == "=="):
                continue
            row = dict(doc)
            if not row.get("id"):
                row["id"] = key[len(prefix):]
            out.append(row)
        return out[:limit]

    async def fake_delete_doc(collection, doc_id):
        user_store.pop(_key(collection, doc_id), None)

    async def fake_count(collection, filters=None):
        return len(await fake_query(collection, filters, limit=100000))

    async def fake_latest(collection, order_field="createdAt", limit=10, *, ascending=False, offset=0):
        docs = await fake_query(collection, [], limit=100000)
        docs.sort(key=lambda d: d.get(order_field) or "", reverse=not ascending)
        return docs[offset : offset + limit]

    def fake_verify_id_token(id_token, check_revoked=False):
        if id_token == "admin-token":
            return {"uid": "uid-admin-test", "phone_number": "+919800000000", "admin": True, "role": "superadmin"}
        if id_token == "plain-token":
            return {"uid": "uid-plain", "phone_number": "+919800000001"}
        return {"uid": "uid-1", "phone_number": "+919812345678"}

    async def fake_run_transaction(fn):
        """Serializable in-memory stand-in for app.core.db.run_transaction.

        Models Firestore's optimistic commit protocol rather than merely
        serializing calls: reads are snapshotted, writes are buffered, and at
        commit time every read document is re-compared against the store. If
        ANY of them changed since it was read (e.g. another task — an
        "independent process" — paused the client mid-transaction), the
        callback is re-run against the new state instead of committing.
        Application exceptions from fn propagate with nothing written.
        """
        attempts = 0
        while attempts < 5:
            attempts += 1
            snapshots: dict = {}
            writes: list = []

            class _Ops:
                async def get(self, collection, doc_id):
                    doc = user_store.get(f"{collection}/{doc_id}")
                    snap = copy.deepcopy(doc) if doc is not None else None
                    snapshots[(collection, doc_id)] = snap
                    return copy.deepcopy(snap) if snap is not None else None

                async def set(self, collection, doc_id, data):
                    writes.append((collection, doc_id, dict(data)))

            result = await fn(_Ops())
            conflict = any(
                user_store.get(f"{collection}/{doc_id}") != snap
                for (collection, doc_id), snap in snapshots.items()
            )
            if conflict:
                continue
            for collection, doc_id, data in writes:
                doc = dict(data)
                if collection == "users" and "kycStatus" not in doc:
                    doc["kycStatus"] = "verified"
                user_store[f"{collection}/{doc_id}"] = doc
            return result
        raise RuntimeError("transaction aborted: contention retries exhausted")

    for mod in _DB_MODULES:
        for name, fake in (
            ("get_doc", fake_get_doc),
            ("set_doc", fake_set_doc),
            ("query", fake_query),
            ("query_with_ids", fake_query_with_ids),
            ("query_cursor", fake_query_cursor),
            ("delete_doc", fake_delete_doc),
            ("db_query", fake_query),
            ("count", fake_count),
            ("latest", fake_latest),
            ("run_transaction", fake_run_transaction),
        ):
            if hasattr(mod, name):
                monkeypatch.setattr(mod, name, fake)

    async def fake_get_redis():
        return fake_redis

    import app.core.cache as cache_module

    monkeypatch.setattr(cache_module, "_redis", None)
    for mod in _DB_MODULES:
        if hasattr(mod, "get_redis"):
            monkeypatch.setattr(mod, "get_redis", fake_get_redis)
    monkeypatch.setattr(firebase_auth, "verify_id_token", fake_verify_id_token)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
