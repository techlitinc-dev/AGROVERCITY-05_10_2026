"""D5 — seller coupons usable at checkout, correctly scoped.

Seller coupons live in `seller_coupons` (the store the AMS module writes);
validate + place-order now resolve them via coupons.resolve_coupon_for_cart,
enforce single-seller scope, expiry / not-yet-valid / usage limits, exact
discount math, and usedCount write-back. Platform coupons keep precedence.
"""
from datetime import datetime, timedelta, timezone

import pytest

from tests.test_orders import _place
from tests.test_users import _auth, _register

NOW = datetime.now(timezone.utc)


def _prod(pid, seller, price):
    return {
        "id": pid,
        "title": f"Product {pid}",
        "category": "Seeds",
        "brand": "QA",
        "rating": 4.0,
        "reviewsCount": 1,
        "dealerName": "QA Shop",
        "mrp": price + 100,
        "discountedPrice": price,
        "stock": 50,
        "unit": "pack",
        "sellerId": seller,
        "batchNo": f"B-{pid}",
    }


def _seller_coupon(cid, code, seller, **overrides):
    doc = {
        "id": cid,
        "sellerUid": seller,
        "code": code,
        "discountPaisa": 0,
        "percentOff": 10,
        "validFrom": None,
        "validUntil": (NOW + timedelta(days=30)).isoformat(),
        "maxUses": 5,
        "usedCount": 0,
        "createdAt": NOW.isoformat(),
    }
    doc.update(overrides)
    return doc


@pytest.fixture
def seeded_seller_coupons(user_store):
    user_store["products/prod-s1"] = _prod("prod-s1", "seller-1", 400)
    user_store["products/prod-s2"] = _prod("prod-s2", "seller-2", 300)
    user_store["seller_coupons/cpn_a"] = _seller_coupon("cpn_a", "SELLER10", "seller-1")
    user_store["seller_coupons/cpn_flat"] = _seller_coupon(
        "cpn_flat", "SELLERFLAT", "seller-1", percentOff=0, discountPaisa=5000
    )
    user_store["seller_coupons/cpn_exp"] = _seller_coupon(
        "cpn_exp", "SELLEROLD", "seller-1", validUntil=(NOW - timedelta(days=1)).isoformat()
    )
    user_store["seller_coupons/cpn_maxed"] = _seller_coupon(
        "cpn_maxed", "SELLERGONE", "seller-1", maxUses=1, usedCount=1
    )
    user_store["seller_coupons/cpn_future"] = _seller_coupon(
        "cpn_future", "SELLERLATER", "seller-1", validFrom=(NOW + timedelta(days=5)).isoformat()
    )
    return user_store


async def _token(client):
    resp = await _register(client)
    return resp.json()["accessToken"]


def _body(pid, qty, **overrides):
    return {"items": [{"productId": pid, "quantity": qty}]}


async def test_validate_seller_coupon(client, seeded_seller_coupons):
    token = await _token(client)
    res = await client.post(
        "/v1/coupons/validate", json={"code": "SELLER10", "cartTotal": 800}, headers=_auth(token)
    )
    assert res.status_code == 200
    body = res.json()
    assert body["valid"] is True
    assert body["discount"] == 80
    assert body["finalTotal"] == 720


async def test_order_with_seller_coupon_correct_totals(client, seeded_seller_coupons, user_store):
    token = await _token(client)
    res = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 2}],
        couponCode="SELLER10", idempotencyKey="d5-order-1",
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 800
    assert body["discount"] == 80
    assert body["finalTotal"] == 720
    order = (await client.get(f"/v1/orders/{body['orderId']}", headers=_auth(token))).json()
    assert order["couponCode"] == "SELLER10"
    assert order["couponSellerUid"] == "seller-1"
    assert order["finalTotal"] == 720
    assert user_store["seller_coupons/cpn_a"]["usedCount"] == 1


async def test_flat_seller_coupon_exact_paisa(client, seeded_seller_coupons):
    token = await _token(client)
    res = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 1}],
        couponCode="SELLERFLAT", idempotencyKey="d5-order-flat",
    )
    assert res.status_code == 200
    assert res.json()["discount"] == 50
    assert res.json()["finalTotal"] == 350


async def test_cross_seller_coupon_rejected(client, seeded_seller_coupons):
    token = await _token(client)
    res = await _place(
        client, token, items=[{"productId": "prod-s2", "quantity": 1}],
        couponCode="SELLER10", idempotencyKey="d5-cross",
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "COUPON_INVALID"
    assert "own shop" in res.json()["error"]["message"]


async def test_multi_seller_cart_rejects_seller_coupon(client, seeded_seller_coupons):
    token = await _token(client)
    res = await _place(
        client, token,
        items=[{"productId": "prod-s1", "quantity": 1}, {"productId": "prod-s2", "quantity": 1}],
        couponCode="SELLER10", idempotencyKey="d5-multi",
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "COUPON_INVALID"


async def test_expired_exhausted_and_future_seller_coupons_rejected(client, seeded_seller_coupons):
    token = await _token(client)
    for code, fragment in (
        ("SELLEROLD", "expired"),
        ("SELLERGONE", "usage limit"),
        ("SELLERLATER", "not valid yet"),
    ):
        res = await _place(
            client, token, items=[{"productId": "prod-s1", "quantity": 1}],
            couponCode=code, idempotencyKey=f"d5-{code}",
        )
        assert res.status_code == 400, code
        assert fragment in res.json()["error"]["message"], code


async def test_platform_coupon_keeps_precedence(client, seeded_seller_coupons, user_store):
    # Same code exists as a platform coupon (minOrder 500) and a seller coupon.
    user_store["coupons/SELLER10"] = {
        "code": "SELLER10", "type": "percentage", "value": 5, "minOrder": 500,
        "maxDiscount": None, "validUntil": (NOW + timedelta(days=30)).isoformat(),
        "usageLimit": 10, "usedCount": 0, "active": True, "description": "platform",
    }
    token = await _token(client)
    low = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 1}],
        couponCode="SELLER10", idempotencyKey="d5-prec-low",
    )
    # platform rule (minOrder 500) fires → proves the platform doc was used
    assert low.status_code == 400
    assert "minimum order" in low.json()["error"]["message"]
    ok = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 2}],
        couponCode="SELLER10", idempotencyKey="d5-prec-ok",
    )
    assert ok.status_code == 200
    assert ok.json()["discount"] == 40  # 5% platform, not 10% seller


async def test_unknown_coupon_still_400(client, seeded_seller_coupons):
    token = await _token(client)
    res = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 1}],
        couponCode="NOSUCH", idempotencyKey="d5-unknown",
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "COUPON_INVALID"


async def test_idempotent_replay_does_not_double_count(client, seeded_seller_coupons, user_store):
    token = await _token(client)
    r1 = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 2}],
        couponCode="SELLER10", idempotencyKey="d5-replay",
    )
    r2 = await _place(
        client, token, items=[{"productId": "prod-s1", "quantity": 2}],
        couponCode="SELLER10", idempotencyKey="d5-replay",
    )
    assert r1.json() == r2.json()
    assert user_store["seller_coupons/cpn_a"]["usedCount"] == 1
