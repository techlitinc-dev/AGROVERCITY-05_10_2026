"""Subscriptions & billing (WS-05): plans, subscriptions, entitlements.

2026-12-22 (user decision): every plan limit and every plan price is removed
permanently — all tiers on all personas are free with no quantity caps and no
feature gates. Tiers remain as named labels; entitlement/feature checks stay
in the code but can never block (limits are empty, features are all open).
Commissions remain configured per persona (they are settlement deductions,
not user-facing paywalls).
"""
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from app.core.db import get_doc, query, set_doc

# (persona, tier, priceRupeesPerMonth, limits) — all prices 0, all limits {}
# per the 2026-12-22 permanent removal of plan caps and pricing.
TIER_MATRIX = [
    ("farmer", "free", 0, {}),
    ("farmer", "first_month", 0, {}),
    ("farmLandlord", "free", 0, {}),
    ("farmLandlord", "pro", 0, {}),
    ("transport", "free", 0, {}),
    ("transport", "starter", 0, {}),
    ("transport", "starter_annual", 0, {}),
    ("transport", "pro", 0, {}),
    ("transport", "enterprise", 0, {}),
    ("seller", "free", 0, {}),
    ("seller", "pro", 0, {}),
    ("seller", "enterprise", 0, {}),
    ("equipmentRental", "free", 0, {}),
    ("equipmentRental", "pro", 0, {}),
    ("equipmentRental", "enterprise", 0, {}),
    ("instructor", "free", 0, {}),
    ("instructor", "pro", 0, {}),
]

# Commission per persona (always on, deducted at source in settlements).
COMMISSIONS = {
    "transport": "10%",
    "seller": "2% min ₹50",
    "equipmentRental": "12%",
    "instructor": "15-20% course GMV",
}

# Named SaaS capabilities per plan (robust.md §6 tier descriptions). Limits
# cap quantities; features gate capabilities — commission never varies by tier.
TIER_FEATURES = {
    "instructor_pro": ["unlimited_courses", "analytics_full", "featured_placement"],
    "transport_pro": ["driverSubAccounts", "routeAnalytics", "priorityLoadBoard"],
    "transport_enterprise": [
        "driverSubAccounts",
        "routeAnalytics",
        "priorityLoadBoard",
        "apiDispatch",
        "dedicatedSupport",
    ],
    "equipmentRental_pro": ["analytics", "maintenanceSuite", "priorityListing"],
    "equipmentRental_enterprise": [
        "analytics",
        "maintenanceSuite",
        "priorityListing",
        "operatorManagement",
        "apiAccess",
    ],
    "seller_pro": ["analyticsV2", "udhaarLedger", "gstInvoices", "tdsStatements", "procurementStaffSeats"],
    "seller_enterprise": [
        "analyticsV2",
        "udhaarLedger",
        "gstInvoices",
        "tdsStatements",
        "procurementStaffSeats",
        "multiShop",
        "apiAccess",
        "whiteLabelRateBoards",
    ],
}


PLAN_INTERVALS = {
    # yearly billing intervals; every plan without an entry bills monthly
    "transport_starter_annual": "year",
}
PLAN_PROMOS = {
    # one-time first-month trials (flag only; redemption tracking is billing-v2)
    "farmer_first_month": True,
}


def plan_doc(persona: str, tier: str, rupees: int, limits: dict) -> dict:
    plan_id = f"{persona}_{tier}"
    interval = PLAN_INTERVALS.get(plan_id, "month")
    doc = {
        "planId": plan_id,
        "persona": persona,
        "tier": tier,
        "priceMonthlyPaisa": rupees * 100,
        "interval": interval,
        "priceRupeesPerYear": rupees * 100 if interval == "year" else rupees * 100 * 12,
        "limits": limits,
        "commission": COMMISSIONS.get(persona),
        "features": TIER_FEATURES.get(f"{persona}_{tier}", []),
    }
    if plan_id in PLAN_PROMOS:
        doc["promo"] = True
    return doc


PLANS = [plan_doc(*row) for row in TIER_MATRIX]


def _matrix_plan(plan_id: str) -> dict | None:
    """Fallback to the in-code tier matrix when the plans collection is empty."""
    return next((dict(plan) for plan in PLANS if plan["planId"] == plan_id), None)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _period_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


async def seed_plans() -> None:
    """Upsert every matrix plan so code and the live `plans` collection stay
    in lock-step (2026-12-22: limits/prices were removed permanently — this
    overwrite is what propagates that change to already-seeded deployments)."""
    for plan in PLANS:
        await set_doc("plans", plan["planId"], plan)


async def list_plans(persona: str | None = None) -> list[dict]:
    plans = await query("plans", [], limit=200)
    if not plans:
        plans = [dict(plan) for plan in PLANS]
    if persona:
        plans = [plan for plan in plans if plan.get("persona") == persona]
    return sorted(plans, key=lambda p: p.get("priceMonthlyPaisa", 0))


async def get_plan(plan_id: str) -> dict | None:
    return await get_doc("plans", plan_id)


async def get_subscription(user_id: str) -> dict | None:
    subs = await query("subscriptions", [("userId", "==", user_id)], limit=10)
    live = [s for s in subs if s.get("status") in ("active", "past_due")]
    if not live:
        return None
    live.sort(key=lambda s: s.get("createdAt", ""), reverse=True)
    return live[0]


async def effective_plan(user_id: str, persona: str | None = None) -> dict:
    subscription = await get_subscription(user_id)
    if subscription is not None:
        plan = await get_plan(subscription["planId"]) or _matrix_plan(subscription["planId"])
        if plan is not None:
            return plan
    persona = persona or "farmer"
    free = await get_plan(f"{persona}_free") or _matrix_plan(f"{persona}_free")
    return free or {"planId": f"{persona}_free", "persona": persona, "tier": "free", "priceMonthlyPaisa": 0, "limits": {}}


async def usage_count(user_id: str, feature: str) -> int:
    doc = await get_doc("usage_counters", f"{user_id}_{feature}")
    if doc is None or doc.get("period") != _period_key():
        return 0
    return int(doc.get("count", 0))


async def record_usage(user_id: str, feature: str) -> int:
    count = await usage_count(user_id, feature) + 1
    await set_doc(
        "usage_counters",
        f"{user_id}_{feature}",
        {
            "userId": user_id,
            "feature": feature,
            "count": count,
            "period": _period_key(),
            "updatedAt": _now(),
        },
    )
    return count


def _raise_over_limit(plan: dict, feature: str, limit: int, used: int):
    raise HTTPException(
        status_code=402,
        detail={
            "code": "ENTITLEMENT_EXCEEDED",
            "message": f"your {plan.get('tier')} plan allows {limit} {feature} — upgrade to add more",
            "fieldErrors": {},
            "limit": limit,
            "used": used,
            "planId": plan.get("planId"),
        },
    )


async def check_entitlement(user_id: str, persona: str, feature: str) -> dict:
    """Raise the 402 ENTITLEMENT_EXCEEDED envelope when the plan limit is hit."""
    plan = await effective_plan(user_id, persona)
    limit = (plan.get("limits") or {}).get(feature)
    used = await usage_count(user_id, feature)
    if feature == "members":
        existing_members = await query("dairy_members", [("centerId", "==", user_id)], limit=500)
        used = max(used, len(existing_members))
    if limit is not None and used >= int(limit):
        _raise_over_limit(plan, feature, int(limit), used)
    return plan


async def consume(user_id: str, persona: str, feature: str) -> None:
    """Check then record one unit of usage (call after a successful create)."""
    await check_entitlement(user_id, persona, feature)
    await record_usage(user_id, feature)


def entitlement_guard(persona: str, feature: str):
    """FastAPI dependency: blocks over-limit requests with the 402 envelope."""
    from fastapi import Depends

    from app.core.deps import current_user_id

    async def dep(uid: str = Depends(current_user_id)):
        return await check_entitlement(uid, persona, feature)

    return dep


def require_entitlement(persona_or_feature: str, feature: str | None = None):
    """FastAPI dependency: blocks over-limit requests with the 402 envelope."""
    from fastapi import Depends

    from app.core.deps import current_user_id

    async def dep(uid: str = Depends(current_user_id)):
        if feature is None:
            from app.services.users import get_user

            user = await get_user(uid)
            persona = (user.get("activeProfile") or user.get("primaryProfile") or "farmer") if user else "farmer"
            return await check_entitlement(uid, persona, persona_or_feature)
        return await check_entitlement(uid, persona_or_feature, feature)

    return dep


async def has_feature(user_id: str, persona: str | None, feature: str) -> bool:
    """True when the caller's effective plan grants a named capability.

    2026-12-22 (user decision): plan feature gates are removed permanently —
    every capability is open on every tier, so this always returns True."""
    return True


def raise_entitlement_required(feature: str, plan: dict | None = None):
    """402 envelope for a missing named capability (WS-02 task 2.21)."""
    raise HTTPException(
        status_code=402,
        detail={
            "code": "ENTITLEMENT_REQUIRED",
            "message": f"your plan does not include {feature} — upgrade to continue",
            "fieldErrors": {},
            "feature": feature,
            "planId": (plan or {}).get("planId"),
        },
    )


async def require_unlimited_courses(user_id: str, owned_courses: int) -> None:
    """2026-12-22 (user decision): course-count paywall removed permanently —
    instructors can create as many courses as they want on any tier. Kept as
    a no-op so existing call sites need no changes."""
    return None
