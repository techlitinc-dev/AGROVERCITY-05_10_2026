"""D1 — /v1/auth/onboard account-takeover fix.

Proves: new-phone onboarding still works end-to-end; an existing completed
account can never be re-onboarded (no session, no MPIN overwrite, 409);
repeated attempts change nothing; incomplete accounts must resume via the
OTP-verified flow; login/logout/session validation are unaffected; OTP stays
single-use.
"""
import pytest

from tests.test_diary import auth

PHONE = "+919900100001"
MPIN = "4321"
NEW_MPIN = "9999"


async def _onboard(client, phone=PHONE, mpin=MPIN, name="D1 User"):
    return await client.post(
        "/v1/auth/onboard",
        json={
            "phone": phone,
            "name": name,
            "persona": "farmer",
            "mpin": mpin,
            "state": "Maharashtra",
            "district": "Pune",
            "village": "Testgaon",
            "language": "en",
        },
    )


async def _login(client, phone=PHONE, mpin=MPIN):
    return await client.post("/v1/auth/login", json={"phone": phone, "mpin": mpin})


async def test_new_phone_onboards_successfully(client, user_store):
    res = await _onboard(client)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["isNewUser"] is True
    assert body["accessToken"] and body["refreshToken"]
    me = await client.get("/v1/users/me", headers=auth(body["accessToken"]))
    assert me.status_code == 200
    assert me.json()["phone"].endswith("9900100001")


async def test_existing_completed_account_cannot_reonboard(client, user_store):
    first = await _onboard(client)
    assert first.status_code == 200

    takeover = await _onboard(client, mpin=NEW_MPIN, name="Attacker")
    assert takeover.status_code == 409
    assert takeover.json()["error"]["code"] == "ACCOUNT_EXISTS"
    # No tokens are issued on the conflict response.
    assert "accessToken" not in takeover.json()

    # Original credentials still work; attacker's MPIN does not.
    assert (await _login(client, mpin=MPIN)).status_code == 200
    wrong = await _login(client, mpin=NEW_MPIN)
    assert wrong.status_code in (401, 403)
    assert wrong.json()["error"]["code"] == "WRONG_MPIN"


async def test_repeated_attempts_do_not_alter_account(client, user_store):
    assert (await _onboard(client)).status_code == 200
    stored_before = dict(user_store["users/user_9900100001"])
    for _ in range(3):
        res = await _onboard(client, mpin=NEW_MPIN, name="Changed Name")
        assert res.status_code == 409
    stored_after = user_store["users/user_9900100001"]
    assert stored_after["mpinHash"] == stored_before["mpinHash"]
    assert stored_after["name"] == stored_before["name"]


async def test_incomplete_account_must_resume_via_otp_flow(client, user_store):
    # Create a mid-registration user through the real OTP flow (pendingProfile).
    sent = await client.post("/v1/auth/otp/send", json={"phone": "+919900100002"})
    otp = sent.json()["devOtp"]
    verified = await client.post(
        "/v1/auth/otp/verify", json={"phone": "+919900100002", "otp": otp}
    )
    assert verified.status_code == 200
    assert verified.json()["user"]["registrationStatus"] == "pendingProfile"

    # Onboard must not hijack the incomplete account either.
    res = await _onboard(client, phone="+919900100002", mpin=NEW_MPIN)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "ACCOUNT_EXISTS"

    # The OTP-verified resume path still works and yields a restricted session.
    sent2 = await client.post("/v1/auth/otp/send", json={"phone": "+919900100002"})
    otp2 = sent2.json()["devOtp"]
    resumed = await client.post(
        "/v1/auth/otp/verify", json={"phone": "+919900100002", "otp": otp2}
    )
    assert resumed.status_code == 200
    protected = await client.get(
        "/v1/users/me", headers=auth(resumed.json()["accessToken"])
    )
    assert protected.status_code == 401  # restricted onboarding token


async def test_otp_remains_single_use(client, user_store):
    sent = await client.post("/v1/auth/otp/send", json={"phone": "+919900100003"})
    otp = sent.json()["devOtp"]
    first = await client.post(
        "/v1/auth/otp/verify", json={"phone": "+919900100003", "otp": otp}
    )
    assert first.status_code == 200
    reuse = await client.post(
        "/v1/auth/otp/verify", json={"phone": "+919900100003", "otp": otp}
    )
    # consumed session: rejected (404 not-found or 4xx invalid), never 200
    assert reuse.status_code in (400, 401, 404, 410, 422)


async def test_login_logout_session_flow_unaffected(client, user_store):
    assert (await _onboard(client)).status_code == 200
    login = await _login(client)
    assert login.status_code == 200
    token = login.json()["accessToken"]
    assert (await client.get("/v1/users/me", headers=auth(token))).status_code == 200
    out = await client.post(
        "/v1/auth/logout",
        json={"refreshToken": login.json()["refreshToken"]},
        headers=auth(token),
    )
    assert out.status_code == 200
    bad = await client.post("/v1/auth/login", json={"phone": PHONE, "mpin": "0000"})
    assert bad.status_code in (401, 403)


async def test_onboard_rate_limited_per_phone(client, user_store, monkeypatch):
    # Dev relaxes limits ×1000; pin prod semantics for this test.
    from app.core.config import settings

    monkeypatch.setattr(settings, "env", "prod")
    # Hammer one phone: attempts 1-10 reach the handler (200 first, then 409
    # account-exists), the 11th is rate-limited regardless of account state —
    # so the 429 reveals nothing about whether the number is registered.
    last = None
    for _ in range(12):
        last = await _onboard(client, phone="+919900100099")
    assert last.status_code == 429
    assert last.json()["error"]["code"] == "RATE_LIMITED"


async def test_incomplete_account_resumes_with_otp_proof(client, user_store):
    phone = "+919900100004"
    sent = await client.post("/v1/auth/otp/send", json={"phone": phone})
    verified = await client.post(
        "/v1/auth/otp/verify", json={"phone": phone, "otp": sent.json()["devOtp"]}
    )
    onboarding_token = verified.json()["accessToken"]

    # Without proof → 409 (covered above); with the OTP-issued onboarding
    # token for the same account → resume allowed, MPIN gets set.
    res = await client.post(
        "/v1/auth/onboard",
        json={"phone": phone, "name": "Resume User", "persona": "farmer", "mpin": MPIN,
              "state": "Maharashtra", "district": "Pune", "village": "T", "language": "en"},
        headers={"Authorization": f"Bearer {onboarding_token}"},
    )
    assert res.status_code == 200, res.text
    login = await client.post("/v1/auth/login", json={"phone": phone, "mpin": MPIN})
    assert login.status_code == 200
    wrong = await client.post("/v1/auth/login", json={"phone": phone, "mpin": NEW_MPIN})
    assert wrong.status_code in (401, 403)


async def test_resume_token_for_another_account_rejected(client, user_store):
    sent_a = await client.post("/v1/auth/otp/send", json={"phone": "+919900100005"})
    await client.post("/v1/auth/otp/verify", json={"phone": "+919900100005", "otp": sent_a.json()["devOtp"]})
    sent_b = await client.post("/v1/auth/otp/send", json={"phone": "+919900100006"})
    ver_b = await client.post(
        "/v1/auth/otp/verify", json={"phone": "+919900100006", "otp": sent_b.json()["devOtp"]}
    )
    token_b = ver_b.json()["accessToken"]
    res = await client.post(
        "/v1/auth/onboard",
        json={"phone": "+919900100005", "name": "Hijack", "persona": "farmer", "mpin": NEW_MPIN,
              "state": "MH", "district": "Pune", "village": "T", "language": "en"},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res.status_code == 409


async def test_completed_account_rejected_even_with_garbage_token(client, user_store):
    assert (await _onboard(client, phone="+919900100007")).status_code == 200
    res = await client.post(
        "/v1/auth/onboard",
        json={"phone": "+919900100007", "name": "X", "persona": "farmer", "mpin": NEW_MPIN,
              "state": "MH", "district": "Pune", "village": "T", "language": "en"},
        headers={"Authorization": "Bearer garbage.token.here"},
    )
    assert res.status_code == 409
    assert (await _login(client, phone="+919900100007", mpin=MPIN)).status_code == 200
