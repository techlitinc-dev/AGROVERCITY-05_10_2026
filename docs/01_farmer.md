# Persona: Farmer (Kisan) 🌾

| At a glance | |
|---|---|
| Persona id | `farmer` |
| Home route | `/farmer` |
| Frontend | `website/src/views/farmer/` (~30 views) |
| Primary routers | `farmer_crops`, `farmer_deals`, `mandi`, `price_alerts`, `advisory`, `diary`, `pnl`, `schemes`, `loans`, `insurance`, `insurance_claims`, `land_records`, `soil_tests`, `weather`, `ai_analysis` |
| Also uses | `lots` (sell produce), `demands`/`offers` (buyer demand board), `purchases`+`purchase_settlement` (seller side), `transport` (book gadi), `equipment` (rent machinery), `marketplace`/`orders` (shopping), `courses`/`gyan` (learning), `contracts` |
| Manual UAT | `manual_test/01_farmer.md` (TC-FRM-*) |

## 1. Who this persona is

The farmer is the platform's anchor producer. Their journey: register → verify KYC → record
land & crops → get advisory and mandi intelligence → **sell produce to vyaparis through
escrow-protected deals** → book transport/equipment → manage money (loans, insurance, P&L,
bank accounts).

## 2. Getting started (operational flow)

1. Register with phone + OTP (`/register`), pick the **Farmer** role card, complete onboarding
   (`/onboarding`) — name, village/district, farm basics.
2. Set MPIN for quick login; optional biometric.
3. Submit **KYC** (`/kyc`) — Aadhaar/DigiLocker-style session or document upload; status must
   become verified before selling/payouts. **[ADMIN]** approves.
4. Add a **bank account** (`/farmer/bank-accounts`); first account becomes primary; verify via
   penny-drop.
5. Optionally import **7/12 land records** (`/farmer/712`) and upload vault documents.
6. Land on the **Farmer Home dashboard** (`/farmer`): weather capsule, today's farm actions,
   prices, bookings, notifications.

## 3. Cockpit map (frontend routes)

`/farmer` (home) · `/farmer/crops` · `/farmer/crop-plan` · `/farmer/crop-doctor` ·
`/farmer/mandi` · `/farmer/lots` · `/farmer/demands` · `/farmer/post-to-buyers` ·
`/farmer/diary` · `/farmer/pnl` · `/farmer/loans(/:id)` · `/farmer/insurance(/policies)` ·
`/farmer/insurance/claims/:id` · `/farmer/712` · `/farmer/land` · `/farmer/equipment` ·
`/farmer/dairy` · `/farmer/livestock` · `/farmer/export*` · `/farmer/industrial*` ·
`/farmer/bank-accounts` · `/farmer/referrals` · `/farmer/coins` · `/farmer/connections`

## 4. Modules — operational + implementation flow

### 4.1 My Crops & Advisory
- **User does:** view crop cycles; record sowing intent; ask AI for a crop plan and confirm it
  (creates tasks); update stage/status; run a leaf photo through **AI Crop Doctor**; get NPK
  and pest-radar advice; read advisory articles.
- **Implementation:** `GET/PATCH /v1/farmer/crops` (`farmer_crops.py`);
  `POST /v1/advisory/sowing-intent`, `/crop-plan`, `/crop-plan/confirm`, `/disease-scan`,
  `/npk`, `/saturation`, `GET /advisory/pest-radar`, `/articles` (`advisory.py`);
  `GET /v1/weather` (`weather.py`); `GET /v1/ai-analysis` (`ai_analysis.py`).

### 4.2 Mandi Prices & Alerts
- **User does:** browse live mandi prices and trader (vyapari) rates; compare mandis by **net
  profit after transport**; view price history + 7-day forecast; AI smart-select a mandi; pin
  saved markets; create/delete **price alerts**; jump from a price to "list lot at this price".
- **Implementation:** `mandi.py` — `GET /v1/mandi/live(/filters)`, `/prices`, `/vyapari-rates`,
  `/compare`, `/prices/history`, `/forecast`, `POST /mandi/smart-select`,
  `GET /mandi/analytics/movers`; `price_alerts.py` — `GET/POST/DELETE /v1/price-alerts`.
  Live data comes from the gov open-data feed (cached); anonymous landing page uses
  `GET /v1/mandi/public/live` (whitelisted showcase districts).

### 4.3 Sell Produce — Lots & Offers (core money loop)
- **User does:** post a produce **lot** (draft → submit for review) → **[ADMIN]** approves/
  rejects (reason shown; fix & resubmit) → lot is live on the market → receive **offers** from
  vyaparis with buyer trust cards → accept (full/partial), counter, or reject (negotiation
  cap) → acceptance creates a **purchase**.
- **Implementation:** `lots.py` — `POST /v1/market/lots`, `POST /market/lots/{id}/submit-for-review`,
  `PUT/DELETE /market/lots/{id}`, `/mark-sold`, `/relist`, `GET /market/lots/{id}/offers`;
  `offers.py` — `/v1/offers/{id}/accept|reject|counter|withdraw`.
- **Deal room:** `farmer_deals.py` — `GET /v1/farmer/deals`, deal messages, `/respond`,
  `/accept`, evidence upload, milestones, disputes, vault.

### 4.4 Purchases & Escrow (seller side)
- **User does:** track the purchase; reveal the **handover OTP** to the buyer at delivery;
  escrow releases to the farmer minus platform commission (~2%); handle buyer QC disputes;
  open disputes with evidence (escrow freezes); download invoice.
- **Implementation:** `purchase_settlement.py` — `POST /v1/purchases/{id}/escrow/fund` (buyer),
  `GET /purchases/{id}/handover-otp` (seller), `POST /handover/verify`, `/qc`, `/resolve`,
  `/pay`, `/rate`, `GET /invoice`, `/receipt`, `/chat-room`; `purchases.py` — lifecycle
  `/advance → /pickup → /dispatch → /deliver`, `/cancel`, disputes.

### 4.5 Buyer Demands & Standing Orders
- **User does:** browse what buyers want (`/farmer/demands`), make an offer/bid on a demand,
  see recurring standing orders.
- **Implementation:** `demands.py` — `GET /v1/demands/browse`, `/matches`, `/standing`;
  `offers.py` — `POST /v1/offers`.

### 4.6 Book Transport (Gadi)
- **User does:** browse vehicle catalog, get a fare estimate, book now/later (time-window
  validation), opt into transit insurance (needs declared value), track booking milestones,
  accept/decline/counter a transporter's offer, reveal **POD OTP** at delivery, share a live
  trip link, download the bilty.
- **Implementation:** `transport.py` — `GET /v1/transport/vehicles`,
  `POST /transport/fare-estimate`, `POST /transport/bookings`, `GET /bookings/{id}`,
  `/pod-otp` + `/verify-pod-otp`, `/confirm-delivery`, offers endpoints
  (`/offer`, `/offers/{id}/accept|decline|counter`). See [02_transporter.md](02_transporter.md)
  for the other side.

### 4.7 Rent Equipment
- **User does:** browse machines (`/farmer/equipment`), check slots, request a quote, book or
  waitlist, cancel; or post an equipment **demand post** for owners to respond to.
- **Implementation:** `equipment.py` — `GET /v1/equipment`, `/{id}/slots`, `/{id}/quote`,
  `POST /slots/{id}/book|waitlist`, `/bookings/{id}/cancel`;
  `equipment_rental.py` — `POST /v1/equipment/demand-posts`. Owner side:
  [05_equipment_owner.md](05_equipment_owner.md).

### 4.8 Money & Risk — Loans, Insurance, Bank
- **Loans:** apply/track at `/farmer/loans`; respond to info requests; view schedule and
  repayments. Implementation: `loans.py` (`/{applicationId}/respond`, `/schedule`,
  `/repayments`, documents). Approval side is the lender/admin console.
- **Crop insurance:** browse schemes/rates, premium calculator, apply, download certificate;
  file claims with documents, track, appeal. Implementation: `insurance.py`
  (`GET /v1/insurance/schemes`, `/rates`, `POST /premium-calculator`, `/policies/apply`),
  `insurance_claims.py` (`POST /v1/insurance/claims`, `/appeal`). Payout approval is **[ADMIN]**.
- **Bank accounts:** `bank_accounts.py` — CRUD + `/verify` (penny-drop) + `/set-primary`.

### 4.9 Records & Productivity
- **7/12 land records:** search/import/download (`land_records.py`, `/farmer/712`).
- **Farm diary:** entries with photos, receipt scan, analytics, CSV/PDF report
  (`diary.py`, `/farmer/diary`).
- **P&L:** per-crop P&L, expenses, break-even, PDF/Tally export (`pnl.py`, `/farmer/pnl`).
- **Soil tests:** book and view results (`soil_tests.py`).
- **Govt schemes:** matches, deadlines/reminders, apply (`schemes.py`, `/farmer/...` schemes UI).
- **Dairy (farmer side):** pour history/ratings via `dairy_hub.py` (`/v1/dairy/farmer/home`).
- **Learning:** courses (`/v1/courses*`) and Gyansetu content (`gyan.py` — workshops, expert
  talks, videos, blogs).
- **Shopping:** e-market (`marketplace.py`, `orders.py`) — see customer flows in
  [04_agri_market_seller.md](04_agri_market_seller.md) for the seller side.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Lot | `draft → pending_review → live → (sold | withdrawn | rejected → resubmit) → relist` |
| Offer | `open → accepted | rejected | countered | withdrawn` (negotiation cap enforced) |
| Purchase | `created → escrow_funded → pickup → dispatch → delivered → handover_verified → paid` (+ `qcDisputed`, `cancelled → escrow refunded`) |
| Transport booking | `requested → offered/accepted → in_transit → delivered (POD OTP) → settled` |
| KYC case | `submitted → under_review → verified | rejected` **[ADMIN]** |
| Insurance claim | `filed → survey_scheduled → surveyed → approved/rejected → payout (admin-approved)` |

## 6. Cross-persona hand-offs

| Farmer action | Other persona | What happens |
|---|---|---|
| Submits lot for review | Superadmin | moderation approve/reject |
| Accepts an offer | Agri Vyapari | purchase created; escrow funded by vyapari |
| Books a vehicle / posts load | Transporter | job inbox, offers, trip execution |
| Books a machine | Equipment Owner | approval/counter, job execution |
| Sends lease request (land) | Farm Landlord | counter/accept → lease |
| Browses buyer demands | Vyapari / Direct buyers | demand matched to farmer supply |
| Rates buyer/transporter | shared `ratings` | reputation both ways |

## 7. Notifications the farmer receives

Lot approved/rejected · new offer / counter · escrow funded · handover OTP events · QC
dispute updates · booking accepted / transporter offer · POD confirmed · price alerts ·
scheme deadlines · loan/insurance status changes · payout credited. Delivery: in-app bell
(`/notifications`) + FCM push to registered devices.
