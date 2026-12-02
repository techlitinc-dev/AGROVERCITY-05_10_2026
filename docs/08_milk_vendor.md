# Persona: Milk Vendor (Doodh Vala) 🫗

| At a glance | |
|---|---|
| Persona id | `milkSeller` |
| Home route | `/milkSeller` |
| Frontend | `website/src/views/milkseller/` (incl. `vendor/` subviews) |
| Primary routers | `milk_vendor` (`/v1/milk-vendor/*`, + public bill links), legacy/console variant `milk_seller` (`/v1/milk-seller/*`) |
| Related rails | `dairy_hub` (`/v1/dairy/*`) — dairy collection network (members, FAT/SNF charts, payment batches) |
| Firestore collections (dairy network) | `dairy_members`, `rate_charts`, `payment_batches`, `payment_entries`, `milk_sale_customers`, `milk_sale_orders`, `dairy_stock_items` |
| Spec source | **SOP-19** `backup/docs/superadmin-instructions/19-livestock-vet-and-dairy-network.md` |
| Admin side | `admin_milk_vendor` + `/v1/admin/livestock/*` **[ADMIN]** |

## 1. Who this persona is

The milk vendor runs a daily-doorstep milk round: a **client book** (households, shops,
hotels), **daily delivery punches** (single or bulk), **rates** and products, monthly
**bills** with PDF + public share link, and **payment/khata** records. The wider dairy
network (SOP-19) adds the collection-centre model: member farmers with **FAT/SNF rate
charts**, **payment settlement batches**, milk-sale order pipeline, and dairy stock — with
admin oversight of purity certificates and payout batches.

## 2. Operational flow (step-by-step)

1. **Register & verify** — register → pick Milk Vendor → KYC **[ADMIN]**.
2. **Set up the vendor desk** (`/milkSeller/vendor/settings`) — profile, route/area;
   **products** (cow/buffalo milk, curd…) and **rates** (effective-dated).
3. **Build the client book** (`/milkSeller/clients`) — add clients with address and daily
   quantity; pause (vacation) / resume / deactivate as life happens.
4. **Daily punch** (`/milkSeller/punch`) — open "Today"; punch delivered quantity per client
   or bulk-punch the whole route; correct mistakes via edit (audit trail preserved).
5. **Month-end billing** (`/milkSeller/bills`) — preview → generate → PDF → **share link**
   (client opens without login) → revise (new version) or cancel.
6. **Collect payments** — record cash/UPI against bills/clients; **void** mistakes (kept in
   the audit trail); khata balances update.
7. **Watch the business** — analytics (litres/day, revenue, pending).

## 3. Cockpit map (frontend routes)

`/milkSeller(/dashboard)` · `/punch` · `/clients` · `/bills` · `/analytics` ·
vendor console: `/milkSeller/vendor(/clients|/rates|/bills|/settings)`

## 4. Execution flow (implementation, per module)

### 4.1 Vendor profile, products & rates
- `milk_vendor.py` — `GET/PUT /v1/milk-vendor/profile`, `GET/POST /products`,
  `PATCH /products/{id}`, `GET/POST /rates`.

### 4.2 Client book
- `milk_vendor.py` — `GET/POST /v1/milk-vendor/clients`, `GET/PATCH /clients/{id}`,
  `POST /clients/{id}/pause | /resume | /deactivate`.
- Legacy console: `milk_seller.py` — `/v1/milk-seller/clients*` (+ calendar view
  `GET /clients/{id}/calendar`).

### 4.3 Daily delivery punch
- `milk_vendor.py` — `GET /v1/milk-vendor/today`, `POST /deliveries`,
  `POST /deliveries/bulk`, `GET /deliveries`, `PATCH /deliveries/{id}`.

### 4.4 Billing & public bill links
- `milk_vendor.py` — `POST /v1/milk-vendor/bills/preview`, `POST /bills`,
  `GET /bills(/​{id})`, `GET /bills/{id}/pdf`, `POST /bills/{id}/revise | /cancel`,
  `POST /bills/{id}/share-link`, `/share-event`.
- **Public rails (no login):** `GET /v1/public/milk-bills/{token}` and `.../pdf`
  (token-authenticated) — this is how offline clients receive bills (WhatsApp/SMS share).

### 4.5 Payments & khata
- `milk_vendor.py` — `GET/POST /v1/milk-vendor/payments`, `POST /payments/{id}/void`.
- Legacy: `milk_seller.py` — `POST /v1/milk-seller/bills/{id}/payments`,
  `POST /bills/generate`, `/bills/{id}/send`, `GET /analytics`.

### 4.6 Dairy collection network (SOP-19 — adjacent farmer-side flow)
For milk **collection centres** (dairyManager, v2 persona) buying from farmer members:
- Member farmers: `dairy_members` (memberCode, deduction, status; bank details → payout
  audit required).
- **FAT/SNF rate charts** per centre/species (`rate_charts`, single active per species,
  version history retained).
- **Payment batches**: generated per period (`payment_batches` → per-member
  `payment_entries` with `netAmount`, `payoutRef`; financial records — never hard-delete;
  FCM notified).
- **Milk sale pipeline** to customers (household/shop/hotel): `milk_sale_orders`
  `scheduled → delivered → billed → paid`; stock in `dairy_stock_items`
  (milk/curd/ghee/paneer, stock audit on adjust).
- Farmer self-views: milk slips and payments (`dairy_hub.py` — `/v1/dairy/farmer/home`,
  `/collections/{id}/otp`, `/standing-orders`, `/commission-statements`,
  `/farmers/{id}/reliability`).

### 4.7 Admin oversight (SOP-19 §5, implemented in `admin_sop_org.py`)
- `GET /v1/admin/livestock/vets` + `POST .../verify` (vet credentials — B.V.Sc, council reg).
- `GET /v1/admin/livestock/gaushalas` (certifications: 80G/FCRA/AWBI).
- `GET /v1/admin/livestock/orders` (audit dairy & manure orders).
- Admin also oversees **FAT/SNF rate charts, payment batches, purity certificates and
  hygiene compliance**, and mediates payment-batch disputes (SOP-19 §3).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Client | `active ↔ paused → resumed` · `active → deactivated` |
| Delivery | `punched → corrected (PATCH)` — audit preserved |
| Bill | `generated → shared (link/WhatsApp) → paid` · `revised → new version` · `cancelled` |
| Payment | `recorded → (voided)` — void keeps the audit trail |
| Milk-sale order (network) | `scheduled → delivered → billed → paid` |
| Payment batch (network) | `generated → entries settled (payoutRef) → closed` — financial record, never hard-deleted |

## 6. Business rules & guardrails (from SOP-19)

1. Rate charts are versioned; a single active chart per species/centre.
2. Payment batches/entries are financial records — never hard-delete; payouts audited;
   > ₹50,000 → dual-admin sign-off.
3. Health-adjacent data (prescriptions incl. **milk-withdrawal days**) restricted to
   parties + manager.
4. Admin verifies vets/gaushalas and audits dairy orders; collections soft-delete +
   audit-logged.

## 7. Cross-persona hand-offs & notifications

| Vendor action | Other side | What happens |
|---|---|---|
| Punches daily delivery | Client (often offline) | ledger accrues for billing |
| Shares bill link | Client | public token page: bill + PDF, no login |
| Records/voids payment | Client | khata balance updates |
| (Network) farmer pours milk | Dairy manager | collection OTP → slip → batch payout |

Notifications received: bill paid · share-link opened · client pause/resume · rate-change
confirmations · payment voids · month-end billing reminders · (network) batch payout
credits (FCM).
