"""R-1 — transactional milk pause enforcement.

Proves the Firestore-transaction design: the client-status read and the
delivery write commit atomically (optimistic read-check-retry), so a pause
committed by ANY process after the transaction's read aborts the commit and
the re-run refuses the delivery. The conftest fake models the same protocol
(snapshotted reads, buffered writes, commit-time comparison, retry) rather
than merely serializing calls.

Injection pattern: tests wrap the module's `run_transaction` (already the
conftest fake) so a competing write lands AFTER the callback's reads but
BEFORE the commit check — exactly the multi-process race window.
"""
import asyncio

import pytest

import app.routers.milk_vendor as mvr
from tests.test_diary import auth
from tests.test_milk_pause_enforcement import DAY, _deliver, _pause, _resume
from tests.test_milk_vendor import make_client, seed_vendor, setup_vendor


def _delivery_docs(user_store):
    return {k: v for k, v in user_store.items() if k.startswith("milk_deliveries/")}


def _inject_between_read_and_commit(monkeypatch, side_effect):
    """Wrap milk_vendor.run_transaction so `side_effect(attempt)` runs after
    the transaction callback's reads but before the commit check. Returns a
    counter dict with the number of callback executions."""
    real_run_transaction = mvr.run_transaction
    counter = {"fn_runs": 0, "attempt": 0}

    async def wrapper(fn):
        async def wrapped(ops):
            counter["fn_runs"] += 1
            result = await fn(ops)
            counter["attempt"] += 1
            side_effect(counter["attempt"])
            return result

        return await real_run_transaction(wrapped)

    monkeypatch.setattr(mvr, "run_transaction", wrapper)
    return counter


async def test_pause_committed_before_delivery_commit_rejects(client, user_store, monkeypatch):
    """A pause committed by another process between the transaction's read
    and its commit must abort the commit; the re-run refuses the delivery."""
    token = seed_vendor(user_store, "mv-r1a")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    client_key = f"milk_clients/{created['id']}"

    counter = _inject_between_read_and_commit(
        monkeypatch, lambda attempt: user_store[client_key].update({"status": "paused"})
    )
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    assert _delivery_docs(user_store) == {}
    # the optimistic protocol re-ran the callback against the new state —
    # this was not a stale-read pass.
    assert counter["fn_runs"] >= 2


async def test_delivery_committed_first_survives_later_pause(client, user_store):
    """Documented ordering: if the delivery transaction commits first, the
    delivery stands; the later pause blocks only subsequent deliveries."""
    token = seed_vendor(user_store, "mv-r1b")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    assert (await _deliver(client, token, created["id"])).status_code == 201
    await _pause(client, token, created["id"])
    assert len(_delivery_docs(user_store)) == 1
    res = await _deliver(client, token, created["id"], extra=True)
    assert res.status_code == 409
    assert len(_delivery_docs(user_store)) == 1


async def test_independent_pause_request_mid_transaction_rejects(client, user_store, monkeypatch):
    """The competing write is a full, independent API request (its own auth
    and handler context) — the multi-process shape, not a store poke."""
    token = seed_vendor(user_store, "mv-r1c")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    real_run_transaction = mvr.run_transaction
    state = {"done": False, "fn_runs": 0}

    async def wrapper(fn):
        async def wrapped(ops):
            state["fn_runs"] += 1
            result = await fn(ops)
            if not state["done"]:
                state["done"] = True
                pause_res = await client.post(
                    f"/v1/milk-vendor/clients/{created['id']}/pause", json={}, headers=auth(token)
                )
                assert pause_res.status_code == 200
            return result

        return await real_run_transaction(wrapped)

    monkeypatch.setattr(mvr, "run_transaction", wrapper)
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    assert _delivery_docs(user_store) == {}
    assert state["fn_runs"] >= 2


async def test_concurrent_creates_produce_at_most_one_delivery(client, user_store):
    token = seed_vendor(user_store, "mv-r1d")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    first, second = await asyncio.gather(
        _deliver(client, token, created["id"]),
        _deliver(client, token, created["id"]),
    )
    codes = sorted([first.status_code, second.status_code])
    assert codes == [201, 409]
    assert len(_delivery_docs(user_store)) == 1


async def test_twin_create_committed_mid_transaction_detected(client, user_store, monkeypatch):
    """A twin create committed by another process between our read of the
    delivery doc and our commit is caught by the in-transaction duplicate
    probe on the deterministic occurrence id."""
    token = seed_vendor(user_store, "mv-r1e")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    def commit_twin(attempt):
        if attempt == 1:
            twin_id = mvr._delivery_doc_id(
                user_store[f"milk_clients/{created['id']}"]["vendorId"],
                created["id"], product["id"], DAY, "morning", False,
            )
            user_store[f"milk_deliveries/{twin_id}"] = {
                "id": twin_id, "clientId": created["id"], "status": "delivered",
                "deliveryDate": DAY, "shift": "morning", "extra": False,
            }

    counter = _inject_between_read_and_commit(monkeypatch, commit_twin)
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "DUPLICATE_DELIVERY"
    assert len(_delivery_docs(user_store)) == 1
    assert counter["fn_runs"] >= 2


async def test_contention_retry_does_not_duplicate_writes(client, user_store, monkeypatch):
    """An unrelated change to the client doc forces one retry; the retry
    commits exactly one delivery."""
    token = seed_vendor(user_store, "mv-r1f")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    client_key = f"milk_clients/{created['id']}"

    counter = _inject_between_read_and_commit(
        monkeypatch,
        lambda attempt: user_store[client_key].update({"updatedAt": f"touch-{attempt}"})
        if attempt == 1
        else None,
    )
    res = await _deliver(client, token, created["id"])
    assert res.status_code == 201
    assert len(_delivery_docs(user_store)) == 1
    assert counter["fn_runs"] == 2


async def test_contention_exhaustion_leaves_no_partial_delivery(client, user_store, monkeypatch):
    """If every commit attempt loses the race, the transaction fails and no
    partial delivery is ever written."""
    token = seed_vendor(user_store, "mv-r1g")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])
    client_key = f"milk_clients/{created['id']}"

    _inject_between_read_and_commit(
        monkeypatch, lambda attempt: user_store[client_key].update({"updatedAt": f"touch-{attempt}"})
    )
    with pytest.raises(RuntimeError, match="contention retries exhausted"):
        await _deliver(client, token, created["id"])
    assert _delivery_docs(user_store) == {}


async def test_mixed_bulk_preserves_per_entry_outcomes(client, user_store):
    """Bulk contract: entries commit per-entry; a paused entry aborts the
    request with 409 but never corrupts or duplicates committed entries."""
    token = seed_vendor(user_store, "mv-r1h")
    product = await setup_vendor(client, token)
    active = await make_client(client, token, product["id"], name="Active Customer")
    paused = await make_client(client, token, product["id"], name="Paused Customer")
    await _pause(client, token, paused["id"])

    payload = {
        "deliveryDate": DAY,
        "entries": [
            {"clientId": active["id"], "status": "delivered"},
            {"clientId": paused["id"], "status": "delivered"},
        ],
    }
    res = await client.post("/v1/milk-vendor/deliveries/bulk", json=payload, headers=auth(token))
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CLIENT_PAUSED"
    docs = _delivery_docs(user_store)
    assert len(docs) == 1
    assert next(iter(docs.values()))["clientId"] == active["id"]

    # Retrying the same bulk (no idempotency key) upserts — still one doc.
    res = await client.post("/v1/milk-vendor/deliveries/bulk", json=payload, headers=auth(token))
    assert res.status_code == 409
    assert len(_delivery_docs(user_store)) == 1

    # A clean bulk for the active client reports accurate counts.
    res = await client.post(
        "/v1/milk-vendor/deliveries/bulk",
        json={"deliveryDate": DAY, "entries": [{"clientId": active["id"], "status": "delivered"}]},
        headers=auth(token),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["results"][0]["duplicate"] is True


async def test_resume_after_rejected_delivery_succeeds(client, user_store):
    token = seed_vendor(user_store, "mv-r1i")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    await _pause(client, token, created["id"])
    assert (await _deliver(client, token, created["id"])).status_code == 409
    assert _delivery_docs(user_store) == {}
    await _resume(client, token, created["id"])
    assert (await _deliver(client, token, created["id"])).status_code == 201
    assert len(_delivery_docs(user_store)) == 1


async def test_markers_and_corrections_stay_exempt(client, user_store):
    """skipped/paused day-register markers and corrections of historical
    entries are deliberately outside pause enforcement."""
    token = seed_vendor(user_store, "mv-r1j")
    product = await setup_vendor(client, token)
    created = await make_client(client, token, product["id"])

    assert (await _deliver(client, token, created["id"])).status_code == 201
    delivery = next(iter(_delivery_docs(user_store).values()))
    await _pause(client, token, created["id"])

    # marker for the paused day stays allowed
    assert (await _deliver(client, token, created["id"], status="skipped", extra=True)).status_code == 201

    # correction of the historical delivered entry still works
    res = await client.patch(
        f"/v1/milk-vendor/deliveries/{delivery['id']}",
        json={"quantityMilliLitres": 750, "correctionReason": "metered again"},
        headers=auth(token),
    )
    assert res.status_code == 200
    corrected = user_store[f"milk_deliveries/{delivery['id']}"]
    assert corrected["quantityMilliLitres"] == 750
    assert corrected["status"] == "delivered"
    assert corrected["corrections"], "correction audit trail must be appended"


async def test_cross_vendor_delivery_still_forbidden(client, user_store):
    token_a = seed_vendor(user_store, "mv-r1k")
    token_b = seed_vendor(user_store, "mv-r1l")
    product = await setup_vendor(client, token_a)
    await setup_vendor(client, token_b)
    created = await make_client(client, token_a, product["id"])

    res = await _deliver(client, token_b, created["id"])
    assert res.status_code == 404
    assert _delivery_docs(user_store) == {}
