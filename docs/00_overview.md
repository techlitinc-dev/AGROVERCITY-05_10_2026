# Agrovercity — Platform Overview & Implementation Flow

_Audience: developers and product/ops reviewers. This is the entry point of the `docs/` set —
read this first, then the per-persona files._

## 1. What Agrovercity is

Agrovercity (Kisan Setu) is a multi-persona agricultural platform: **one codebase serving
role-specific "cockpits"** — farmer, transporter, trader, landowner, equipment owner, milk
vendor, women entrepreneurs, instructors, and market sellers — on top of shared infrastructure
for authentication, KYC, escrow payments, chat, ratings, notifications, and AI assistance.

The platform is a two-sided marketplace at its core: producers (farmers, landlords, equipment
owners, women SHGs, milk vendors) publish supply; buyers (vyaparis, market sellers, customers,
dairy managers) publish demand; the platform brokers discovery, negotiation, contracts, escrow
settlement, logistics, and dispute resolution between them.

## 2. Repository layout

| Path | Purpose |
|---|---|
| `website/` | Main user-facing web app (React 18 + Vite 5 + TypeScript + Tailwind, port **5173**) |
| `backend/` | FastAPI + Google Firestore API (Python, port **8000**, docs at `/docs`) |
| `superadmin/` | Platform-operations console, separate Vite/React app (port **5174**) |
| `manual_test/` | Manual UAT scripts per persona (roleplay style) |
| `e2e/`, `playwright-scripts/` | Playwright end-to-end suites |
| `sim/` | Persona-flow simulation harness |
| `run.sh` / `install.sh` | One-command dev startup (backend + website + superadmin) |
| `scripts/ensure-up.sh` | Cron watchdog that keeps the backend (:8000) alive |

## 3. The 9 finalized personas

Canonical registry: `website/src/lib/personas.ts` (`ALL_PERSONAS`, `PERSONA_HOME`,
`PERSONA_ALIASES`). Each user account can hold **multiple linked persona profiles** and switch
between them (Profile Switch page).

| # | Persona id | Label | Home route | Doc |
|---|---|---|---|---|
| 1 | `farmer` | Farmer / Kisan 🌾 | `/farmer` | [01_farmer.md](01_farmer.md) |
| 2 | `transporter` | Transporter / Gadi 🚚 | `/transporter` | [02_transporter.md](02_transporter.md) |
| 3 | `seller` | Agri Vyapari 🏪 | `/seller` | [03_agri_vyapari.md](03_agri_vyapari.md) |
| 4 | `agriMarketSeller` | Agri Market Seller 🛍️ | `/agriMarketSeller` | [04_agri_market_seller.md](04_agri_market_seller.md) |
| 5 | `equipmentOwner` | Equipment Owner 🚜 | `/equipment` | [05_equipment_owner.md](05_equipment_owner.md) |
| 6 | `landlord` | Farm Landlord 🏡 | `/landlord` | [06_farm_landlord.md](06_farm_landlord.md) |
| 7 | `instructor` | Gurukul Instructor 🎓 | `/instructor` | [07_gurukul_instructor.md](07_gurukul_instructor.md) |
| 8 | `milkSeller` | Milk Vendor / Doodh Vala 🫗 | `/milkSeller` | [08_milk_vendor.md](08_milk_vendor.md) |
| 9 | `womenHub` | Women Hub / Mahila Gruh Udyog 🪔 | `/womenHub` | [09_women_hub.md](09_women_hub.md) |

Shared features used by every persona are documented in
[10_common_features.md](10_common_features.md); the operations console in
[11_superadmin.md](11_superadmin.md).

### Specification sources (instruction files)

Every doc in this set is written against the project's instruction/spec files — the
**operational flows** (step-by-step user journeys, exact statuses and fields) and
**execution flows** (endpoints, collections, business rules) come from these sources,
cross-checked against the live code:

| Doc | Instruction source(s) |
|---|---|
| 01 Farmer | SOP-04 (mandi), SOP-05 (lots), SOP-11 (AI advisory), SOP-13 (diary/P&L), SOP-14 (banking/credit), SOP-15 (PMFBY insurance), SOP-16 (land records) |
| 02 Transporter | SOP-08 (transport & fleet), SOP-25 (settlements) |
| 03 Agri Vyapari | SOP-04, SOP-05, SOP-07 (contracts & escrow), SOP-25 |
| 04 Agri Market Seller | **`agrisellerinstructions.md`** (root; from `Agri_market_seller 21 nov.xlsx`, Sr. 1–27) + SOP-06 |
| 05 Equipment Owner | SOP-09 (Yantra slots), SOP-25 |
| 06 Farm Landlord | SOP-10 (leasing & disputes), SOP-16 |
| 07 Gurukul Instructor | SOP-27 (courses & podcasts), SOP-20 (content CMS) |
| 08 Milk Vendor | SOP-19 (livestock, dairy & vet network) |
| 09 Women Hub | **`womeninstructions.md`** (root; from `womenhub 21nov.xlsx`, Part A Sr. 1–23 + Part B Sr. 1–6) + SOP-24 |
| 10 Common Features | SOP-01, SOP-02, SOP-03, SOP-12, SOP-22, SOP-25, SOP-26 |
| 11 Superadmin | **`backup/superadmin-instructions.md`** (master, 27 modules) + all `backup/docs/superadmin-instructions/NN-*.md` |

"SOP-NN" = `backup/docs/superadmin-instructions/NN-*.md`. Where a spec marks a capability
as admin-side or not-yet-built, the persona docs say so explicitly.

> The v2 persona ids (broker, vet, fpoManager, dairyManager, exporter, directBuyer,
> bankManager, insuranceProvider, coldStorageProvider, gaushalaManager, nursery) have
> been removed from the web app and backend persona registries. Shared endpoints used
> by the 9 finalized personas (demands, contracts, livestock, post-harvest, finance)
> remain unchanged.

## 4. Architecture at a glance

```
Browser (React SPA, :5173)
   │  axios calls to /v1/*  (dev: Vite proxy → :8000)
   ▼
FastAPI app (backend/app/main.py, :8000)
   │  middlewares: Firestore-usage telemetry → App Check (non-dev) → CORS
   │  routers: ~110 modules, all mounted under /v1
   │  auth: Firebase ID token verified in app/core/deps.py (verify_id_token)
   ▼
Services layer (backend/app/services/*)  →  Firestore (via app/core/db.py helpers)
   │
   ├─ external: Razorpay (payments), Firebase Auth/FCM, SMS/OTP, AI providers, gov mandi feed
```

**Request lifecycle (implementation flow of any feature):**

1. A view in `website/src/views/<domain>/` calls a typed client function in
   `website/src/lib/api/` (axios instance, bearer token from the zustand auth store).
2. In dev, Vite proxies `/v1/*` to `http://localhost:8000` (see `website/vite.config.ts`).
3. FastAPI routes the call to a router in `backend/app/routers/<module>.py`
   (all mounted with `prefix="/v1"` in `backend/app/main.py`).
4. The router validates the payload (Pydantic models in `backend/app/models/`), resolves the
   current user via `app/core/deps.py` (Firebase `verify_id_token`), enforces persona/ownership
   checks, and delegates business logic to `backend/app/services/`.
5. Services read/write Firestore through the helpers in `backend/app/core/db.py`
   (`get_db()`), which also count billed reads/writes for the telemetry middleware.
6. Side effects: notifications (`services/notifications*`), chat room creation, payment/escrow
   ledger entries, ratings hooks, FCM pushes to registered devices.
7. Errors always return the envelope `{"error": {"code", "message", "fieldErrors"}}` —
   enforced by the global exception handlers in `main.py`.

## 5. Authentication & session flow (all personas)

1. `POST /v1/auth/otp/send` → OTP (in dev the OTP is returned in the response for testing).
2. `POST /v1/auth/otp/verify` or `POST /v1/auth/login` (phone + MPIN) → token pair.
3. New users complete onboarding: `POST /v1/auth/register`, then
   `POST /v1/auth/registration/profile` + `/complete` (persona selection, basics).
4. Returning users: `POST /v1/auth/mpin/verify`, `/quick-login`, or biometric
   (`/auth/biometric/register`, `/auth/biometric`).
5. Sessions are listable/revocable: `GET /v1/auth/sessions`, `DELETE /v1/auth/sessions/{jti}`.
6. Frontend guards: `views/auth/` (Login, Register, ProfileSwitch, KycCallback) + route
   wrappers in `AppShell`; persona home redirects come from `personaHome()`.

## 6. Cross-persona marketplace loops (the platform's "why")

These are the end-to-end value chains that connect the personas:

1. **Produce trade loop** — Farmer posts a **lot** → Vyapari browses and makes an **offer** →
   farmer accepts → **purchase** created → buyer funds **escrow** → pickup/dispatch/deliver →
   handover OTP + QC → escrow released to farmer minus commission → both sides rate.
2. **Logistics loop** — Farmer/vyapari creates a **transport booking** (or posts a **load**) →
   Transporter accepts or bids/counters → trip execution with live location → **POD OTP** +
   digital **bilty** → settlement to transporter wallet.
3. **Land loop** — Landlord publishes a **listing** → farmer sends a **lease request** →
   counter/accept → **lease + agreement PDF** → rent collection, renewals, harvest
   declarations, termination/handover.
4. **Equipment loop** — Equipment owner lists a **machine** with pricing rules → farmer checks
   slots, books (or posts an equipment **demand post**) → owner approves/counters → job
   execution + check-in → settlement minus commission; damage-claim flow on disputes.
5. **Dairy loop** — Milk vendor manages **clients** (households/businesses), punches daily
   **deliveries**, generates monthly **bills** (shareable via public link), records payments.
   (Farmer-side milk pours go through the dairy hub to dairy managers.)
6. **Women enterprise loop** — Women Hub business lists **products** → buyers send
   **enquiries**/orders → owner updates order status → income tracker + garden planner for
   the household economy.
7. **Knowledge loop** — Instructor builds **courses**/batches → learners enroll/purchase →
   sessions, attendance, assignments → certificates (verifiable) → instructor earnings minus
   commission.
8. **Retail loop (e-market)** — Agri Market Seller runs a **shop**: products, stock,
   quotations, coupons → customers order → dispatch → earnings/reports; reviews loop back.

Every loop ends in the same shared rails: notifications, chat, ratings, escrow/settlement
ledger, and the superadmin's moderation/settlement console.

## 7. Shared platform services (used by all personas)

| Capability | Backend routers | UI |
|---|---|---|
| Auth (OTP/MPIN/biometric/sessions) | `auth`, `registration` | `views/auth/*` |
| Multi-persona profiles | `users` (`/users/me/profiles*`) | Profile Switch, Settings |
| KYC | `kyc` (cases + DigiLocker-style sessions) | `/kyc`, KycCasePage |
| Notifications + push devices | `notifications`, `users.devices_router` | `/notifications` |
| Chat & calls | `chat`, `calls` | `/chat` |
| Payments / escrow / refunds | `payments`, `orders` (Razorpay), `purchase_settlement` | checkout flows |
| Bank accounts (penny-drop verify) | `bank_accounts` | `/bank-accounts` |
| Ratings & reputation | `ratings` | `/ratings` |
| Uploads (images/docs) | `uploads` (local store in dev, `/local-uploads`) | everywhere |
| Support & chatbot | `support`, `chatbot`, `faq` | `/support` |
| Referrals & coins | `referrals`, `gamification` | `/farmer/referrals`, coins pages |
| Ads / promotions | `ads` | `/ads` |
| i18n | — | `website/src/lib/i18n.ts` (9 Indian languages) |

Details: [10_common_features.md](10_common_features.md).

## 8. Superadmin (operations plane)

A separate React app (`superadmin/`, port 5174) talks to the same backend through `admin*`
routers (`/v1/admin/...` and `/api/v1/admin/...`): user & persona management, KYC approvals,
lot/content moderation, settlement holds & releases, per-persona admin desks (transporter,
vyapari, women hub, milk vendor, gurukul, land), AI-run inspection, RBAC. Persona flows that
need admin action are marked **[ADMIN]** in the persona docs. Details:
[11_superadmin.md](11_superadmin.md).

**Platform-wide guardrails (from the SOP specs, apply to every module):**

1. Admin RBAC tiers — `superadmin`, `compliance_officer`, `finance_admin`,
   `agronomist/scientist`, `operations_lead`, `content_moderator`.
2. Immutable `audit_logs` on every admin state mutation (admin id, action, reason,
   previous/new state, IP, timestamp); destructive actions need a mandatory reason.
3. Payouts above **₹50,000 require dual-admin sign-off**.
4. DPDP compliance — Aadhaar only displayed masked (XXXX-XXXX-1234).
5. Domain collections are soft-delete enabled and audit-logged.
6. Commission schedule (configurable): **Transporter 10% · Equipment 12% · Broker/trade 2%**
   (course sales 10%), settled via nightly batches → RazorpayX/NEFT.

## 9. Running the stack (dev)

```bash
./run.sh            # backend :8000 (uvicorn --reload) + website :5173 + superadmin :5174
./run.sh prod       # builds both frontends, serves via vite preview
```

- API docs: `http://<host>:8000/docs` (Swagger, generated from the routers).
- Logs: `logs/backend.log`, `logs/website.log`, `logs/superadmin.log`.
- Backend seeds (demo content) are **disabled by default**; set `AGROV_ENABLE_DEV_SEEDS=1` to
  enable (see `startup()` in `backend/app/main.py`).
- Dev OTP: the OTP is returned in the API response (SMS provider not wired in dev).
- A cron watchdog (`scripts/ensure-up.sh`, every 5 min) restarts the backend if port 8000 dies.

## 10. Document index

| File | Contents |
|---|---|
| [01_farmer.md](01_farmer.md) | Farmer cockpit: crops, advisory, mandi, selling, transport, finance |
| [02_transporter.md](02_transporter.md) | Fleet, job inbox, trips, POD/bilty, loads board, settlements |
| [03_agri_vyapari.md](03_agri_vyapari.md) | Trader desk: rates, lots, procurement, escrow purchases, POS, settlements |
| [04_agri_market_seller.md](04_agri_market_seller.md) | E-market shop: products, stock, orders, enquiries, quotations, coupons |
| [05_equipment_owner.md](05_equipment_owner.md) | Machines, pricing rules, bookings, execution, damage claims, ROI |
| [06_farm_landlord.md](06_farm_landlord.md) | Plots, listings, leases, rent, renewals, profit dashboard |
| [07_gurukul_instructor.md](07_gurukul_instructor.md) | Courses, batches, attendance, assignments, certificates, earnings |
| [08_milk_vendor.md](08_milk_vendor.md) | Clients, daily delivery punch, billing, payments, public bill links |
| [09_women_hub.md](09_women_hub.md) | Businesses, products, orders, customers, income, garden planner |
| [10_common_features.md](10_common_features.md) | Auth, KYC, notifications, chat, payments, ratings, support… |
| [11_superadmin.md](11_superadmin.md) | Admin console, approvals, moderation, settlements, RBAC |
