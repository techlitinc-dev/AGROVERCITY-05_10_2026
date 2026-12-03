# Common Features — Shared by All Personas

Every persona cockpit is built on the same shared rails: one implementation, used
everywhere. Persona docs reference this file instead of repeating these flows. Each section
gives the **operational flow** (what the user does), the **execution flow** (endpoints), and
the **admin oversight** where the SOP specs define it.

| At a glance | |
|---|---|
| Frontend | `website/src/views/shared/`, `website/src/views/auth/`, `website/src/components/` |
| Routers | `auth`, `registration`, `users`, `kyc`, `notifications`, `chat`, `calls`, `payments`, `orders`, `bank_accounts`, `addresses`, `uploads`, `ratings`, `support`, `chatbot`, `faq`, `referrals`, `gamification`, `ads`, `billing`, `privacy`, `sync` |
| Spec sources | **SOP-01** (auth/sessions) · **SOP-02** (users/personas) · **SOP-03** (KYC/vault) · **SOP-12** (chatbot) · **SOP-22** (gamification/referrals) · **SOP-25** (settlements) · **SOP-26** (config/moderation) — under `backup/docs/superadmin-instructions/` |

## 1. Authentication & Sessions (SOP-01)

**Operational flow:** enter phone → OTP → verify → (new) register + onboarding /
(existing) MPIN, quick-login, or biometric → persona home. Multi-device sessions are
listable and revocable.

**Execution flow** (`auth.py`, `/v1/auth`): `POST /check` · `/otp/send` (dev returns OTP) ·
`/otp/verify` · `/login` (phone+MPIN) · `/register` · `/onboard` (new numbers only — an
existing number returns `409 ACCOUNT_EXISTS` with no session and no MPIN change; an
incomplete registration resumes only when the caller presents the OTP-issued restricted
onboarding token for that same account; rate-limited per IP+phone) · `/firebase-verify` ·
`/refresh` (JWT access + refresh pair) · `/mpin/set|verify|reset` ·
`/biometric/register` + `/biometric` · `/quick-login` · `GET /sessions` ·
`DELETE /sessions/{jti}` · `/logout`. Registration continuation:
`registration.py` (`POST /v1/auth/registration/profile`, `/complete`). Token verification:
Firebase Admin `verify_id_token` (`backend/app/core/deps.py`).

**Admin oversight (SOP-01):** search users by mobile/UID; view auth logs (login timestamps,
IPs); **force MPIN reset** (`POST /v1/admin/auth/users/{uid}/reset-mpin`); **revoke all
refresh tokens** (`/revoke-sessions`); **suspend/ban** accounts
(`PUT /v1/admin/auth/users/{uid}/status`); toggle MPIN enforcement.

## 2. Multi-Persona Profiles (SOP-02)

**Operational flow:** one phone account links several persona profiles; switch active
persona (Profile Switch), star a primary, hide/show personas; farm geofence polygon
boundary for land-holding personas.

**Execution flow** (`users.py`): `POST /v1/users/me/profiles` ·
`POST /me/profiles/{type}/activate` · `PUT /me/profiles/{type}/primary` ·
`PUT /me/profiles/{type}/visibility` · `GET /me/profiles` · `DELETE /me/profiles/{type}` ·
`GET /me/dashboard/{profile_type}` · `PUT /me/persona-setup` · `PUT /me/farm-boundary`.
Registry/aliases/home routes: `website/src/lib/personas.ts`.

**Admin oversight (SOP-02):** user directory with persona filters
(`GET /v1/admin/users`), full profile + linked personas (`GET /users/{uid}`), set status,
**manually link/unlink personas** (`PUT /users/{uid}/personas`), view farm polygon on
satellite map (`GET /users/{uid}/farm-map`), edit language/womenMode/display settings,
export roster (CSV/Excel) for state audits.

## 3. KYC & Document Vault (SOP-03)

**Operational flow:** `/kyc` → start a case or Aadhaar/DigiLocker-style session → OTP
verify or upload documents (Aadhaar, 7/12 extract, bank passbook, soil health card) →
pending → **[ADMIN]** approves (verified badge) or rejects with mandatory reason → badge
unlocks payouts and public listings.

**Execution flow** (`kyc.py`): cases — `POST /v1/kyc/cases`,
`POST /cases/{id}/docs/{docId}/upload`, `GET /status`, `GET /me`; sessions —
`POST /sessions`, `GET /sessions/{id}`, `/aadhaar-otp`, `/aadhaar-verify`, `/refresh`,
`/documents`, OAuth callback. Vault storage: **AES-256 at rest** (SOP-03 scope).

**Admin oversight (SOP-03):** real-time pending queue (`GET /v1/admin/kyc/pending`);
side-by-side document preview with zoom/rotate; **OCR comparison** against profile data;
approve/reject (`POST /v1/admin/kyc/{entityId}/verify | /reject` — reason mandatory);
decision audit trail (`GET /v1/admin/kyc/history`); **Aadhaar redaction/masking checks**
(DPDP: only XXXX-XXXX-1234 ever displayed).

## 4. Notifications & Devices

**Operational flow:** bell → inbox (`/notifications`); mark read; per-channel preferences;
FCM push to registered devices.

**Execution flow** (`notifications.py`): `GET /v1/notifications`, `POST /read`,
`POST /{id}/read`, `PUT /read-all`, `GET/PUT /preferences`; devices:
`POST /v1/devices`, `DELETE /devices/{token_hash}`.
**Admin (SOP-26):** targeted FCM broadcast by persona/state/district
(`POST /v1/admin/broadcast`).

## 5. Chat & Calls

**Operational flow:** every deal/booking/order can open a chat room (`/chat`); 1:1 direct
messages; in-app only — persona specs forbid phone-number exposure (e.g. Women Hub B2/B6).

**Execution flow** (`chat.py`): `GET /v1/chat/rooms(/​{id})`, `POST /direct`,
`GET/POST /rooms/{id}/messages`, `POST /rooms/{id}/read`; `calls.py` signalling; domain
shortcuts (e.g. `GET /v1/purchases/{id}/chat-room`).

## 6. Payments, Orders & Escrow (SOP-06/25)

**Operational flow:** Razorpay checkout (UPI/cards) → platform **escrow** on marketplace
purchases until delivery/QC → refunds on cancellation → PDF receipts/invoices.

**Execution flow:**
- `payments.py` — `POST /v1/payments/order`, `/verify`, `/{id}/refund`, `/refund-request`,
  `/webhook`, `GET /transactions`, `/{id}/receipt.pdf`.
- `orders.py` — `POST /v1/orders`, `GET /orders(/​{id})`, `/pay`, `/cancel`, `/reorder`,
  `/invoice.pdf`, Razorpay `/payments/razorpay/order|verify|refund`, BNPL schedule;
  `order_tracking.py` (timeline, returns). Order lifecycle per SOP-06:
  `placed → confirmed → dispatched → delivered → cancelled`.
- Escrow (produce): `purchase_settlement.py` (see [03](03_agri_vyapari.md) §4.4).
- **Settlements (SOP-25):** nightly batch aggregates completed transport trips, equipment
  rentals, broker deals → **commission deduction (Transporter 10%, Equipment 12%,
  Broker/trade 2%)** → admin approves → bulk payout via **RazorpayX / NEFT** → mark-paid
  with reference. Admin: `GET /v1/admin/settlements`,
  `POST /v1/admin/settlements/{id}/mark-paid`, `POST /v1/admin/jobs/settlements/run`,
  `PUT /v1/admin/platform-config/commissions`.

**Admin oversight:** manual Razorpay refunds
(`POST /v1/admin/marketplace/orders/{id}/refund`); settlement holds release/reject;
**payouts > ₹50,000 → dual-admin sign-off**.

## 7. Bank Accounts & Payouts (SOP-14)

`bank_accounts.py`: `GET/POST /v1/bank-accounts`, `POST /{id}/verify` (**penny-drop**),
`/set-primary`, `DELETE /{id}`. Payouts only to verified accounts; masking `XXXX` + last-4
enforced. Admin: list accounts, **manual penny-drop override**
(`POST /v1/admin/finance/accounts/{id}/override-verify`).

## 8. Ratings & Reputation (SOP-22)

`ratings.py`: `GET /v1/ratings/pending`, `POST /ratings`, `GET /mine`, `/given`,
`POST /{id}/reply`. One rating per completed transaction; replies public.
Admin: moderate/remove abusive ratings (`DELETE /v1/admin/ratings/{id}`).

## 9. Uploads & Files

`uploads.py`: `POST /v1/uploads` (multipart) → URLs. Dev serves from `/local-uploads`
(`backend/app/main.py` + `services/storage.py`); prod uses signed URLs. Used by KYC,
listings, diary, POD, claims, chat, course media (entitlement-gated per SOP-27).

## 10. Support, FAQ & AI Chatbot (SOP-12)

**Operational flow:** `/support` → FAQ / ticket / **Kisan Mitra** AI chat (text + voice,
multilingual — Gemini-class LLM + rule-based agronomy engine per SOP-12) → unresolved
queries escalate to a **human expert (KVK agronomist) handoff** with SLA tracking.

**Execution flow:** `support.py` (`POST /v1/support/ask`), `faq.py`, `chatbot.py`.
**Admin:** transcript search (`GET /v1/admin/chatbot/transcripts`), handoff queue +
assignment (`/v1/admin/chatbot/handoffs`, `/{id}/assign`), prompt/config management
(`PUT /v1/admin/chatbot/prompt-config`).

## 11. Growth: Referrals, Coins, Ads, Billing (SOP-22)

- **Referrals:** `GET /v1/referrals(/summary)`, `POST /invite` — **+100 AgriCoins**
  attribution; admin fraud detection (`GET /v1/admin/referrals/audit` — device farms,
  duplicate numbers).
- **Gamification / Krushi Ratna:** progression **tiers 1–5**; AgriCoins ledger
  (`GET /v1/gamification/status`, `/ledger`, `/rewards`, `POST /redeem`, `/leaderboard`);
  admin manages rewards-store inventory and earn rates, monitors mint/burn.
- **Ads:** `ads.py` self-serve campaigns + existing **admin approval flow**; beacons for
  impressions/clicks.
- **Billing/Subscriptions:** `billing.py` plans (Pro gates); admin plan management.

## 12. Account & App Plumbing

- Profile/settings/consents: `PUT /v1/users/me`, `GET/PUT /me/settings`,
  `GET/PUT /me/consents`, `DELETE /me`; addresses CRUD (`addresses.py`); UI `/profile`,
  `/settings`, `/profile/addresses`.
- Saved items `/saved`; privacy rails (`privacy.py`); offline sync (`sync.py`); deep links
  (`DeepLinkRedirect.tsx`); public sanitized trip tracking `/track/:token`.
- **App config & version gates (SOP-26):** `GET/PUT /v1/admin/app-config` —
  minSupportedVersion + per-persona/district feature flags without redeployment;
  UGC moderation queue (`GET /v1/admin/reports`, `POST /reports/{id}/resolve`).

## 13. Internationalization

`website/src/lib/i18n.ts` — 9 Indian languages; toggle in Settings; UAT requires onboarding
+ one core flow per persona in हिन्दी. Lease agreements are generated in Marathi/Hindi
(SOP-10); courses carry a language field (SOP-27).

## 14. Error & Validation Contract

All API errors: `{"error": {"code", "message", "fieldErrors"}}` (global handlers in
`backend/app/main.py`); 422 field errors from Pydantic models (`backend/app/models/`).
Admin endpoints return the same envelope with `401/403/404/422` codes (SOP conventions §6).
