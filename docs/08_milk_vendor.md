# Persona: Milk Vendor (Doodh Vala) 🫗

| At a glance | |
|---|---|
| Persona id | `milkSeller` |
| Home route | `/milkSeller` |
| Frontend | `website/src/views/milkseller/` (incl. `vendor/` subviews) |
| Primary routers | `milk_vendor` (`/v1/milk-vendor/*`, + public bill links), legacy/console variant `milk_seller` (`/v1/milk-seller/*`) |
| Related | `dairy_hub` (`/v1/dairy/*`) — farmer↔dairy-manager milk collection |
| Admin side | `admin_milk_vendor` **[ADMIN]** |

## 1. Who this persona is

The milk vendor runs a daily-doorstep milk round: maintains a **client book** (households
and businesses), punches **daily deliveries** (single or bulk), manages **rates** and
products (cow/buffalo milk, curd…), generates monthly **bills** with PDF and a shareable
public link, and records **payments**. The workflow is offline-first simple: punch today,
bill at month end, collect.

## 2. Getting started (operational flow)

1. Register → pick **Milk Vendor** → onboarding → KYC **[ADMIN]**.
2. Fill the **vendor profile/settings** (`/milkSeller/vendor/settings`): name, route/area,
   default rates.
3. Add **products** and **rates**; add **clients** with address and daily quantity.
4. Next morning: open **Today's punch** (`/milkSeller/punch`) and record deliveries.

## 3. Cockpit map (frontend routes)

`/milkSeller` + `/milkSeller/dashboard` · `/milkSeller/punch` (today's deliveries) ·
`/milkSeller/clients` · `/milkSeller/bills` · `/milkSeller/analytics` ·
vendor console: `/milkSeller/vendor(/clients|/rates|/bills|/settings)`

## 4. Modules — operational + implementation flow

### 4.1 Profile, Products & Rates
- **User does:** edit vendor profile; CRUD products; publish/update rates (effective-dated).
- **Implementation:** `milk_vendor.py` — `GET/PUT /v1/milk-vendor/profile`,
  `GET/POST /products`, `PATCH /products/{id}`, `GET/POST /rates`.

### 4.2 Client Book
- **User does:** add clients (name, address, phone, daily qty, product); open client detail
  with calendar; **pause** (vacation), **resume**, **deactivate** clients.
- **Implementation:** `milk_vendor.py` — `GET/POST /v1/milk-vendor/clients`,
  `GET/PATCH /clients/{id}`, `POST /clients/{id}/pause | /resume | /deactivate`.
  (Legacy console: `milk_seller.py` — `/v1/milk-seller/clients*`.)

### 4.3 Daily Delivery Punch
- **User does:** open "Today" (`/milkSeller/punch`); punch delivered quantity per client;
  bulk-punch the whole route; correct a delivery; view delivery history.
- **Implementation:** `milk_vendor.py` — `GET /v1/milk-vendor/today`,
  `POST /deliveries`, `POST /deliveries/bulk`, `GET /deliveries`,
  `PATCH /deliveries/{id}`.

### 4.4 Billing (monthly cycle)
- **User does:** preview a bill for a client/period; generate the bill; download the **PDF**;
  **revise** (creates a new version) or **cancel**; create a **share link** and send it to
  the client on WhatsApp; the client opens the bill **without login** via the public link.
- **Implementation:** `milk_vendor.py` — `POST /v1/milk-vendor/bills/preview`,
  `POST /bills`, `GET /bills(/​{id})`, `GET /bills/{id}/pdf`,
  `POST /bills/{id}/revise | /cancel`, `POST /bills/{id}/share-link`, `/share-event`.
  **Public rails:** `GET /v1/public/milk-bills/{token}` and `.../pdf` (token-authenticated,
  no login) — `public_router` in `milk_vendor.py`.

### 4.5 Payments & Khata
- **User does:** record payments against bills/clients (cash/UPI); **void** a mistaken
  entry; view payment history per client.
- **Implementation:** `milk_vendor.py` — `GET/POST /v1/milk-vendor/payments`,
  `POST /payments/{id}/void`. Legacy console: `milk_seller.py` —
  `POST /v1/milk-seller/bills/{id}/payments`.

### 4.6 Analytics
- **User does:** view collection/billing analytics (litres/day, revenue, pending).
- **Implementation:** legacy console `GET /v1/milk-seller/analytics`; dashboards read from
  the same delivery/bill records.

### 4.7 Farmer-side milk (dairy hub, adjacent flow)
- Farmers pouring milk to a **dairy manager** use the dairy hub: farmer home, collection
  OTP, standing orders, commission statements, reliability scores — `dairy_hub.py`
  (`/v1/dairy/farmer/home`, `/collections/{id}/otp`, `/standing-orders`,
  `/commission-statements`, `/farmers/{id}/reliability`). This is the collection-centre
  variant of the dairy economy (dairyManager is a v2 persona, not in the finalized 9).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Client | `active ↔ paused → resumed` · `active → deactivated` |
| Delivery | `punched → corrected (PATCH)` — immutable audit via bulk/single entries |
| Bill | `generated → shared (link/WhatsApp) → paid` · `revised → new version` · `cancelled` |
| Payment | `recorded → (voided)` — void keeps the audit trail |

## 6. Cross-persona hand-offs

| Vendor action | Other side | What happens |
|---|---|---|
| Punches daily delivery | Client (any persona, often offline) | ledger accrues for billing |
| Shares bill link | Client | public token page shows bill + PDF, no login needed |
| Records payment | Client | khata balance updates |
| (Dairy hub) farmer pours milk | Dairy manager | collection OTP → receipt → commission statement |

## 7. Notifications the vendor receives

Bill paid · share-link opened (share events) · client pause/resume requests · rate-change
confirmations · payment voids · month-end billing reminders. Delivery: in-app bell + FCM
push; clients without accounts receive bills via the public link (WhatsApp/SMS share).
