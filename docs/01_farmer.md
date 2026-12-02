# Persona: Farmer (Kisan) 🌾

| At a glance | |
|---|---|
| Persona id | `farmer` |
| Home route | `/farmer` |
| Frontend | `website/src/views/farmer/` (~30 views) |
| Primary routers | `farmer_crops`, `farmer_deals`, `mandi`, `price_alerts`, `advisory`, `diary`, `pnl`, `schemes`, `loans`, `insurance`, `insurance_claims`, `land_records`, `soil_tests`, `weather`, `ai_analysis` |
| Also uses | `lots`, `demands`/`offers`, `purchases`+`purchase_settlement` (seller side), `transport`, `equipment`, `marketplace`/`orders`, `courses`/`gyan`, `contracts`, `dairy_hub` |
| Firestore collections | `crop_cycles`, `mandi_prices`, `market_lots`, `deals`, `payments`, + module collections below |
| Spec sources | **SOP-04** (mandi) · **SOP-05** (lots) · **SOP-11** (AI advisory) · **SOP-13** (diary/P&L) · **SOP-14** (banking/credit) · **SOP-15** (insurance) · **SOP-16** (land records) — all under `backup/docs/superadmin-instructions/` |
| Manual UAT | `manual_test/01_farmer.md` (TC-FRM-*) |

## 1. Who this persona is

The farmer is the platform's anchor producer: register → verify KYC → record land & crops →
get AI advisory and mandi intelligence → **sell produce through escrow-protected deals** →
book transport/equipment → manage money (loans, PMFBY insurance, P&L, bank accounts) →
learn (Gurukul) and shop (e-market).

## 2. Operational flow (end-to-end journey)

1. **Register** (`/register`) — phone + OTP → pick **Farmer** → onboarding (village,
   district, farm basics) → set MPIN (+ optional biometric).
2. **Verify KYC** (`/kyc`) — Aadhaar session or document upload (7/12, passbook, soil
   health card) → **[ADMIN: SOP-03]** approves → verified badge unlocks selling & payouts.
3. **Add bank account** (`/farmer/bank-accounts`) — first account auto-primary;
   **penny-drop verification** (failures can be admin-overridden, SOP-14).
4. **Import land** (`/farmer/712`) — **Mahabhulekh 7/12 & 8A** extracts via Gat-number
   fuzzy search; import **auto-fills land area** into the farm profile (SOP-16).
5. **Record crops** (`/farmer/crops`) — crop cycles; sowing intent (consent-gated).
6. **Daily loop** — dashboard (weather capsule, today's farm actions), mandi check,
   diary entry (earns **AgriCoins** for daily accounting, SOP-13).
7. **Sell loop** — post lot → admin approval → offers → accept → escrow purchase →
   handover OTP → payout minus commission (§4.3–4.4).
8. **Support loops** — book transport (§4.6), rent equipment (§4.7), loans/insurance
   (§4.8), schemes, learning, shopping.

## 3. Cockpit map (frontend routes)

`/farmer` · `/crops` · `/crop-plan` · `/crop-doctor` · `/mandi` · `/lots` · `/demands` ·
`/post-to-buyers` · `/diary` · `/pnl` · `/loans(/:id)` · `/insurance(/policies)` ·
`/insurance/claims/:id` · `/712` · `/land` · `/equipment` · `/dairy` · `/livestock` ·
`/export*` · `/industrial*` · `/bank-accounts` · `/referrals` · `/coins` · `/connections`

## 4. Modules — operational + execution flow

### 4.1 My Crops & AI Advisory (SOP-11)
- **User does:** crop cycles; sowing intent; AI crop plan → confirm (creates 4 tasks,
  idempotent); **AI Crop Doctor** leaf scan (CNN disease detection with image-quality gate);
  NPK recommendation (ICAR-guideline based); pest radar; saturation check; articles.
- **API:** `GET/PATCH /v1/farmer/crops`; `advisory.py` — `POST /v1/advisory/sowing-intent`,
  `/crop-plan`, `/crop-plan/confirm`, `/disease-scan`, `GET /disease-scans`,
  `POST /npk`, `/saturation`, `GET /pest-radar`, `/articles`; `GET /v1/weather`.
- **Admin (SOP-11):** audits scans & confidence (`GET /v1/admin/advisory/scans`),
  broadcasts **geofenced pest outbreak alerts** (`POST /v1/admin/advisory/pest-alerts`),
  configures NPK algorithms, audits saturation parameters.

### 4.2 Mandi Prices & Alerts (SOP-04)
- **User does:** live gov mandi prices (Agmarknet/eNAM sync); **vyapari "Aaj ke Bhav"**
  rates (admin-approved, ±15%-of-modal validated); net-profit mandi compare (after
  transport); history + 7-day forecast; AI smart-select; saved markets; price alerts.
- **API:** `mandi.py` — `GET /v1/mandi/live(/filters)`, `/prices`, `/vyapari-rates`,
  `/compare`, `/prices/history`, `/forecast`, `POST /smart-select`, `/analytics/movers`;
  anonymous landing: `GET /v1/mandi/public/live` (whitelisted districts);
  `price_alerts.py` — `GET/POST/DELETE /v1/price-alerts`.
- **Admin:** rate approval queue + manual Agmarknet sync (`/v1/admin/rates/*`,
  `POST /v1/admin/mandi/sync`).

### 4.3 Sell Produce — Lots & Offers (SOP-05)
- **User does:** post lot (photos, quantity, **reserve price**) → draft → submit for
  review → **[ADMIN]** approve/reject(reason) → live → receive offers (buyer trust cards) →
  accept (full/partial), counter, reject (negotiation cap) → acceptance creates purchase.
- **API:** `lots.py` — `POST /v1/market/lots`, `/{id}/submit-for-review`, `PUT/DELETE`,
  `/mark-sold`, `/relist`, `GET /{id}/offers`; `offers.py` — accept/reject/counter/withdraw.
- **Deal room:** `farmer_deals.py` — deals list, messages, respond/accept, evidence,
  milestones, disputes, vault.
- **Admin:** `GET /v1/admin/lots`, `PUT /v1/admin/lots/{id}/status` (force
  active/suspended/sold), weighbridge/quality verification.

### 4.4 Purchases & Escrow (seller side)
- **Flow:** buyer funds escrow → pickup/dispatch/deliver → farmer reveals **handover OTP**
  → verify → QC (dispute possible, escrow freezes) → payout released **minus 2%
  commission** → both rate.
- **API:** `purchase_settlement.py` (`escrow/fund`, `handover-otp`, `handover/verify`,
  `qc`, `resolve`, `pay`, `rate`, `invoice`, `receipt`, `chat-room`); `purchases.py`
  lifecycle + disputes.

### 4.5 Buyer Demands & Standing Orders
- Browse demands (`GET /v1/demands/browse`, `/matches`, `/standing`), bid via
  `POST /v1/offers`; women-hub demands also reachable (see [09](09_women_hub.md) Part B).

### 4.6 Book Transport (SOP-08)
- Vehicle catalog + fare estimate (admin-managed base + per-km bands) → book now/later →
  transporter accept/offer/counter → live trip → **POD OTP** at delivery → bilty →
  settlement (Transporter 10% commission on their side).
- **API:** `transport.py` — `GET /v1/transport/vehicles`, `POST /fare-estimate`,
  `POST /bookings`, `GET /bookings/{id}`, offers endpoints, `GET /pod-otp`,
  `POST /verify-pod-otp`, `/confirm-delivery`.

### 4.7 Rent Equipment (SOP-09)
- Browse machines → slots (**4-hour Yantra slots, max 2/day**) → quote → book/waitlist;
  FPO machines confirm instantly, private need owner approval; contracts + e-sign;
  or post an equipment demand post.
- **API:** `equipment.py` (`GET /v1/equipment`, `/{id}/slots`, `/quote`,
  `/slots/{id}/book|waitlist`, `/bookings/{id}/cancel`); `equipment_rental.py`
  (demand-posts, contracts, payments, disputes).

### 4.8 Money & Risk — Banking, Loans, Insurance (SOP-14/15)
- **Banking (SOP-14):** penny-drop account verification; primary payout account; **Kisan
  Credit Score**; EMI calculator; **KCC limit tracking**; input-loan applications
  (`loans.py` — queue, respond, schedule, repayments, documents; admin underwriting via
  `/v1/admin/finance/loans*`; penny-drop override `/v1/admin/finance/accounts/{id}/override-verify`).
- **Crop insurance (SOP-15, PMFBY/RWBCIS):** policy passbook, premium calculator, apply,
  certificate; **72-hour calamity intimation** with **geotagged damage photos**; surveyor
  tracking; **appeals**; **DBT payout** status.
  **API:** `insurance.py` (`GET /schemes`, `/rates`, `POST /premium-calculator`,
  `/policies/apply`, `/policies/{id}/certificate`); `insurance_claims.py`
  (`POST /v1/insurance/claims`, `/claims`, `/appeal`).
  **Admin:** claim desk (`GET /v1/admin/claims`, advance state + DBT txn id, assign
  surveyor, update seasonal rates) + payout approvals (`/v1/admin/insurance/claim-payout-approvals/{id}/approve`).

### 4.9 Records & Productivity (SOP-13/16)
- **Diary (SOP-13):** entries with photos, receipt scan, expense/income, analytics,
  PDF/CSV reports; **AgriCoins reward for daily accounting**; duplicate-expense fraud is
  admin-detectable. **API:** `diary.py` (entries CRUD, photos, receipt-scan, analytics,
  report.pdf/csv).
- **P&L (SOP-13):** crop-wise P&L, expenses, **pre-sowing break-even calculator** (admin
  calibrates input-cost benchmarks), Tally/PDF export. **API:** `pnl.py` (`/dashboard`,
  `/summary`, `/crops`, `/crops/{id}/expenses`, `/break-even`, `/report.pdf`, `/export/tally`).
- **Land records (SOP-16):** Mahabhulekh 7/12 & 8A, Gat fuzzy search, official PDF,
  auto-import area. **API:** `land_records.py` (`/search`, `/{id}/pdf`, `/{id}/import`).
- **Soil tests:** book + results (`soil_tests.py`; admin uploads lab PDF → notification).
- **Schemes:** matches, deadline reminders, apply (`schemes.py`).
- **Dairy (farmer side):** pour slips/payments via `dairy_hub.py` (`/v1/dairy/farmer/home`).
- **Learning & shopping:** `courses.py`/`gyan.py`; `marketplace.py`/`orders.py`.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Lot | `draft → pending_review → live → (sold | withdrawn | rejected→resubmit) → relist` |
| Offer | `open → accepted | rejected | countered | withdrawn` (capped rounds) |
| Purchase | `created → escrow_funded → pickup → dispatch → delivered → handover_verified → paid` (+ `qcDisputed`, `cancelled→refund`) |
| Insurance claim | `intimated (72h) → surveyor_assigned → surveyed → approved/rejected → DBT payout` (+ appeal) |
| Loan | `applied → info_requested ↔ responded → approved/rejected → disbursed → repaying` |
| KYC | `submitted → under_review → verified | rejected` **[ADMIN]** |

## 6. Business rules & guardrails (from SOPs)

1. Selling/payouts gated on **verified KYC**; bank payouts only to penny-drop-verified accounts.
2. Vyapari rates shown to farmers are admin-approved and ±15%-of-modal validated.
3. Escrow releases only after handover-OTP + QC; disputes freeze escrow for arbitration.
4. Insurance intimation window: **72 hours** from calamity; payouts via DBT with admin approval.
5. Diary accounting earns AgriCoins; reward integrity and duplicate-expense fraud are audited.
6. All admin interventions write immutable `audit_logs`; > ₹50,000 payouts → dual-admin sign-off.

## 7. Cross-persona hand-offs & notifications

| Farmer action | Other persona | What happens |
|---|---|---|
| Submits lot | Superadmin → Vyapari | moderation → live → offers |
| Accepts offer | Vyapari | purchase + escrow loop |
| Books vehicle/machine | Transporter / Equipment Owner | inbox → trip/job → POD/settlement |
| Lease request on listing | Farm Landlord | counter/accept → lease |
| Buys from Women Hub | Women Hub | order pipeline (B4) |
| Pours milk | Dairy manager | slip → batch payout |

Notifications received: lot approved/rejected · offer/counter events · escrow & QC events ·
booking/POD events · price alerts · **pest outbreak broadcasts (geofenced)** · soil-test
results ready · scheme deadlines · loan/insurance status · payout credited.
