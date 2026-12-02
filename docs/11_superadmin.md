# Superadmin — Platform Operations Console

| At a glance | |
|---|---|
| App | `superadmin/` — separate Vite + React app, port **5174** |
| Views | `superadmin/src/views/` (16 consoles) |
| Backend | `admin*` routers under `/v1/admin/...` (and `/api/v1/admin/...` aliases) |
| Access | superadmin account only (RBAC); seeded manually (`seed_superadmin`, phone `+919000000001`) |

The superadmin is **not a marketplace persona** — it is the operations plane. Persona docs
mark admin-dependent steps as **[ADMIN]**; this file is where those steps live.

## 1. Consoles (frontend views)

| View | Responsibility |
|---|---|
| `OverviewView` | platform KPIs, health, queues |
| `UsersPanel` / `RbacView` | user management, roles & permissions |
| `FarmerView`, `FarmerPagesManagementView` | farmer accounts, farmer-module content |
| `TransporterView` | transporter desk: vehicles, compliance, bookings oversight |
| `VyapariView` | vyapari desk: rates, purchases, settlements |
| `LandlordView` | land listings, document verification |
| `EquipmentView` | machines, damage claims |
| `GurukulAdminView` | instructors, courses, credentials |
| `NurseryView`, `LivestockHubView`, `FpoHubView`, `ColdStorageView` | v2 verticals |
| `BankingInsuranceView` | loans queue, insurance policies/claims |
| `TradeDeskView` | trade moderation (lots, demands, deals) |

## 2. Admin API surface (backend)

Mounted in `backend/app/main.py`:

- **Core/console:** `admin` (`/v1/admin`), `admin_console`, `admin_copilot` (AI ops
  assistant), `admin_ai_runs` (inspect AI job runs).
- **SOP suite** (`admin_sop_*`): `users`, `farmers` (+ farmer-modules), `trade`,
  `logistics`, `farm`, `finance`, `org`, `economy`, `platform` (+ threads), `chatbot` —
  mounted under `/v1/admin/<area>` with `/api/v1/admin/...` aliases.
- **Per-persona desks:** `admin_transporter` (`/v1/admin/transport`),
  `admin_vyapari` (`/v1/admin/vyapari`), `admin_women_hub` (`/v1/admin/women-hub`),
  `admin_milk_vendor` (`/v1/admin/milk-vendor`), `admin_gurukul` (`/v1/admin/gurukul`),
  `admin_land`, `admin_land_docs` (7/12 document review).
- **Content & config:** `admin_schemes`, `admin_climate`, `admin_diary`,
  `admin_tree_plantations`, `admin_ratings`, `admin_referrals`, `admin_saved`.
- **Embedded admin routers in domain modules:**
  - `pickup.admin_router` — pickup agents CRUD (`/v1/admin/pickup-agents`)
  - `nursery.admin_router`, `billing.admin_router` (subscription plans)
  - `equipment_owner` — `GET /v1/admin/equipment/damage-claims`
  - `insurance_claims` — `POST /v1/admin/insurance/claim-payout-approvals/{id}/approve`
  - `settlements` — `POST /v1/settlements/holds/{lineId}/release | /reject`

## 3. Key operational flows (where personas wait on admin)

### 3.1 KYC approval
Persona submits KYC (case or Aadhaar session) → appears in admin queue → admin reviews
documents → **approve** (verified badge; unlocks payouts/listings) or **reject** with
reason → user notified. Rails: `kyc.py` user side; admin review in the SOP users/farmers
desks.

### 3.2 Marketplace moderation (lots & content)
Farmer submits a lot for review → admin approves (lot goes live) or rejects with reason
(farmer fixes & resubmits). Same pattern for women-hub businesses, land listings, ads and
other public content. Rails: `lots.py` (`submit-for-review`), `admin_sop_trade`,
per-persona admin desks.

### 3.3 Settlements & holds
Money released from escrow flows through settlement lines; admin can **hold** a line
(dispute, fraud check) and later **release** or **reject** it. Rails: `settlements.py`
(`GET /v1/settlements/holds`, `POST .../release`, `.../reject`) + finance SOP desk.
Insurance claim payouts need an explicit admin approval
(`insurance_claims.py` payout-approval endpoint).

### 3.4 Dispute & claims oversight
Purchase disputes (escrow frozen), equipment **damage claims**, transport damage/breakdown —
admin monitors and arbitrates. Rails: `purchases.py` disputes, `admin/equipment/damage-claims`,
SOP logistics/finance desks.

### 3.5 Fleet & agents
Pickup agents (order pickup network) are admin-managed: `GET/POST/PATCH
/v1/admin/pickup-agents` (`pickup.py`).

### 3.6 RBAC & platform config
Admin users, roles and permissions (`RbacView`); app config/feature flags (`app_config`),
AI provider config (`ai_power`, `admin_copilot`), content (news, FAQ, schemes, courses
seed).

## 4. Notification & audit behavior

Every admin decision (KYC, moderation, holds, payout approvals) generates a user
notification and an audit trail entry visible in the relevant admin desk. Admin actions are
the only writes that can move another user's entity across a status boundary (approve,
reject, hold, release, suspend).

## 5. Running it

```bash
cd superadmin && pnpm dev --host 0.0.0.0 --port 5174   # or ./run.sh from repo root
```

> Known issue (as of 2026-12): `superadmin` fails to start when `@vitejs/plugin-react@4.7.x`
> is installed with Vite 5 (`createFilter` export missing). Fix by pinning
> `@vitejs/plugin-react` to `4.3.4` in `superadmin/package.json` (or upgrading Vite to 6),
> then `pnpm install`.
