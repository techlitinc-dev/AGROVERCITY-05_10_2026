from app.core.security import hash_mpin
from app.routers.auth import _device_from_ua
from app.services.tokens import decode_refresh_token

ADMIN_HEADERS = {"Authorization": "Bearer admin-token"}
PLAIN_HEADERS = {"Authorization": "Bearer plain-token"}
ANDROID_UA = "Dart/3.13 (dart:io)"
WINDOWS_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"


def test_device_from_ua_labels():
    assert _device_from_ua(ANDROID_UA) == "Android app (Flutter)"
    assert _device_from_ua(WINDOWS_UA) == "Windows PC · Chrome 158"
    assert _device_from_ua("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36") == "Android · Chrome 120"
    assert _device_from_ua("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15") == "Mac · Safari"
    assert _device_from_ua("curl/8.18.0") == "API client (curl)"
    assert _device_from_ua(None) == "Unknown device"


async def test_android_login_sessions_refresh_and_single_revoke(client, user_store):
    user_store["users/uid-1"] = {
        "id": "uid-1",
        "name": "Ram Patil",
        "phone": "+919812345678",
        "mpinHash": hash_mpin("1234"),
        "primaryProfile": "farmer",
        "activeProfile": "farmer",
        "kycStatus": "verified",
    }
    # Historical login stored before the UA parser improvement
    user_store["login_events/lgv_old_android"] = {
        "id": "lgv_old_android",
        "userId": "uid-1",
        "event": "login",
        "device": "Unknown device",
        "userAgent": ANDROID_UA,
        "ip": "152.59.58.73",
        "createdAt": "2026-12-15T05:58:23+00:00",
    }

    android_login = await client.post(
        "/v1/auth/login",
        json={"phone": "+919812345678", "mpin": "1234"},
        headers={"User-Agent": ANDROID_UA, "X-Forwarded-For": "152.59.58.73"},
    )
    assert android_login.status_code == 200
    android_refresh = android_login.json()["refreshToken"]
    android_jti = decode_refresh_token(android_refresh)[1]

    logins = (await client.get("/v1/admin/users/uid-1/logins", headers=ADMIN_HEADERS)).json()["logins"]
    new_row = next(x for x in logins if x["ipAddress"] == "152.59.58.73" and x["id"] != "lgv_old_android")
    old_row = next(x for x in logins if x["id"] == "lgv_old_android")
    assert new_row["device"] == "Android app (Flutter)"
    assert old_row["device"] == "Android app (Flutter)"

    sessions = (await client.get("/v1/admin/users/uid-1/sessions", headers=ADMIN_HEADERS)).json()["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["sessionId"] == android_jti
    assert sessions[0]["device"] == "Android app (Flutter)"
    assert sessions[0]["ipAddress"] == "152.59.58.73"
    original_created = sessions[0]["createdAt"]

    # Refresh rotates jti but keeps the session visible with original login time
    refreshed = await client.post(
        "/v1/auth/refresh",
        json={"refreshToken": android_refresh},
        headers={"User-Agent": ANDROID_UA, "X-Forwarded-For": "152.59.58.73"},
    )
    assert refreshed.status_code == 200
    new_android_jti = decode_refresh_token(refreshed.json()["refreshToken"])[1]
    assert new_android_jti != android_jti
    sessions = (await client.get("/v1/admin/users/uid-1/sessions", headers=ADMIN_HEADERS)).json()["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["sessionId"] == new_android_jti
    assert sessions[0]["createdAt"] == original_created
    assert sessions[0]["device"] == "Android app (Flutter)"

    # Second login from a Windows PC
    pc_login = await client.post(
        "/v1/auth/login",
        json={"phone": "+919812345678", "mpin": "1234"},
        headers={"User-Agent": WINDOWS_UA, "X-Forwarded-For": "122.183.35.230"},
    )
    pc_jti = decode_refresh_token(pc_login.json()["refreshToken"])[1]
    sessions = (await client.get("/v1/admin/users/uid-1/sessions", headers=ADMIN_HEADERS)).json()["sessions"]
    assert len(sessions) == 2
    assert {s["device"] for s in sessions} == {"Android app (Flutter)", "Windows PC · Chrome 158"}

    # Revoke only the PC session
    revoked = await client.post(
        "/v1/admin/users/uid-1/sessions/revoke",
        json={"session_id": pc_jti},
        headers=ADMIN_HEADERS,
    )
    assert revoked.status_code == 200
    sessions = (await client.get("/v1/admin/users/uid-1/sessions", headers=ADMIN_HEADERS)).json()["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["sessionId"] == new_android_jti

    missing = await client.post(
        "/v1/admin/users/uid-1/sessions/revoke",
        json={"session_id": "nope"},
        headers=ADMIN_HEADERS,
    )
    assert missing.status_code == 404

    # Revoke all
    revoked_all = await client.post(
        "/v1/admin/users/uid-1/sessions/revoke",
        json={"session_id": "all"},
        headers=ADMIN_HEADERS,
    )
    assert revoked_all.status_code == 200
    assert (await client.get("/v1/admin/users/uid-1/sessions", headers=ADMIN_HEADERS)).json()["sessions"] == []

    assert (await client.get("/v1/admin/users/uid-1/sessions", headers=PLAIN_HEADERS)).status_code == 403
    assert (await client.post("/v1/admin/users/uid-1/sessions/revoke", json={"session_id": "all"}, headers=PLAIN_HEADERS)).status_code == 403
