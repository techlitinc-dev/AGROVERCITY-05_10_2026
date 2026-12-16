from tests.test_diary import auth, seed_user

ADMIN_HEADERS = {"Authorization": "Bearer admin-token"}
ADMIN_MUTATION_HEADERS = {
    **ADMIN_HEADERS,
    "X-Admin-Role": "superadmin",
    "X-Audit-Reason": "dispute review",
}
ROOM_ID = "dm_u-vyapari-1_uid-1"


def _seed_chat(user_store):
    farmer_token = seed_user(user_store, uid="uid-1", active_profile="farmer", name="Ram Patil")
    seed_user(user_store, uid="u-vyapari-1", active_profile="broker", name="Vijay Vyapari", phone="+919900011122")
    seed_user(user_store, uid="u-trans-1", active_profile="transport", name="Transporter One", phone="+919900033344")
    user_store[f"chat_rooms/{ROOM_ID}"] = {
        "id": ROOM_ID,
        "kind": "direct",
        "farmerId": "u-vyapari-1",
        "farmerName": "Vijay",
        "buyerId": "uid-1",
        "buyerName": "Ram",
        "crop": "potato",
        "createdAt": "2026-12-15T08:00:00+00:00",
        "lastMessageAt": "2026-12-15T08:01:00+00:00",
        "lastMessageText": "Is 20 quintal available?",
        "readByFarmer": True,
        "readByBuyer": False,
    }
    user_store[f"chat_rooms/{ROOM_ID}/messages/msg-1"] = {
        "id": "msg-1",
        "fromId": "uid-1",
        "fromName": "Ram",
        "fromSide": "buyer",
        "text": "Is 20 quintal available?",
        "createdAt": "2026-12-15T08:00:30+00:00",
    }
    user_store[f"chat_rooms/{ROOM_ID}/messages/msg-2"] = {
        "id": "msg-2",
        "fromId": "u-vyapari-1",
        "fromName": "Vijay",
        "fromSide": "farmer",
        "text": "Yes, grade A.",
        "createdAt": "2026-12-15T08:01:00+00:00",
    }
    # Non-farmer room (vyapari <-> transporter) must be excluded from onlyFarmers
    user_store["chat_rooms/dm_u-trans-1_u-vyapari-1"] = {
        "id": "dm_u-trans-1_u-vyapari-1",
        "kind": "direct",
        "farmerId": "u-vyapari-1",
        "buyerId": "u-trans-1",
        "createdAt": "2026-12-15T07:00:00+00:00",
    }
    return farmer_token


async def test_admin_chat_rooms_filter_and_thread_audit(client, user_store):
    _seed_chat(user_store)
    resp = await client.get("/v1/admin/chat/rooms?onlyFarmers=true", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    room = body["data"][0]
    assert room["id"] == ROOM_ID
    assert room["farmerParty"]["id"] == "uid-1"
    assert room["farmerParty"]["name"] == "Ram Patil"
    assert room["otherParty"]["id"] == "u-vyapari-1"
    assert room["counterpartyPersona"] == "broker"
    assert room["messageCount"] == 2
    assert body["personaOptions"] == ["broker"]

    by_user = await client.get("/v1/admin/chat/rooms?userId=uid-1", headers=ADMIN_HEADERS)
    assert by_user.json()["total"] == 1
    by_persona = await client.get("/v1/admin/chat/rooms?onlyFarmers=true&persona=transport", headers=ADMIN_HEADERS)
    assert by_persona.json()["total"] == 0

    thread = await client.get(f"/v1/admin/chat/rooms/{ROOM_ID}/messages", headers=ADMIN_HEADERS)
    assert thread.status_code == 200
    tdata = thread.json()
    assert tdata["total"] == 2
    assert [m["id"] for m in tdata["data"]] == ["msg-1", "msg-2"]
    assert tdata["data"][1]["sender"]["name"] == "Vijay Vyapari"
    assert tdata["data"][1]["sender"]["phone"] == "+919900011122"
    actions = [v["action"] for k, v in user_store.items() if k.startswith("audit_logs/")]
    assert "CHAT_THREAD_VIEWED" in actions

    denied = await client.get("/v1/admin/chat/rooms", headers={"Authorization": "Bearer plain-token"})
    assert denied.status_code == 403


async def test_admin_chat_seal_and_mute_enforced_on_post(client, user_store):
    farmer_token = _seed_chat(user_store)

    # Backdate last message so the 2s anti-spam gap does not reject test sends.
    def _age_messages():
        for key, doc in user_store.items():
            if key.startswith(f"chat_rooms/{ROOM_ID}/messages/") and doc.get("fromId") == "uid-1":
                doc["createdAt"] = "2026-12-15T08:00:00+00:00"

    ok = await client.post(f"/v1/chat/rooms/{ROOM_ID}/messages", json={"text": "Hello"}, headers=auth(farmer_token))
    assert ok.status_code == 201

    sealed = await client.post(
        f"/v1/admin/chat/rooms/{ROOM_ID}/seal", json={"sealed": True}, headers=ADMIN_MUTATION_HEADERS
    )
    assert sealed.status_code == 200
    assert sealed.json()["sealed"] is True
    _age_messages()
    blocked = await client.post(f"/v1/chat/rooms/{ROOM_ID}/messages", json={"text": "Still there?"}, headers=auth(farmer_token))
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "CHAT_SEALED"

    unsealed = await client.post(
        f"/v1/admin/chat/rooms/{ROOM_ID}/seal", json={"sealed": False}, headers=ADMIN_MUTATION_HEADERS
    )
    assert unsealed.status_code == 200
    _age_messages()
    allowed = await client.post(f"/v1/chat/rooms/{ROOM_ID}/messages", json={"text": "Thanks"}, headers=auth(farmer_token))
    assert allowed.status_code == 201

    muted = await client.post(
        "/v1/admin/chat/users/uid-1/mute", json={"hours": 24}, headers=ADMIN_MUTATION_HEADERS
    )
    assert muted.status_code == 200
    assert user_store["users/uid-1"]["chatMutedUntil"]
    _age_messages()
    muted_post = await client.post(f"/v1/chat/rooms/{ROOM_ID}/messages", json={"text": "Muted?"}, headers=auth(farmer_token))
    assert muted_post.status_code == 403
    assert muted_post.json()["error"]["code"] == "CHAT_MUTED"

    unmuted = await client.post("/v1/admin/chat/users/uid-1/unmute", headers=ADMIN_MUTATION_HEADERS)
    assert unmuted.status_code == 200
    assert user_store["users/uid-1"]["chatMutedUntil"] is None
    _age_messages()
    allowed_again = await client.post(f"/v1/chat/rooms/{ROOM_ID}/messages", json={"text": "Unmuted"}, headers=auth(farmer_token))
    assert allowed_again.status_code == 201

    actions = [v["action"] for k, v in user_store.items() if k.startswith("audit_logs/")]
    for expected in ("CHAT_ROOM_SEALED", "CHAT_ROOM_UNSEALED", "CHAT_USER_MUTED", "CHAT_USER_UNMUTED"):
        assert expected in actions
