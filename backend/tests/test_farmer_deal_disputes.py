"""P1-11 read side: GET /v1/farmer/deals/{id}/disputes — the farmer's dispute
list on a phone-matched deal, same shape as the historic broker-side list."""
from tests.test_diary import auth, seed_user

DEAL_ID = "deal_d1"
FARMER_PHONE = "+919876500006"


def _seed_deal(user_store, deal_id=DEAL_ID, status="negotiating"):
    user_store[f"broker_deals/{deal_id}"] = {
        "id": deal_id,
        "brokerId": "uid-b1",
        "brokerName": "Vikram Deshmukh",
        "sellerName": "Ram Patil",
        "sellerPhone": FARMER_PHONE,
        "commodity": "Onion",
        "quantityQuintals": 50,
        "agreedRate": 2200,
        "status": status,
        "createdAt": "2026-10-01T00:00:00+00:00",
        "updatedAt": "2026-10-01T00:00:00+00:00",
    }


async def _own_deal(client, user_store):
    farmer_token = seed_user(
        user_store, uid="uid-f1", active_profile="farmer", name="Ram Patil", phone=FARMER_PHONE
    )
    _seed_deal(user_store)
    return farmer_token


async def test_farmer_lists_own_disputes_newest_first(client, user_store):
    farmer_token = await _own_deal(client, user_store)
    user_store[f"broker_deals/{DEAL_ID}"]["status"] = "accepted"

    opened = await client.post(
        f"/v1/farmer/deals/{DEAL_ID}/disputes",
        json={"category": "payment", "reason": "buyer short-paid by ₹4,000"},
        headers=auth(farmer_token),
    )
    assert opened.status_code == 201
    user_store["deal_disputes/dsp_old"] = {
        "id": "dsp_old",
        "dealId": DEAL_ID,
        "category": "quality",
        "status": "resolved",
        "createdAt": "2026-10-01T00:00:00+00:00",
    }

    resp = await client.get(
        f"/v1/farmer/deals/{DEAL_ID}/disputes", headers=auth(farmer_token)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert [d["id"] for d in body["data"]] == [opened.json()["id"], "dsp_old"]
    assert body["data"][0]["dealId"] == DEAL_ID


async def test_farmer_disputes_404_when_phone_does_not_match(client, user_store):
    await _own_deal(client, user_store)
    other = seed_user(
        user_store, uid="uid-x", active_profile="farmer", phone="+917777777777"
    )
    resp = await client.get(
        f"/v1/farmer/deals/{DEAL_ID}/disputes", headers=auth(other)
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "DEAL_NOT_FOUND"


async def test_farmer_disputes_404_for_missing_deal(client, user_store):
    farmer_token = await _own_deal(client, user_store)
    resp = await client.get("/v1/farmer/deals/deal_nope/disputes", headers=auth(farmer_token))
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "DEAL_NOT_FOUND"
