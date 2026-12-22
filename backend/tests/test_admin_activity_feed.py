from tests.test_admin import ADMIN_HEADERS
from tests.test_diary import auth, seed_user


async def test_activity_feed_requires_admin(client, user_store):
    seed_user(user_store, uid="u-plain")
    resp = await client.get("/v1/admin/activity/feed", headers=auth("plain-token"))
    assert resp.status_code == 403


async def test_activity_feed_empty(client, user_store):
    resp = await client.get("/v1/admin/activity/feed", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"] == []
    assert body["total"] == 0
    assert body["serverTime"]


async def test_activity_feed_normalizes_and_sorts_persona_actions(client, user_store):
    user_store["users/admin-root"] = {
        "id": "admin-root",
        "name": "Super Admin Root",
        "isAdmin": True,
        "createdAt": "2026-12-21T09:00:00+00:00",
    }
    user_store["users/u-farmer"] = {
        "id": "u-farmer",
        "name": "Jayram",
        "primaryProfile": "farmer",
        "village": "Pimpalgaon",
        "createdAt": "2026-12-21T10:00:00+00:00",
    }
    user_store["users/u-vyapari"] = {
        "id": "u-vyapari",
        "name": "Shubh Traders",
        "activeProfile": "broker",
        "createdAt": "2026-12-21T11:00:00+00:00",
    }
    user_store["market_lots/lot_1"] = {
        "id": "lot_1",
        "farmerId": "u-farmer",
        "crop": "Wheat",
        "quantityQuintals": 20,
        "expectedRate": 2400,
        "status": "pending_review",
        "createdAt": "2026-12-21T12:00:00+00:00",
    }
    user_store["kyc_cases/case_1"] = {
        "caseId": "case_1",
        "userId": "u-vyapari",
        "persona": "agriVyapari",
        "docs": [{"type": "aadhaar"}],
        "status": "pending",
        "submittedAt": "2026-12-21T13:00:00+00:00",
    }
    user_store["courses/course_1"] = {
        "id": "course_1",
        "instructorId": "u-inst",
        "title": "Organic Farming",
        "moderationStatus": "pending_review",
        "createdAt": "2026-12-21T14:00:00+00:00",
    }

    resp = await client.get("/v1/admin/activity/feed?limit=3", headers=ADMIN_HEADERS)
    assert resp.status_code == 200
    body = resp.json()
    rows = body["data"]
    assert body["total"] == 3
    assert [r["id"] for r in rows] == ["course_submitted:course_1", "kyc_submitted:case_1", "produce_posted:lot_1"]

    lot = rows[2]
    assert lot["personaLabel"] == "Farmer"
    assert lot["actorName"] == "Jayram"
    assert lot["needsAction"] is True
    assert lot["link"] == "/ops/lots"

    kyc = rows[1]
    assert kyc["actorName"] == "Shubh Traders"
    assert kyc["needsAction"] is True

    full = (await client.get("/v1/admin/activity/feed", headers=ADMIN_HEADERS)).json()
    ids = [r["id"] for r in full["data"]]
    assert not any("admin-root" in i for i in ids)
    assert ids[-2:] == ["user_signup:u-vyapari", "user_signup:u-farmer"]


async def test_activity_feed_alerts_when_gurukul_instructor_persona_added(client, user_store):
    token = seed_user(user_store, uid="u-farmer-add", name="Sita Patil", village="Nashik")
    seed_user(user_store, uid="u-old-inst", name="Legacy Guru")
    user_store["users/admin-root"] = {
        "id": "admin-root",
        "name": "Admin",
        "isAdmin": True,
        "createdAt": "2026-12-21T09:00:00+00:00",
    }

    resp = await client.put(
        "/v1/users/me/persona-setup",
        json={
            "profiles": ["farmer", "instructor"],
            "primaryProfile": "farmer",
            "roleProfiles": {"instructor": {"expertise": ["Agronomy"], "qualification": "M.Sc. Agriculture"}},
        },
        headers=auth(token),
    )
    assert resp.status_code == 200

    resp = await client.get("/v1/teachers/me", headers=auth(token))
    assert resp.status_code == 200

    user_store["teacher_profiles/u-old-inst"] = {
        "id": "u-old-inst",
        "userId": "u-old-inst",
        "name": "Legacy Guru",
        "qualification": "Ph.D. Agronomy",
        "isVerified": True,
        "createdAt": "2026-12-21T15:00:00+00:00",
    }
    user_store["teacher_profiles/admin-root"] = {
        "id": "admin-root",
        "userId": "admin-root",
        "name": "Admin",
        "isVerified": True,
        "createdAt": "2026-12-21T16:00:00+00:00",
    }

    feed = (await client.get("/v1/admin/activity/feed", headers=ADMIN_HEADERS)).json()
    rows = [r for r in feed["data"] if r["kind"] == "persona_added"]
    assert len(rows) == 2

    added = next(r for r in rows if r["actorId"] == "u-farmer-add")
    assert added["persona"] == "gurukulInstructor"
    assert added["personaLabel"] == "Gurukul Instructor"
    assert added["actorName"] == "Sita Patil"
    assert added["title"] == "Gurukul Instructor persona added"
    assert added["link"] == "/users/u-farmer-add"

    legacy = next(r for r in rows if r["actorId"] == "u-old-inst")
    assert legacy["id"] == "instructor_profile_created:u-old-inst"
    assert legacy["actorName"] == "Legacy Guru"
