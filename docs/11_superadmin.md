# Superadmin — Platform Operations Console

| At a glance | |
|---|---|
| App | `superadmin/` — Vite + React console, port **5174** |
| Views | `superadmin/src/views/` (16 consoles) |
| Backend | `admin*` routers under `/v1/admin/...` (and `/api/v1/admin/...` aliases) |
| Access | Firebase ID token with `admin: true` custom claim; role tiers below |
| Spec sources | **`backup/superadmin-instructions.md`** (master blueprint, 27 modules) + **`backup/docs/superadmin-instructions/01…27-*.md`** (per-module SOPs) |

The superadmin is **not a marketplace persona** — it is the central governance, operations,
compliance, and financial-clearance plane. Persona docs mark admin-dependent steps as
**[ADMIN]**; this file is where those steps live.

## 1. Mission (per the master spec)

Equip platform operators, agronomists, compliance officers, and financial administrators to
**oversee, audit, and regulate** every transaction, user, and content item across the
persona ecosystem — with the guarantee that *no feature, workflow, or entity is left
unmanaged* (all 27 modules covered).

## 2. RBAC role tiers (SOP §2.1)

| Role | Scope |
|---|---|
| `superadmin` | unrestricted — all modules, config, secrets, overrides |
| `compliance_officer` | KYC approval, legal docs, fraud investigation, lockouts, disputes |
| `finance_admin` | bank verification, settlement clearance, payouts, refunds, loan underwriting |
| `agronomist` / `scientist` | AI disease-model review, soil-test validation, pest alerts, advisory publishing |
| `operations_lead` | fleet, equipment slot arbitration, cold storage, mandi rate moderation |
| `content_moderator` | Gyan hub, live channels, workshops, chat moderation, user reports |

## 3. UI & security standards (SOP §2.2–2.3)

1. **Metric KPI banners** on every screen (pending approvals, volume, dispute rate).
2. **Universal filterable data grid** — search (ID/phone/name/district/date), status chips,
   server-side pagination, sorting, bulk-selection approvals.
3. **Detail drawer** — slide-over with entity JSON, audit history, documents; table state
   preserved.
4. **Two-step safeguards** — destructive actions (bans, payment releases, cancellations)
   need a confirmation modal with **mandatory reason + admin MPIN**.
5. **Immutable audit trail** — every state mutation writes `audit_logs`
   (`adminId`, `module`, `action`, `targetId`, `previousState`, `newState`, `reason`,
   `timestamp`, `ipAddress`).
6. **Session security** — 15-minute inactivity timeout; JWTs IP-bound and revoked on logout.
7. **DPDP compliance** — Aadhaar only ever displayed masked (XXXX-XXXX-1234); consent
   records auditable.

## 4. Master module directory (27 modules)

| # | Module | Roles | Key collections | Core admin capability |
|---|---|---|---|---|
| 01 | Auth, RBAC, Sessions | superadmin, compliance | `users`, `auth_tokens`, `devices` | search users; force MPIN reset; revoke sessions; suspend |
| 02 | Users & Multi-Persona | superadmin, ops | `users`, `role_profiles` | persona filters; link/unlink personas; farm-map view; roster export |
| 03 | KYC & Document Vault | superadmin, ops | `vault_documents`, `kyc_verifications` | verification queue; OCR compare; approve/reject(reason); masking checks |
| 04 | Mandi Rates & Approvals | finance, ops | `mandi_prices`, `vyapari_rates`, `mandi_history` | rate approval queue (±15% band); Agmarknet sync; manual override |
| 05 | Produce Lots & B2B | finance, ops | `market_lots`, `deals`, `procurements`, `buyer_ledgers` | lot audit; force status; weighbridge verification; procurement audit |
| 06 | Marketplace, Orders & Payments | finance, ops | `products`, `orders`, `cart`, `addresses`, `reviews`, `payments` | catalog CMS; QR certificates; order monitor; Razorpay refunds; review moderation |
| 07 | Buyer Contracts & Price Locks | finance, ops | `buyer_contracts`, `contract_acceptances` | onboard institutional buyers; publish contracts; arbitration; escrow monitor |
| 08 | Transport & Fleet | ops | `vehicles`, `transport_bookings`, `transporter_settlements` | verify RC/insurance/fitness; live dispatch map; fare bands; POD audit before payout |
| 09 | Equipment & Yantra Slots | ops | `equipment`, `equipment_slots`, `equipment_bookings` | verify machinery papers; 4-hr slot/max-2-day rule; force-cancel w/ refund; damage claims |
| 10 | Land Leasing | superadmin, ops | `land_plots`, `land_leases`, `land_lease_payments`, `land_listings`, `lease_requests` | audit listings vs 7/12; inspect agreements; mediate; arbitrated termination |
| 11 | AI Advisory & Pest Radar | agronomist | `advisory_scans`, `pest_alerts`, `soil_tests` | scan accuracy audit; geofenced pest broadcasts; soil-result upload; NPK config |
| 12 | Chatbot & Expert Handoff | agronomist | `chatbot_sessions/messages`, `expert_tickets` | transcript monitor; handoff triage w/ SLA; prompt config |
| 13 | Farm Diary & P&L | superadmin, ops | `farm_diary_entries`, `crop_pnl` | expenditure trends; AgriCoins integrity; break-even benchmark calibration |
| 14 | Banking, Credit & KCC | finance, compliance | `bank_accounts`, `loan_applications`, `kcc_records` | penny-drop audit/override; loan underwriting queue; masking compliance |
| 15 | Crop Insurance (PMFBY) | finance, compliance | `insurance_policies`, `insurance_claims`, `insurance_rates` | claim desk; surveyor assignment; DBT payout w/ txn id; seasonal rates |
| 16 | Land Records (7/12 & 8A) | agronomist | `land_records_712`, `imported_records` | portal gateway health; cache seeding; import audit |
| 17 | Water & Irrigation | agronomist | `water_schedules`, `cgwb_stations`, `canal_schedules` | canal rotation slots; station data |
| 18 | FPO & Procurement Pools | ops | `fpos`, `fpo_pools`, `fpo_pool_members` | verify ROC/Nabard/SFAC registration; pool monitor |
| 19 | Livestock, Dairy & Vets | superadmin, ops | `gaushalas`, `vets`, `dairy_*`, `payment_batches`, `appointments`, `prescriptions` | vet verification (B.V.Sc/council); 80G certs; FAT/SNF charts; batch oversight |
| 20 | Content CMS & Live Media | content_moderator | `agri_news`, `agri_channels`, `workshops` | publish/schedule news; RTMP/HLS channels; workshop seats; chat moderation |
| 21 | Agroforestry & Saplings | agronomist | `tree_articles`, `ngos`, `biofuel_trees` | verify NGOs/nurseries; sapling request approvals |
| 22 | Gamification & Referrals | content_moderator | `gamification_status`, `agri_coins_ledger`, `reward_coupons` | mint/burn monitor; rewards store; referral fraud detection; rating moderation |
| 23 | Climate & Cold Storage | ops | `cold_storages`, `cold_storage_bookings`, `climate_varieties` | facility directory (MT, temp ranges, rates); booking monitor |
| 24 | Women & SHGs | content_moderator | `women_shgs`, `shg_deposits`, `home_enterprises` | SHG registration verification; federation linkage; enterprise oversight |
| 25 | Settlements & Cron Jobs | finance, ops | `settlements`, `transporter_payouts`, `seller_payouts` | daily batch review; approve payouts (RazorpayX/NEFT); commission config (10/12/2%); cron monitor |
| 26 | System Config & Moderation | superadmin, compliance | `app_config`, `broadcasts`, `user_reports` | version gates; feature flags; targeted FCM broadcast; UGC moderation; health/Sentry |
| 27 | Instructor Courses & Podcasts | superadmin, compliance | `courses`, `course_purchases`, `role_profiles` | review queue (publish/reject w/ reason); feature toggle; GMV & commission report |

Per-module detail: `backup/docs/superadmin-instructions/NN-*.md` (each covers scope,
collections, capabilities, screen architecture, admin endpoints, guardrails).

## 5. Current implementation state

**Web console** (`superadmin/src/views/`): `OverviewView` (KPIs) · `UsersPanel` + `RbacView`
(01/02) · `FarmerView` + `FarmerPagesManagementView` · `TransporterView` (08) ·
`VyapariView` (04/05) · `LandlordView` (10) · `EquipmentView` (09) · `GurukulAdminView` (27)
· `BankingInsuranceView` (14/15) · `TradeDeskView` (05/07) · `NurseryView` /
`LivestockHubView` (19/21) · `FpoHubView` (18) · `ColdStorageView` (23).

**Backend admin routers** (`backend/app/routers/`): `admin`, `admin_console`,
`admin_copilot`, `admin_ai_runs`; SOP suite `admin_sop_users/farmers/trade/logistics/farm/
finance/org/economy/platform/chatbot` (mounted `/v1/admin/<area>` + `/api/v1/admin` aliases);
per-persona desks `admin_transporter`, `admin_vyapari`, `admin_women_hub`,
`admin_milk_vendor`, `admin_gurukul`, `admin_land(+_docs)`; content/config
`admin_schemes`, `admin_climate`, `admin_diary`, `admin_tree_plantations`, `admin_ratings`,
`admin_referrals`, `admin_saved`; embedded admin routers (`pickup.admin_router`,
`nursery.admin_router`, `billing.admin_router`, equipment damage claims, insurance payout
approvals, settlement holds). Implementation status per module is annotated in the SOP
files (e.g. SOP-19 endpoints live in `admin_sop_org.py` since 17 Oct 2026).

> The master spec's "current state" section references the older Flutter prototype
> (`apps/admin`, 13 views); the production console is the React app above.

## 6. Key operational flows (where personas wait on admin)

1. **KYC approval (03):** queue → side-by-side doc preview + OCR compare → approve (badge)
   / reject (mandatory reason) → user notified; audit entry.
2. **Rate approval (04):** vyapari rate → ±15%-of-Agmarknet-modal validation → approve
   (live to farmers) / reject with feedback.
3. **Content moderation (05/06/20/27):** lots, products, ads, women-hub businesses,
   courses → publish / reject(reason); courses: featured toggle; review responses moderated.
4. **Settlements & payouts (25):** nightly batch → review rows → approve → RazorpayX/NEFT →
   mark-paid; holds release/reject; **> ₹50,000 → dual-admin sign-off**.
5. **Disputes & claims (05/07/08/09/10/15):** purchase disputes (escrow frozen), damage
   claims, no-shows/breakdowns (manual status intervention), rent/lease mediation
   (arbitrated termination), PMFBY claims (surveyor assign → survey → DBT payout approval).
6. **Platform governance (26):** version gates & feature flags; targeted broadcasts
   (pest/weather); UGC report resolution (warn/ban); cron job monitoring.

## 7. API contract conventions (SOP §6)

```http
Authorization: Bearer <superadmin_jwt>
X-Admin-Role: superadmin|compliance_officer|finance_admin|agronomist
X-Audit-Reason: Verified via official government registry
```
Response envelope: `{ "data": [...], "page", "pageSize", "total", "timestamp" }`.
Error envelope: `{ "error": { "code", "message", "fieldErrors" } }` — e.g.
`INSUFFICIENT_ADMIN_PERMISSIONS` when a role tries a payout > ₹50,000.

## 8. Phased build roadmap (SOP §5)

Phase 1 — Security, Identity & User Governance (01, 02, 03, 26) · Phase 2 — Commercial &
Transaction Engine (04–09, 25) · Phase 3 — Farmland, Agronomy & AI (10, 11, 12, 16, 17, 23)
· Phase 4 — Financial Inclusion & PMFBY (14, 15) · Phase 5 — Community, SHGs & Content
(18–22, 24).

## 9. Guardrails (apply to every module)

1. Admin RBAC tiers (§2); support operators cannot issue payouts or delete records;
   financial auditors are read-only on ledgers.
2. Immutable `audit_logs` on every mutation; destructive actions need reason (+ MPIN).
3. Payouts > ₹50,000 → dual-admin sign-off.
4. DPDP: masked Aadhaar; consent audits.
5. Domain collections soft-delete enabled, audit-logged.

## 10. Running it

```bash
cd superadmin && pnpm dev --host 0.0.0.0 --port 5174   # or ./run.sh from repo root
```

> Known issue (as of 2026-12): `superadmin` fails to start when `@vitejs/plugin-react@4.7.x`
> is installed with Vite 5 (`createFilter` export missing). Fix by pinning
> `@vitejs/plugin-react` to `4.3.4` in `superadmin/package.json` (or upgrading Vite to 6),
> then `pnpm install`.
