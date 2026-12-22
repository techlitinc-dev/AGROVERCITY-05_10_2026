from tests.test_admin import ADMIN_HEADERS, admin_headers, _seed_admin
from tests.test_diary import auth, seed_user


async def _setup_completed_course(client, user_store):
    _seed_admin(user_store)
    instructor = seed_user(
        user_store, uid="uid-inst", active_profile="instructor",
        linkedProfiles=["farmer", "instructor"], name="Guru Shinde",
    )
    learner = seed_user(user_store, uid="uid-learner", name="Ram Patil", village="Pimpalgaon")
    user_store["courses/crs-1"] = {
        "id": "crs-1",
        "title": "Tomato Protection Masterclass",
        "instructorId": "uid-inst",
        "instructorName": "Guru Shinde",
        "status": "published",
        "modules": [{"id": "m1", "title": "Basics", "lessons": [{"id": "l1", "title": "Intro"}]}],
    }
    await client.post("/v1/courses/crs-1/enroll", json={}, headers=auth(learner))
    prog = await client.post(
        "/v1/courses/crs-1/lessons/l1/progress",
        json={"completed": True},
        headers=auth(learner),
    )
    assert prog.status_code == 200
    assert prog.json()["isCompleted"] is True
    assert prog.json()["certificateId"] is None
    return instructor, learner


async def test_certificate_requires_instructor_generation_and_admin_verification(client, user_store):
    instructor, learner = await _setup_completed_course(client, user_store)
    pid = "uid-learner_crs-1"

    # Non-admin cannot access the admin certificate desk.
    forbidden = await client.get("/v1/admin/gurukul/certificates", headers=auth(learner))
    assert forbidden.status_code == 403

    # Completed course appears as awaiting_instructor before the instructor generates.
    listing = await client.get("/v1/admin/gurukul/certificates", headers=ADMIN_HEADERS)
    assert listing.status_code == 200
    row = next(r for r in listing.json()["data"] if r["id"] == pid)
    assert row["certificateStatus"] == "awaiting_instructor"

    # Learner cannot fetch a certificate before the instructor generates it.
    early = await client.get("/v1/courses/crs-1/certificate", headers=auth(learner))
    assert early.status_code == 400
    assert early.json()["error"]["code"] == "CERTIFICATE_NOT_AVAILABLE"

    # Instructor generates the certificate -> pending_admin.
    gen = await client.post(
        "/v1/teachers/courses/crs-1/students/uid-learner/certificate",
        json={"customNote": "Completed all field assignments"},
        headers=auth(instructor),
    )
    assert gen.status_code == 200
    assert gen.json()["certificateStatus"] == "pending_admin"
    cert_id = gen.json()["certificateId"]

    # Learner, download, and public QR verification are all gated.
    blocked = await client.get("/v1/courses/crs-1/certificate", headers=auth(learner))
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "CERTIFICATE_PENDING_VERIFICATION"
    assert (await client.get(f"/v1/teachers/certificates/{cert_id}/download")).status_code == 403
    assert (await client.get(f"/v1/teachers/certificates/verify/{cert_id}")).status_code == 404

    # Activity feed flags it as needing admin action.
    feed = (await client.get("/v1/admin/activity/feed", headers=ADMIN_HEADERS)).json()
    alert = next(e for e in feed["data"] if e["id"] == f"certificate_verification:{pid}")
    assert alert["needsAction"] is True
    assert alert["personaLabel"] == "Gurukul Instructor"

    # Admin edits the recipient's details on this certificate only.
    no_reason = await client.put(
        f"/v1/admin/gurukul/certificates/{pid}",
        json={"studentName": "Ramchandra Patil"},
        headers=ADMIN_HEADERS,
    )
    assert no_reason.status_code == 400
    assert no_reason.json()["error"]["code"] == "AUDIT_REASON_REQUIRED"

    edited = await client.put(
        f"/v1/admin/gurukul/certificates/{pid}",
        json={"studentName": "Ramchandra Patil", "village": "Pimpalgaon Khurd"},
        headers=admin_headers(),
    )
    assert edited.status_code == 200
    assert edited.json()["studentName"] == "Ramchandra Patil"
    assert user_store["users/uid-learner"]["name"] == "Ram Patil"

    # Admin verifies & issues with a final name correction.
    verified = await client.post(
        f"/v1/admin/gurukul/certificates/{pid}/verify",
        json={"studentName": "Ramchandra D. Patil", "reason": "Details verified against KYC"},
        headers=admin_headers(),
    )
    assert verified.status_code == 200
    assert verified.json()["certificateStatus"] == "approved"
    assert verified.json()["certificateIssuedAt"]

    cert = await client.get("/v1/courses/crs-1/certificate", headers=auth(learner))
    assert cert.status_code == 200
    assert cert.json()["studentName"] == "Ramchandra D. Patil"
    assert cert.json()["certificateId"] == cert_id

    dl = await client.get(f"/v1/teachers/certificates/{cert_id}/download")
    assert dl.status_code == 200
    assert dl.json()["recipientName"] == "Ramchandra D. Patil"

    pub = await client.get(f"/v1/teachers/certificates/verify/{cert_id}")
    assert pub.status_code == 200
    assert pub.json()["isValid"] is True
    assert pub.json()["recipientName"] == "Ramchandra D. Patil"

    notes = [d for k, d in user_store.items() if k.startswith("notifications/") and d.get("type") == "certificate_issued"]
    assert len(notes) == 1


async def test_admin_reject_and_instructor_resubmit(client, user_store):
    instructor, learner = await _setup_completed_course(client, user_store)
    pid = "uid-learner_crs-1"

    await client.post(
        "/v1/teachers/courses/crs-1/students/uid-learner/certificate",
        json={},
        headers=auth(instructor),
    )
    rejected = await client.post(
        f"/v1/admin/gurukul/certificates/{pid}/reject",
        json={"reason": "Name mismatch with KYC document"},
        headers=admin_headers(),
    )
    assert rejected.status_code == 200
    assert rejected.json()["certificateStatus"] == "rejected"

    blocked = await client.get("/v1/courses/crs-1/certificate", headers=auth(learner))
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "CERTIFICATE_REJECTED"

    # Instructor corrects note and resubmits for verification.
    resubmit = await client.post(
        "/v1/teachers/courses/crs-1/students/uid-learner/certificate",
        json={"customNote": "Corrected spelling as per Aadhaar"},
        headers=auth(instructor),
    )
    assert resubmit.status_code == 200
    assert resubmit.json()["certificateStatus"] == "pending_admin"
    assert user_store[f"course_purchases/{pid}"].get("certificateRejection") is None

    verified = await client.post(
        f"/v1/admin/gurukul/certificates/{pid}/verify",
        json={},
        headers=admin_headers(),
    )
    assert verified.status_code == 200
    assert verified.json()["certificateStatus"] == "approved"
