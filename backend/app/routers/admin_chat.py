"""Superadmin peer-to-peer chat console — farmer ↔ other-persona chat logs,
audit-logged thread inspection, room seal/unseal, and user chat mute/unmute.

Reads the live chat store (`chat_rooms` + `chat_rooms/{id}/messages`) written by
the mobile/web apps. Admins can inspect and moderate, never post as a user.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.core.db import count, get_doc, latest, query, set_doc
from app.services.admin_auth import admin_mutation_context, current_admin_user
from app.services.audit import log_admin_action

router = APIRouter(prefix="/admin/chat", tags=["admin-chat"])


def _error(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": {}},
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _persona(user: dict | None) -> str:
    if not user:
        return ""
    return str(user.get("primaryProfile") or user.get("activeProfile") or "")


def _party(users: dict[str, dict], uid: str, fallback_name: str = "") -> dict:
    u = users.get(uid) or {}
    return {
        "id": uid,
        "name": u.get("name") or fallback_name or "",
        "phone": u.get("phone") or "",
        "persona": _persona(u),
        "chatMutedUntil": u.get("chatMutedUntil"),
        "chatStrikes": int(u.get("chatStrikes") or 0),
        "chatSuspended": bool(u.get("chatSuspended") or False),
    }


def _is_farmer(party: dict) -> bool:
    return party.get("persona") == "farmer"


def _room_summary(room: dict, users: dict[str, dict], viewer_uid: str = "") -> dict:
    kind = room.get("kind") or "purchase"
    a = _party(users, str(room.get("farmerId") or ""), str(room.get("farmerName") or ""))
    b = _party(users, str(room.get("buyerId") or ""), str(room.get("buyerName") or ""))
    if viewer_uid and (a["id"] == viewer_uid or b["id"] == viewer_uid):
        other_party = b if a["id"] == viewer_uid else a
        farmer_party = a if _is_farmer(a) else (b if _is_farmer(b) else other_party)
    elif _is_farmer(b) and not _is_farmer(a):
        farmer_party, other_party = b, a
    else:
        farmer_party, other_party = a, b
    return {
        "id": room.get("id"),
        "kind": kind,
        "crop": room.get("crop") or "",
        "farmerParty": farmer_party,
        "otherParty": other_party,
        "hasFarmer": _is_farmer(a) or _is_farmer(b),
        "counterpartyPersona": other_party.get("persona") or "",
        "lastMessageAt": room.get("lastMessageAt"),
        "lastMessageText": room.get("lastMessageText") or "",
        "sealed": bool(room.get("sealed")),
        "sealedAt": room.get("sealedAt"),
        "sealReason": room.get("sealReason") or "",
        "sealedByDispute": room.get("sealedByDispute"),
        "createdAt": room.get("createdAt") or "",
    }


def _involves(room: dict, uid: str) -> bool:
    return uid in (
        room.get("farmerId"),
        room.get("buyerId"),
        room.get("instructorId"),
        *(room.get("memberIds") or []),
    )


@router.get("/rooms")
async def list_admin_chat_rooms(
    userId: str = Query("", description="rooms involving this user on either side"),
    onlyFarmers: bool = Query(False, description="only rooms with at least one farmer-persona party"),
    persona: str = Query("", description="counterparty persona filter (e.g. broker, transport, equipmentRental)"),
    kind: str = Query(""),
    sealed: Optional[bool] = Query(None),
    search: str = Query(""),
    page: int = Query(1, ge=1),
    pageSize: int = Query(20, ge=1, le=100),
    admin: dict = Depends(current_admin_user),
):
    docs = await query("chat_rooms", [], limit=2000)
    users = {str(u["id"]): u for u in await query("users", [], limit=2000) if u.get("id")}

    rows = []
    for room in docs:
        if userId and not _involves(room, userId):
            continue
        summary = _room_summary(room, users, viewer_uid=userId)
        if onlyFarmers and not summary["hasFarmer"]:
            continue
        if kind and summary["kind"] != kind:
            continue
        if sealed is not None and summary["sealed"] is not sealed:
            continue
        if persona:
            other = summary["otherParty"]
            candidate = other["id"] if other["id"] != userId else summary["farmerParty"]["id"]
            candidate_persona = (
                summary["counterpartyPersona"] if candidate == summary["otherParty"]["id"]
                else summary["farmerParty"]["persona"]
            )
            if persona.lower() not in candidate_persona.lower():
                continue
        if search:
            needle = search.lower()
            haystack = " ".join([
                str(summary["id"] or ""),
                summary["crop"],
                summary["lastMessageText"],
                summary["farmerParty"]["name"],
                summary["farmerParty"]["phone"],
                summary["otherParty"]["name"],
                summary["otherParty"]["phone"],
            ]).lower()
            if needle not in haystack:
                continue
        rows.append(summary)

    rows.sort(key=lambda r: r.get("lastMessageAt") or r.get("createdAt") or "", reverse=True)
    total = len(rows)
    start = (page - 1) * pageSize
    page_rows = rows[start:start + pageSize]
    for row in page_rows:
        row["messageCount"] = await count(f"chat_rooms/{row['id']}/messages")

    personas = sorted({r["counterpartyPersona"] for r in rows if r["hasFarmer"] and r["counterpartyPersona"]})
    return {
        "data": page_rows,
        "total": total,
        "page": page,
        "pageSize": pageSize,
        "personaOptions": personas,
    }


@router.get("/rooms/{room_id}")
async def get_admin_chat_room(room_id: str, admin: dict = Depends(current_admin_user)):
    room = await get_doc("chat_rooms", room_id)
    if room is None:
        _error(404, "ROOM_NOT_FOUND", "chat room not found")
    users = {str(u["id"]): u for u in await query("users", [], limit=2000) if u.get("id")}
    summary = _room_summary(room, users)
    summary["messageCount"] = await count(f"chat_rooms/{room_id}/messages")
    return summary


@router.get("/rooms/{room_id}/messages")
async def list_admin_chat_messages(
    room_id: str,
    request: Request,
    page: int = Query(1, ge=1),
    pageSize: int = Query(100, ge=1, le=500),
    order: str = Query("asc"),
    export: bool = Query(False),
    reason: str = Query(""),
    x_audit_reason: str | None = Header(None, alias="X-Audit-Reason"),
    admin: dict = Depends(current_admin_user),
):
    room = await get_doc("chat_rooms", room_id)
    if room is None:
        _error(404, "ROOM_NOT_FOUND", "chat room not found")
    users = {str(u["id"]): u for u in await query("users", [], limit=2000) if u.get("id")}
    path = f"chat_rooms/{room_id}/messages"
    start = (page - 1) * pageSize
    docs = await latest(path, "createdAt", limit=pageSize, ascending=(order != "desc"), offset=start)
    total = await count(path)
    for msg in docs:
        uid = str(msg.get("fromId") or "")
        msg["sender"] = _party(users, uid, str(msg.get("fromName") or ""))

    audit_reason = (x_audit_reason or reason or "").strip() or (
        "Admin exported chat thread" if export else "Admin viewed chat thread"
    )
    await log_admin_action(
        admin,
        "chat",
        "CHAT_THREAD_EXPORTED" if export else "CHAT_THREAD_VIEWED",
        room_id,
        None,
        {"messageCount": total, "page": page, "pageSize": pageSize},
        audit_reason,
        request.client.host if request.client else None,
    )
    return {
        "room": _room_summary(room, users),
        "data": docs,
        "total": total,
        "page": page,
        "pageSize": pageSize,
    }


class SealRoomIn(BaseModel):
    sealed: bool = True


@router.post("/rooms/{room_id}/seal")
async def seal_admin_chat_room(
    room_id: str,
    body: SealRoomIn,
    ctx: dict = Depends(admin_mutation_context),
):
    room = await get_doc("chat_rooms", room_id)
    if room is None:
        _error(404, "ROOM_NOT_FOUND", "chat room not found")
    previous = {"sealed": bool(room.get("sealed"))}
    admin_id = ctx["admin"].get("id") or ctx["admin"].get("uid")
    if body.sealed:
        room.update({
            "sealed": True,
            "sealedAt": _now(),
            "sealedByAdmin": admin_id,
            "sealReason": ctx["reason"],
        })
        action = "CHAT_ROOM_SEALED"
    else:
        room.update({
            "sealed": False,
            "sealedAt": None,
            "sealedByAdmin": None,
            "sealReason": "",
        })
        action = "CHAT_ROOM_UNSEALED"
    await set_doc("chat_rooms", room_id, room)
    await log_admin_action(
        ctx["admin"], "chat", action, room_id, previous, {"sealed": body.sealed}, ctx["reason"], ctx["ip"]
    )
    users = {str(u["id"]): u for u in await query("users", [], limit=2000) if u.get("id")}
    return _room_summary(room, users)


class MuteUserIn(BaseModel):
    hours: int = Field(default=24, ge=1, le=720)


@router.post("/users/{user_id}/mute")
async def mute_admin_chat_user(
    user_id: str,
    body: MuteUserIn,
    ctx: dict = Depends(admin_mutation_context),
):
    user = await get_doc("users", user_id)
    if user is None:
        _error(404, "USER_NOT_FOUND", "user not found")
    until = (datetime.now(timezone.utc) + timedelta(hours=body.hours)).isoformat()
    previous = {"chatMutedUntil": user.get("chatMutedUntil")}
    user["chatMutedUntil"] = until
    user["chatMutedByAdmin"] = ctx["admin"].get("id") or ctx["admin"].get("uid")
    await set_doc("users", user_id, user)
    await log_admin_action(
        ctx["admin"], "chat", "CHAT_USER_MUTED", user_id, previous,
        {"chatMutedUntil": until, "hours": body.hours}, ctx["reason"], ctx["ip"],
    )
    return {"userId": user_id, "chatMutedUntil": until, "hours": body.hours}


@router.post("/users/{user_id}/unmute")
async def unmute_admin_chat_user(
    user_id: str,
    ctx: dict = Depends(admin_mutation_context),
):
    user = await get_doc("users", user_id)
    if user is None:
        _error(404, "USER_NOT_FOUND", "user not found")
    previous = {"chatMutedUntil": user.get("chatMutedUntil")}
    user["chatMutedUntil"] = None
    user["chatMutedByAdmin"] = None
    await set_doc("users", user_id, user)
    await log_admin_action(
        ctx["admin"], "chat", "CHAT_USER_UNMUTED", user_id, previous,
        {"chatMutedUntil": None}, ctx["reason"], ctx["ip"],
    )
    return {"userId": user_id, "chatMutedUntil": None}
