"""Persona-scoped 1:1 chat (2026-12-24 user requirement):

* A user logged into TWO personas gets a SEPARATE chat window per persona —
  direct rooms are keyed by the user+persona pair, not the bare user pair,
  so a farmer↔landlord land chat and a milkSeller↔farmer chat between the
  same two accounts can never mix.
* Rooms stamp `partyPersonas` at creation; `GET /v1/chat/rooms?persona=`
  returns ONLY that persona's windows (unscoped legacy rooms stay in the
  unfiltered list, never mixed into a persona page).
* Privacy/admin monitoring are unchanged: `_load_room` still 403s any
  non-party, and `/v1/admin/chat/rooms*` keeps the audit-logged
  view/export (test_admin_chat.py).
"""

from tests.test_diary import auth, seed_user


def _room(room_id, farmer_id, buyer_id, personas=None):
    room = {
        "id": room_id,
        "kind": "direct",
        "farmerId": farmer_id,
        "buyerId": buyer_id,
        "createdAt": "2026-12-24T08:00:00+00:00",
    }
    if personas:
        room["partyPersonas"] = personas
    return room


async def test_direct_room_scoped_per_persona_pair(client, user_store):
    from app.services.chat import direct_room_id, ensure_direct_room

    # Same two users, two different persona pairs → two separate rooms.
    land = await ensure_direct_room(
        "u-land-1", "Suresh Malik", "uid-1", "Ram Patil",
        owner_persona="farmLandlord", initiator_persona="farmer",
    )
    milk = await ensure_direct_room(
        "u-land-1", "Suresh Malik", "uid-1", "Ram Patil",
        owner_persona="farmLandlord", initiator_persona="milkSeller",
    )
    assert land["id"] != milk["id"]
    assert land["partyPersonas"] == {"u-land-1": "farmLandlord", "uid-1": "farmer"}
    assert milk["partyPersonas"]["uid-1"] == "milkSeller"

    # The SAME persona pair reopens the same stable room (either direction).
    again = await ensure_direct_room(
        "uid-1", "Ram Patil", "u-land-1", "Suresh Malik",
        owner_persona="farmer", initiator_persona="farmLandlord",
    )
    assert again["id"] == land["id"]

    # Unscoped (legacy) rooms keep the plain user-pair id — back-compat.
    assert direct_room_id("u-1", "", "u-2", "") == "dm_u-1_u-2"
    legacy = await ensure_direct_room("u-1", "A", "u-2", "B")
    assert legacy["id"] == "dm_u-1_u-2"


async def test_rooms_list_persona_filter(client, user_store):
    token = seed_user(user_store, uid="uid-1", active_profile="farmer", name="Ram Patil")
    seed_user(user_store, uid="u-land-1", active_profile="farmLandlord", name="Suresh Malik")
    seed_user(user_store, uid="u-milk-1", active_profile="milkSeller", name="Milk Dev")
    seed_user(user_store, uid="u-old-1", active_profile="transporter", name="Old Transporter")
    user_store["chat_rooms/dm_a"] = _room(
        "dm_a", "uid-1", "u-land-1", {"uid-1": "farmer", "u-land-1": "farmLandlord"}
    )
    user_store["chat_rooms/dm_b"] = _room(
        "dm_b", "uid-1", "u-milk-1", {"uid-1": "milkSeller", "u-milk-1": "farmer"}
    )
    user_store["chat_rooms/dm_legacy"] = _room("dm_legacy", "uid-1", "u-old-1")

    all_resp = await client.get("/v1/chat/rooms", headers=auth(token))
    assert all_resp.json()["total"] == 3  # unfiltered keeps legacy rooms visible

    farmer_resp = await client.get("/v1/chat/rooms?persona=farmer", headers=auth(token))
    farmer_ids = {r["id"] for r in farmer_resp.json()["data"]}
    assert farmer_ids == {"dm_a"}  # strictly scoped — no milkSeller room, no legacy

    milk_resp = await client.get("/v1/chat/rooms?persona=milkSeller", headers=auth(token))
    milk_ids = {r["id"] for r in milk_resp.json()["data"]}
    assert milk_ids == {"dm_b"}

    rows = {r["id"]: r for r in farmer_resp.json()["data"]}
    assert rows["dm_a"]["myPersona"] == "farmer"
    assert rows["dm_a"]["counterpartyPersona"] == "farmLandlord"


async def test_open_direct_chat_stamps_personas(client, user_store):
    token = seed_user(user_store, uid="uid-1", active_profile="farmer", name="Ram Patil")
    seed_user(
        user_store, uid="u-seller-1", active_profile="agriMarketSeller",
        name="Anita Seller", phone="+919900055566",
    )
    user_store["products/prod-1"] = {
        "id": "prod-1",
        "sellerId": "u-seller-1",
        "category": "Seeds",
        "active": True,
    }

    opened = await client.post(
        "/v1/chat/direct",
        json={"productId": "prod-1", "persona": "farmer"},
        headers=auth(token),
    )
    assert opened.status_code == 200, opened.json()
    view = opened.json()
    # The room id carries the persona scope and the view is stamped.
    assert "~" in view["id"]
    assert view["myPersona"] == "farmer"
    assert view["counterpartyPersona"] == "agriMarketSeller"

    # The persona filter routes the window to the farmer page only.
    farmer_list = await client.get("/v1/chat/rooms?persona=farmer", headers=auth(token))
    assert view["id"] in {r["id"] for r in farmer_list.json()["data"]}
    milk_list = await client.get("/v1/chat/rooms?persona=milkSeller", headers=auth(token))
    assert view["id"] not in {r["id"] for r in milk_list.json()["data"]}

    # Re-opening with the same persona returns the same room; a different
    # persona of the same user gets a DIFFERENT room.
    reopened = await client.post(
        "/v1/chat/direct",
        json={"productId": "prod-1", "persona": "farmer"},
        headers=auth(token),
    )
    assert reopened.json()["id"] == view["id"]
    other = await client.post(
        "/v1/chat/direct",
        json={"productId": "prod-1", "persona": "milkSeller"},
        headers=auth(token),
    )
    assert other.json()["id"] != view["id"]

    # Privacy: a third user gets their OWN room with the seller (a product
    # inquiry is open to any buyer) — but can neither list nor READ the
    # original parties' room.
    other_token = seed_user(user_store, uid="u-snoop-1", active_profile="farmer", name="Snoop")
    snoop_open = await client.post(
        "/v1/chat/direct",
        json={"productId": "prod-1", "persona": "farmer"},
        headers=auth(other_token),
    )
    assert snoop_open.status_code == 200
    assert snoop_open.json()["id"] != view["id"]
    snoop_msgs = await client.get(
        f"/v1/chat/rooms/{view['id']}/messages", headers=auth(other_token)
    )
    assert snoop_msgs.status_code == 403
    # …and the original room is absent from the snoop's persona list.
    snoop_list = await client.get("/v1/chat/rooms?persona=farmer", headers=auth(other_token))
    assert view["id"] not in {r["id"] for r in snoop_list.json()["data"]}
