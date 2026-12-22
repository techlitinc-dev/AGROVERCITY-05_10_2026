"""Shared trade-flow test helpers — the `directBuyer` persona was removed from
the platform roster (2026-12 backend cleanup), so the buyer side of the
demands/offers/leads/purchases flows is now the finalized **seller (Agri
Vyapari)** persona. This module keeps the helper fixtures those suites import
(`_register_buyer`, `_seed_user`, `_lot`) plus minimal seller-role sanity
tests. The old directBuyer-specific tests went away with the persona.
"""
from app.services.tokens import create_access_token
from tests.test_users import _auth, _register

# SellerRoleProfile fields (app/models/role_profiles.py).
SELLER_PROFILE = {
    "shopName": "Shree Traders",
    "gstNumber": "27AAACS1234A1Z5",
    "businessType": "wholesaler",
}


async def _register_buyer(client, **overrides):
    """Register an activated **seller (vyapari)** buyer account."""
    body = {
        "profiles": ["seller"],
        "primaryProfile": "seller",
        "roleProfiles": {"seller": SELLER_PROFILE},
    }
    body.update(overrides)
    return await _register(client, **body)


def _seed_user(user_store, uid, name, active="farmer", **extra):
    user_store[f"users/{uid}"] = {
        "id": uid,
        "name": name,
        "phone": "+919876543210",
        "state": "Maharashtra",
        "district": "Nashik",
        "village": "Pimplas",
        "linkedProfiles": ["farmer"],
        "primaryProfile": "farmer",
        "activeProfile": active,
        "kycStatus": "verified",
        **extra,
    }
    return create_access_token(uid)


def _purchase(pid, buyer, farmer, farmer_name, crop, qty, price, status, created, **extra):
    doc = {
        "id": pid,
        "buyerId": buyer,
        "buyerName": "Buyer",
        "farmerId": farmer,
        "farmerName": farmer_name,
        "source": {"type": "lot", "refId": "lot_x"},
        "crop": crop,
        "variety": "",
        "quantity": qty,
        "unit": "quintal",
        "agreedPricePerUnit": price,
        "totalAmount": round(price * qty),
        "advancePaid": 0,
        "status": status,
        "pickup": None,
        "payments": [],
        "qc": None,
        "finalAmount": None,
        "invoice": None,
        "events": [],
        "rating": {"buyerToFarmer": None, "farmerToBuyer": None},
        "createdAt": created,
        "updatedAt": created,
    }
    doc.update(extra)
    return doc


def _lot(lot_id, farmer_id, crop, created):
    return {
        "id": lot_id,
        "farmerId": farmer_id,
        "crop": crop,
        "quantityQuintals": 10,
        "expectedRate": 2000,
        "harvestDate": "2026-09-10",
        "photos": [],
        "location": {"lat": 20.0, "lng": 73.8},
        "status": "open",
        "createdAt": created,
    }


# ---- role registration (seller = the finalized buyer persona) ----


async def test_seller_is_valid_profile(client):
    resp = await _register_buyer(client)
    assert resp.status_code == 200
    user = resp.json()["user"]
    assert user["linkedProfiles"] == ["seller"]
    assert user["activeProfile"] == "seller"


async def test_seller_role_profile_doc_created(client, user_store):
    await _register_buyer(client)
    doc = user_store.get("users/uid-1/role_profiles/seller")
    assert doc is not None
    assert doc["shopName"] == "Shree Traders"
    assert doc["gstNumber"] == "27AAACS1234A1Z5"
    assert doc["businessType"] == "wholesaler"


async def test_direct_buyer_profile_rejected(client):
    """The removed directBuyer persona can no longer be registered."""
    resp = await _register(
        client,
        profiles=["directBuyer"],
        primaryProfile="directBuyer",
        roleProfiles={"directBuyer": {"companyName": "X", "buyerType": "wholesaler"}},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "INVALID_PROFILE_TYPE"
