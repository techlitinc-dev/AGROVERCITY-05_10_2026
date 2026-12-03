from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.core.db import get_doc, query
from app.core.deps import current_user_id
from app.models.emarket import CouponValidateRequest
from app.services.users import get_user

router = APIRouter(prefix="/coupons", tags=["coupons"])


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


async def _any_user(uid: str = Depends(current_user_id)) -> str:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    return uid


def _is_expired(coupon: dict) -> bool:
    valid_until = coupon.get("validUntil")
    if not valid_until:
        return False
    return valid_until < datetime.now(timezone.utc).isoformat()


def _is_exhausted(coupon: dict) -> bool:
    usage_limit = coupon.get("usageLimit")
    return usage_limit is not None and coupon.get("usedCount", 0) >= usage_limit


def _not_yet_valid(coupon: dict) -> bool:
    valid_from = coupon.get("validFrom")
    if not valid_from:
        return False
    return valid_from > datetime.now(timezone.utc).isoformat()


SELLER_COUPONS = "seller_coupons"


def _normalize_seller_coupon(sc: dict) -> dict:
    """Map a seller coupon (Agri Market Seller module, `seller_coupons`) onto
    the platform coupon shape so reject-reason and discount math stay single-
    sourced. `sellerCouponId` marks the origin doc for usage write-back."""
    percent = sc.get("percentOff") or 0
    flat_paisa = sc.get("discountPaisa") or 0
    return {
        "code": sc.get("code"),
        "type": "percentage" if percent > 0 else "flat",
        "value": percent if percent > 0 else round(flat_paisa / 100, 2),
        "minOrder": sc.get("minOrder", 0),
        "maxDiscount": None,
        "validFrom": sc.get("validFrom"),
        "validUntil": sc.get("validUntil"),
        "usageLimit": sc.get("maxUses"),
        "usedCount": sc.get("usedCount", 0),
        "active": sc.get("active", True),
        "sellerUid": sc.get("sellerUid"),
        "sellerCouponId": sc.get("id"),
        "description": sc.get("description") or "Seller coupon",
    }


async def resolve_coupon_for_cart(code: str, item_sellers: set | None = None):
    """Canonical coupon resolution (D5). Platform `coupons` win; otherwise the
    code is looked up in `seller_coupons` — the store the Agri Market Seller
    module writes — and normalized. When `item_sellers` (the distinct sellerIds
    of the cart's products) is provided, a seller coupon only resolves if it
    belongs to the single seller of every cart item, so one seller's coupon can
    never discount another seller's order. Returns (coupon|None, error|None)."""
    platform = await get_doc("coupons", code)
    if platform is not None:
        return platform, None
    candidates = await query(SELLER_COUPONS, [("code", "==", code)], limit=50)
    if not candidates:
        return None, None
    if item_sellers is not None:
        scoped = [
            c for c in candidates
            if len(item_sellers) == 1 and c.get("sellerUid") in item_sellers
        ]
        if not scoped:
            return None, "coupon is only valid for items from its own shop"
        candidates = scoped
    return _normalize_seller_coupon(candidates[0]), None


def coupon_reject_reason(coupon: dict, cart_total: int) -> str | None:
    if not coupon.get("active", False):
        return "coupon is not active"
    if _not_yet_valid(coupon):
        return "coupon is not valid yet"
    if _is_expired(coupon):
        return "coupon has expired"
    if _is_exhausted(coupon):
        return "coupon usage limit exhausted"
    if cart_total < coupon.get("minOrder", 0):
        return f"minimum order of ₹{coupon['minOrder']} required"
    return None


def coupon_discount(coupon: dict, cart_total: int) -> int:
    """Exact coupon discount in the cart unit, computed in integer paisa (rule 6).

    The catalog stores money in rupees; we convert ONCE to integer paisa, apply
    the percentage/cap with integer arithmetic (no float drift), then convert
    back so the caller keeps receiving the same unit it passed in.
    """
    cart_paisa = int(round(cart_total * 100))
    if coupon["type"] == "percentage":
        discount_paisa = cart_paisa * coupon["value"] // 100
        cap = coupon.get("maxDiscount")
        if cap is not None:
            discount_paisa = min(discount_paisa, int(round(cap * 100)))
    else:
        discount_paisa = min(int(round(coupon["value"] * 100)), cart_paisa)
    discount_paisa = max(discount_paisa, 0)
    return discount_paisa / 100


def _public_coupon(coupon: dict, cart_total: int | None) -> dict:
    out = {
        "code": coupon["code"],
        "type": coupon["type"],
        "value": coupon["value"],
        "minOrder": coupon.get("minOrder", 0),
        "maxDiscount": coupon.get("maxDiscount"),
        "validUntil": coupon.get("validUntil"),
        "description": coupon.get("description", ""),
    }
    if cart_total is not None:
        out["applicable"] = coupon_reject_reason(coupon, cart_total) is None
    return out


@router.get("")
async def list_coupons(cartTotal: int | None = None, uid: str = Depends(_any_user)):
    coupons = await query("coupons", [], limit=1000)
    data = [
        _public_coupon(c, cartTotal)
        for c in coupons
        if c.get("active", False) and not _is_expired(c)
    ]
    return {"data": data, "total": len(data)}


@router.post("/validate")
async def validate_coupon(body: CouponValidateRequest, uid: str = Depends(_any_user)):
    # Same resolution as checkout (platform + seller coupons). Seller-scope is
    # enforced at order placement where the cart's sellers are known.
    coupon, _err = await resolve_coupon_for_cart(body.code)
    reason = coupon_reject_reason(coupon, body.cartTotal) if coupon else "coupon not found"
    if reason is not None:
        return {"valid": False, "discount": 0, "finalTotal": body.cartTotal, "message": reason}
    discount = coupon_discount(coupon, body.cartTotal)
    return {
        "valid": True,
        "discount": discount,
        "finalTotal": body.cartTotal - discount,
        "message": "coupon applied",
    }
