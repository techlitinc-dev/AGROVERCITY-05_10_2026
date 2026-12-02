# Common Features — Shared by All Personas

Every persona cockpit is built on the same shared rails. This document covers the features
that are **persona-agnostic**: one implementation, used everywhere. Persona docs reference
this file instead of repeating these flows.

| At a glance | |
|---|---|
| Frontend | `website/src/views/shared/`, `website/src/views/auth/`, `website/src/components/` |
| Routers | `auth`, `registration`, `users`, `kyc`, `notifications`, `chat`, `calls`, `payments`, `orders`, `bank_accounts`, `addresses`, `uploads`, `ratings`, `support`, `chatbot`, `faq`, `referrals`, `gamification`, `ads`, `billing`, `privacy`, `sync` |

## 1. Authentication & Sessions

**Operational flow:** enter phone → receive OTP → verify → (new user) register + onboarding,
(existing user) MPIN / quick-login / biometric. Manage active sessions; log out.

**Implementation** (`backend/app/routers/auth.py`, `/v1/auth`):
`POST /check` (phone known?), `/otp/send` (dev returns OTP in response), `/otp/verify`,
`/login` (phone+MPIN), `/register`, `/onboard`, `/firebase-verify`, `/refresh` (token
pair), `/mpin/set|verify|reset`, `/biometric/register` + `/biometric`,
`/quick-login`, `GET /sessions`, `DELETE /sessions/{jti}`, `/logout`.
Registration continuation: `registration.py` (`POST /v1/auth/registration/profile`,
`/complete`).
Backend verification: Firebase Admin `verify_id_token` in `backend/app/core/deps.py`.

## 2. Multi-Persona Profiles (one account, many roles)

**Operational flow:** a user can link several personas to one phone account, switch the
active persona (Profile Switch page), hide/show personas, set a primary.

**Implementation** (`users.py`): `POST /v1/users/me/profiles`,
`POST /me/profiles/{type}/activate`, `PUT /me/profiles/{type}/primary`,
`PUT /me/profiles/{type}/visibility`, `GET /me/profiles`,
`DELETE /me/profiles/{type}`, `GET /me/dashboard/{profile_type}`,
`PUT /me/persona-setup`. Canonical persona registry + alias normalization:
`website/src/lib/personas.ts`; per-persona home redirects via `personaHome()`.

## 3. KYC (identity verification)

**Operational flow:** open `/kyc` → start a case or an Aadhaar/DigiLocker-style session →
complete OTP verification or upload documents → status pending → **[ADMIN]** approves/
rejects → verified badge unlocks payouts and public listings.

**Implementation** (`kyc.py`, `/v1/kyc`): document-case flow — `POST /cases`,
`POST /cases/{id}/docs/{docId}/upload`, `GET /status`, `GET /me`; session flow —
`POST /sessions`, `GET /sessions/{id}`, `/sessions/{id}/aadhaar-otp`,
`/aadhaar-verify`, `/refresh`, `/documents`, OAuth callback `/sessions/oauth/callback`.
Frontend: `views/auth/KycCallbackPage.tsx`, `MockDigiLockerPage.tsx` (dev),
`views/shared/KycCasePage.tsx`.

## 4. Notifications

**Operational flow:** bell icon → inbox (`/notifications`); mark read; per-channel
preferences; push to registered devices.

**Implementation** (`notifications.py`): `GET /v1/notifications`, `POST /read`,
`POST /{id}/read`, `PUT /read-all`, `GET/PUT /preferences`; device tokens via
`users.devices_router` (`POST /v1/devices`, `DELETE /devices/{token_hash}`).
All persona docs list the events each persona receives; delivery = in-app + FCM.

## 5. Chat & Calls

**Operational flow:** every deal/booking/order can open a chat room (`/chat`); direct
messages between connected users; voice/video call hooks.

**Implementation** (`chat.py`): `GET /v1/chat/rooms(/​{id})`, `POST /direct`,
`GET/POST /rooms/{id}/messages`, `POST /rooms/{id}/read`; `calls.py` for call signalling.
Domain routers expose room shortcuts (e.g. `GET /v1/purchases/{id}/chat-room`).

## 6. Payments, Orders & Escrow

**Operational flow:** pay via Razorpay (UPI/cards) at checkout; platform **escrow** holds
funds on marketplace purchases until delivery/QC; refunds on cancellation; receipts/invoices
as PDF.

**Implementation:**
- Generic: `payments.py` — `POST /v1/payments/order`, `/verify`, `/{id}/refund`,
  `/refund-request`, `/webhook` (Razorpay), `GET /transactions`, `/{id}/receipt.pdf`.
- Orders: `orders.py` — `POST /v1/orders`, `GET /orders(/​{id})`, `/pay`, `/cancel`,
  `/reorder`, `/invoice.pdf`, Razorpay `/payments/razorpay/order|verify|refund`,
  BNPL schedule `GET /orders/{id}/bnpl-schedule`; tracking/returns in
  `order_tracking.py` (`GET /orders/{id}/timeline`, `POST /orders/{id}/return`).
- Escrow (produce trade): `purchase_settlement.py` — see
  [03_agri_vyapari.md](03_agri_vyapari.md) §4.4.
- Platform commission is deducted at release time; settlement holds are admin-controlled
  (`settlements.py`).

## 7. Bank Accounts & Payouts

`bank_accounts.py`: `GET/POST /v1/bank-accounts`, `POST /{id}/verify` (penny-drop),
`/set-primary`, `DELETE /{id}`. UI: `/bank-accounts` (shared) and persona shortcuts
(e.g. `/farmer/bank-accounts`). Payouts only go to **verified** accounts.

## 8. Ratings & Reputation

`ratings.py`: `GET /v1/ratings/pending`, `POST /ratings`, `GET /mine`, `/given`,
`POST /{id}/reply`. One rating per completed transaction; both sides rate; replies are
public. UI: `/ratings` (Ratings Center) + per-persona rating views.

## 9. Uploads & Files

`uploads.py`: `POST /v1/uploads` (multipart) → file URLs. In dev, files are served from
`/local-uploads` (see `backend/app/main.py` mount + `services/storage.py`); in prod, signed
URLs. Used by KYC, listings, diary photos, POD, damage claims, chat attachments.

## 10. Support, FAQ & Chatbot

`support.py` (`POST /v1/support/ask`), `faq.py`, `chatbot.py` (Kisan Mitra assistant, typed
+ voice, English/हिन्दी). UI: `/support` (Support Center).

## 11. Growth: Referrals, Coins, Ads, Billing

- **Referrals** (`referrals.py`): `GET /v1/referrals(/summary)`, `POST /invite` — Refer &
  Earn pages per persona.
- **Gamification** (`gamification.py`): Krushi Ratna coins — `GET /status`, `/ledger`,
  `/rewards`, `POST /redeem`, `/leaderboard`; UI `/farmer/coins`, `/seller/coins`.
- **Ads** (`ads.py`): self-serve promotions — `POST /v1/ads`, `/mine`, analytics,
  impression/click beacons; UI `/ads` and persona ad pages.
- **Billing/Subscription** (`billing.py`): platform plans (Pro gates, e.g. transporter
  analytics) — admin side via `billing.admin_router`.

## 12. Account & App Plumbing

- **Profile/settings:** `PUT /v1/users/me`, `GET/PUT /me/settings`, consents
  (`GET/PUT /me/consents`), farm boundary, account deletion (`DELETE /me`); UI `/profile`,
  `/settings`, `/profile/addresses` (`addresses.py` CRUD).
- **Saved items:** `/saved` page; domain save rails (saved markets, saved listings…).
- **Privacy:** `privacy.py` (data export/consent rails).
- **Sync:** `sync.py` — offline/mobile sync endpoints.
- **Deep links:** `views/shared/DeepLinkRedirect.tsx` maps shared URLs to persona homes.
- **Public tracking:** `/track/:token` (`TrackDeliveryView`) — sanitized live-trip view.

## 13. Internationalization (i18n)

`website/src/lib/i18n.ts` — 9 Indian languages; language toggle in Settings; UAT requires
running onboarding + one core flow in हिन्दी for every persona.

## 14. Error & Validation Contract (developer note)

All API errors use one envelope: `{"error": {"code", "message", "fieldErrors"}}`
(global handlers in `backend/app/main.py`). Frontend forms map `fieldErrors` onto inputs;
422 validation errors are produced automatically by Pydantic models in
`backend/app/models/`.
