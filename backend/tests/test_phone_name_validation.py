"""D2 — phone-format validation, D9 — blank-name rejection.

D2: canonical Indian mobile (+91 + 10 digits starting 6-9); formatting
variants normalize to one account (no duplicate-account bypass); malformed
input is 422 at onboard/otp-send/otp-verify/login without enumeration leaks;
D1 protections (409 for existing accounts, no MPIN overwrite) are preserved.
D9: names are trimmed, blank-after-trim rejected, >120 rejected; valid
internal spaces and Unicode preserved; applies to onboard + profile update.
"""
import pytest

from tests.test_diary import auth as _auth


async def _onboard(client, phone, name="Valid Name", mpin="4321"):
    return await client.post(
        "/v1/auth/onboard",
        json={"phone": phone, "name": name, "persona": "farmer", "mpin": mpin,
              "state": "MH", "district": "Pune", "village": "T", "language": "en"},
    )


# ------------------------------------------------------------------ D2 ------


@pytest.mark.parametrize("bad", ["12345", "abcdefghij", "", "   ", "98765432101", "+911234567890", "5876543210"])
async def test_onboard_rejects_malformed_phones(client, user_store, bad):
    res = await _onboard(client, bad)
    assert res.status_code == 422, f"{bad!r} -> {res.status_code}"
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("bad", ["12345", "abc", "", "  "])
async def test_otp_send_rejects_malformed_phones(client, user_store, bad):
    res = await client.post("/v1/auth/otp/send", json={"phone": bad})
    assert res.status_code == 422


async def test_login_rejects_malformed_phone_422(client, user_store):
    res = await client.post("/v1/auth/login", json={"phone": "abc", "mpin": "4321"})
    assert res.status_code == 422


@pytest.mark.parametrize("form", ["9822012345", "+919822012345", "919822012345", "09822012345", "98220 12345", "+91 98220-12345"])
async def test_accepted_formats_normalize_to_one_account(client, user_store, form):
    # first registration wins; every other formatting of the same number must
    # hit the D1 existing-account guard — never create a duplicate account
    first = await _onboard(client, "9822012345")
    assert first.status_code in (200, 409)
    again = await _onboard(client, form)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "ACCOUNT_EXISTS"
    users = [v for k, v in user_store.items() if k.startswith("users/")]
    phones = {u.get("phone") for u in users}
    assert phones == {"+919822012345"}


async def test_login_works_with_formatted_variant(client, user_store):
    assert (await _onboard(client, "9822055555")).status_code == 200
    for form in ("+919822055555", "98220 55555", "09822055555"):
        res = await client.post("/v1/auth/login", json={"phone": form, "mpin": "4321"})
        assert res.status_code == 200, form


async def test_otp_flow_with_formatted_phone(client, user_store):
    sent = await client.post("/v1/auth/otp/send", json={"phone": "+91 98220-77777"})
    assert sent.status_code == 200
    otp = sent.json()["devOtp"]
    verified = await client.post(
        "/v1/auth/otp/verify", json={"phone": "9822077777", "otp": otp}
    )
    assert verified.status_code == 200
    assert verified.json()["user"]["phone"] == "+919822077777"


# ------------------------------------------------------------------ D9 ------


@pytest.mark.parametrize("bad", ["", "   ", "\t ", "\n"])
async def test_onboard_rejects_blank_names(client, user_store, bad):
    res = await _onboard(client, "9822100001", name=bad)
    assert res.status_code == 422
    assert "name" in res.json()["error"]["fieldErrors"]


async def test_onboard_rejects_overlong_name(client, user_store):
    res = await _onboard(client, "9822100002", name="A" * 121)
    assert res.status_code == 422


@pytest.mark.parametrize("name,expected", [
    ("Ravi", "Ravi"),
    ("  Ravi  ", "Ravi"),
    ("Balaram Kisan", "Balaram Kisan"),
    ("राम पाटिल", "राम पाटिल"),
    ("Shree Foods Pvt Ltd", "Shree Foods Pvt Ltd"),
])
async def test_onboard_accepts_and_trims_valid_names(client, user_store, name, expected):
    phone = "98221" + str(abs(hash(name)) % 100000).zfill(5)
    res = await _onboard(client, phone, name=name)
    assert res.status_code == 200, res.text
    assert res.json()["user"]["name"] == expected


async def test_profile_update_rejects_blank_name(client, user_store):
    assert (await _onboard(client, "9822200001")).status_code == 200
    login = await client.post("/v1/auth/login", json={"phone": "9822200001", "mpin": "4321"})
    token = login.json()["accessToken"]
    res = await client.put("/v1/users/me", json={"name": "   "}, headers=_auth(token))
    assert res.status_code == 422
    # omitted name leaves the stored one untouched
    ok = await client.put("/v1/users/me", json={"village": "Newgaon"}, headers=_auth(token))
    assert ok.status_code == 200
    assert ok.json()["name"] == "Valid Name"


async def test_profile_update_trims_valid_name(client, user_store):
    assert (await _onboard(client, "9822200002")).status_code == 200
    login = await client.post("/v1/auth/login", json={"phone": "9822200002", "mpin": "4321"})
    token = login.json()["accessToken"]
    res = await client.put("/v1/users/me", json={"name": "  Meena Kumari  "}, headers=_auth(token))
    assert res.status_code == 200
    assert res.json()["name"] == "Meena Kumari"
