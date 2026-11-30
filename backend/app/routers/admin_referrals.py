"""Superadmin surface for referrals (Common Feature 05.10).

Global view of referral attributions (referrer → invitee rows), fraud
flag/unflag that the reward-credit flow respects, and reverse-reward
clawbacks. Mutations use `admin_action(...)` (Rule 8).
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin
from app.services import referrals as referrals_service
from app.services.notify import notify_user

router = APIRouter(prefix="/admin/referrals", tags=["admin-referrals"])

JOIN_REWARD_COINS = referrals_service.JOIN_REWARD_COINS


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _admin_uid(claims: dict) -> str:
    return claims.get("uid") or claims.get("id", "")


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


@router.get("/attributions")
async def list_attributions_admin(
    status: str = "",
    flagged: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("referral_attributions", limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("status", "")).lower()]
    if flagged in ("true", "1"):
        docs = [d for d in docs if d.get("fraudFlag")]
    elif flagged in ("false", "0"):
        docs = [d for d in docs if not d.get("fraudFlag")]
    cache: dict[str, dict] = {}
    for d in docs:
        for key in ("referrerUid", "referredUid"):
            uid = d.get(key) or ""
            if uid and uid not in cache:
                user = await get_doc("users", uid)
                cache[uid] = {"name": (user or {}).get("name", ""),
                              "phone": (user or {}).get("phone", ""),
                              "persona": (user or {}).get("activeProfile") or (user or {}).get("primaryProfile") or ""}
            d[key.replace("Uid", "Name")] = (cache.get(uid) or {}).get("name", "")
            if key == "referrerUid":
                d["referrerPersona"] = (cache.get(uid) or {}).get("persona", "")
            else:
                d["referredPhone"] = (cache.get(uid) or {}).get("phone", "")
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class ReferralFlagIn(BaseModel):
    action: str = Field(..., description="flag | unflag")
    reason: str = Field(..., min_length=3)


@router.post("/attributions/{referred_uid}/flag")
async def flag_attribution_admin(
    referred_uid: str,
    body: ReferralFlagIn,
    admin: dict = Depends(admin_action("referral_flag")),
):
    if body.action not in ("flag", "unflag"):
        _error(422, "BAD_ACTION", "action must be flag | unflag")
    attribution = await get_doc("referral_attributions", referred_uid)
    if attribution is None:
        _error(404, "NOT_FOUND", "referral not found")
    doc = {**attribution, "fraudFlag": body.action == "flag",
           "fraudReview": {"action": body.action, "reason": body.reason,
                           "by": _admin_uid(admin), "at": _now()}}
    await set_doc("referral_attributions", referred_uid, doc)
    if body.action == "flag":
        await notify_user(
            attribution.get("referrerUid", ""),
            type="referral_flagged",
            title="Referral flagged for review",
            body=f"A referral you made was flagged: {body.reason}",
            deepLink="/dashboard/referrals",
        )
    return {"success": True, "attribution": doc}


class ReverseRewardIn(BaseModel):
    reason: str = Field(..., min_length=3)


@router.post("/attributions/{referred_uid}/reverse-reward")
async def reverse_referral_reward(
    referred_uid: str,
    body: ReverseRewardIn,
    admin: dict = Depends(admin_action("referral_reverse_reward")),
):
    """Claw back the join reward from the referrer (fraud settlements)."""
    attribution = await get_doc("referral_attributions", referred_uid)
    if attribution is None:
        _error(404, "NOT_FOUND", "referral not found")
    if not attribution.get("credited"):
        _error(409, "NOT_CREDITED", "reward was never credited — nothing to reverse")
    if attribution.get("status") == "clawed_back":
        _error(409, "ALREADY_CLAWED_BACK", "reward already reversed")
    referrer_uid = attribution.get("referrerUid", "")
    ledger_id = f"coin_{uuid.uuid4().hex[:12]}"
    await set_doc("agri_coins_ledger", ledger_id, {
        "id": ledger_id, "uid": referrer_uid,
        "deltaCoins": -JOIN_REWARD_COINS, "at": _now(),
        "source": "referral-clawback", "reason": body.reason,
    })
    doc = {**attribution, "status": "clawed_back",
           "clawback": {"reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("referral_attributions", referred_uid, doc)
    await notify_user(
        referrer_uid,
        type="referral_reward_reversed",
        title="Referral reward reversed",
        body=f"A referral reward was reversed: {body.reason}",
        deepLink="/dashboard/referrals",
    )
    return {"success": True, "attribution": doc, "clawedBackCoins": JOIN_REWARD_COINS}
