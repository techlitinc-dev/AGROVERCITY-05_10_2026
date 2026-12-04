"""Load re-post idempotency — POST /v1/transport/loads honours Idempotency-Key.

A client retry after a timeout or lost response must not create a second
load: same key + same payload replays the original load, same key + a
materially different payload is a 409 conflict, and a fresh key (or no key)
creates a new load as before.
"""
import asyncio

from tests.test_transport import _token
from tests.test_users import _auth

LOAD_BODY = {
    "pickupLocation": "Pimpalgaon",
    "dropLocation": "Nashik APMC",
    "crop": "Onion",
    "quantityQuintals": 20,
    "packaging": "Gunny Bags",
    "perishable": False,
    "preferredVehicleType": "Tractor Trolley",
    "pickupDate": "2027-11-05",
    "targetFare": 2500,
    "termsAccepted": True,
}


def _load_docs(user_store):
    return [k for k in user_store if k.startswith("transport_loads/")]


async def test_same_key_replays_original_load(client, user_store):
    token = await _token(client)
    headers = {**_auth(token), "Idempotency-Key": "load-retry-1"}
    first = await client.post("/v1/transport/loads", json=LOAD_BODY, headers=headers)
    assert first.status_code == 201
    retry = await client.post("/v1/transport/loads", json=LOAD_BODY, headers=headers)
    assert retry.status_code == 201
    assert retry.json()["id"] == first.json()["id"]
    assert retry.json()["createdAt"] == first.json()["createdAt"]
    assert len(_load_docs(user_store)) == 1


async def test_same_key_different_payload_conflicts(client, user_store):
    token = await _token(client)
    headers = {**_auth(token), "Idempotency-Key": "load-conflict-1"}
    first = await client.post("/v1/transport/loads", json=LOAD_BODY, headers=headers)
    assert first.status_code == 201
    changed = {**LOAD_BODY, "quantityQuintals": 35, "dropLocation": "Pune APMC"}
    resp = await client.post("/v1/transport/loads", json=changed, headers=headers)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert len(_load_docs(user_store)) == 1


async def test_new_key_creates_a_separate_load(client, user_store):
    token = await _token(client)
    first = await client.post(
        "/v1/transport/loads", json=LOAD_BODY,
        headers={**_auth(token), "Idempotency-Key": "load-key-a"},
    )
    second = await client.post(
        "/v1/transport/loads", json=LOAD_BODY,
        headers={**_auth(token), "Idempotency-Key": "load-key-b"},
    )
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert len(_load_docs(user_store)) == 2


async def test_without_key_each_post_is_a_new_load(client, user_store):
    token = await _token(client)
    first = await client.post("/v1/transport/loads", json=LOAD_BODY, headers=_auth(token))
    second = await client.post("/v1/transport/loads", json=LOAD_BODY, headers=_auth(token))
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert len(_load_docs(user_store)) == 2


async def test_concurrent_same_key_creates_one_load(client, user_store):
    token = await _token(client)
    headers = {**_auth(token), "Idempotency-Key": "load-concurrent-1"}
    first, second = await asyncio.gather(
        client.post("/v1/transport/loads", json=LOAD_BODY, headers=headers),
        client.post("/v1/transport/loads", json=LOAD_BODY, headers=headers),
    )
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len(_load_docs(user_store)) == 1


async def test_same_key_is_scoped_per_user(client, user_store):
    from tests.test_transport import _other_transporter_token

    token_a = await _token(client)
    token_b = _other_transporter_token(user_store)
    first = await client.post(
        "/v1/transport/loads", json=LOAD_BODY,
        headers={**_auth(token_a), "Idempotency-Key": "shared-key"},
    )
    second = await client.post(
        "/v1/transport/loads", json=LOAD_BODY,
        headers={**_auth(token_b), "Idempotency-Key": "shared-key"},
    )
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    assert len(_load_docs(user_store)) == 2
