# Persona: Agri Vyapari (Trader / Merchant) 🏪

| At a glance | |
|---|---|
| Persona id | `seller` |
| Home route | `/seller` |
| Frontend | `website/src/views/seller/` (~20 views) |
| Primary routers | `seller`, `seller_products`, `lots`, `demands`, `offers`, `purchases` + `purchase_settlement`, `settlements`, `contracts`, `marketplace`, `mandi` |
| Firestore collections | `vyapari_rates`, `mandi_prices`, `market_lots`, `deals`, `procurements`, `buyer_ledgers`, `buyer_contracts`, `contract_acceptances` (audit-logged, soft-delete) |
| Spec sources | **SOP-04** `04-mandi-rates-and-approvals.md` · **SOP-05** `05-produce-lots-and-b2b-deals.md` · **SOP-07** `07-buyer-contracts-and-escrow.md` · **SOP-25** (settlements/commissions) |
| Manual UAT | `manual_test/03_vyapari.md` (TC-VYP-*) |

## 1. Who this persona is

The vyapari is the market's **buyer-trader**: publishes "Aaj ke Bhav" buying rates, discovers
farmer lots, posts demands, negotiates offers, executes **escrow-protected purchases** with
weighbridge/QC evidence, signs pre-sowing **price-lock contracts** with farmers, runs a POS
counter and stock book, and settles with farmers — with TDS statements and team management.

> Naming note: persona id `seller` = "Agri Vyapari". The **Agri Market Seller**
> (`agriMarketSeller`) is the e-market retail shop persona — see
> [04_agri_market_seller.md](04_agri_market_seller.md).

## 2. Operational flow (step-by-step)

1. **Register & verify** — register → pick **Agri Vyapari** → onboarding (business, mandi
   address) → KYC **[ADMIN: SOP-03]** → verified bank account (penny-drop).
2. **Publish rates** (`/seller/rates`) — post today's buying rates per commodity
   ("Aaj ke Bhav", refreshed ~2-hourly per SOP-04). Rates enter the **admin approval queue**;
   they are validated against a **±15% sanity band of the Agmarknet modal price** and only
   then go live to farmers. Suspicious/predatory rates are rejected with feedback.
3. **Discover supply** — browse live farmer lots (`/seller/lots`: photos, quantity, reserve
   price per SOP-05) and/or post **demands** (`/seller/demands`).
4. **Negotiate** — place an offer on a lot (price, quantity — partial allowed), counter
   within capped rounds; farmers accept/reject/counter.
5. **Execute purchase under escrow** — acceptance creates a **purchase**; fund **escrow**;
   run pickup → dispatch → delivery; verify the farmer's **handover OTP**; perform **QC**
   with photos (weighbridge slip / quality attachments per SOP-05 — admin can verify these);
   resolve or dispute; release payment (escrow minus commission).
6. **Contract farming (optional)** — for institutional volumes: pre-sowing **price-lock
   contracts** with MSP-premium terms; farmer accepts digitally **with MPIN**; delivery
   milestones tracked (SOP-07). Institutional buyers are onboarded/verified by **[ADMIN]**.
7. **Settle & account** — settlements with commission deduction (broker/trade **2%** line per
   SOP-25 config), TDS statements, procurement ledger, POS/stock books.

## 3. Cockpit map (frontend routes)

`/seller` · `/seller/rates` · `/seller/lots` · `/seller/procure` + `/seller/procurement` ·
`/seller/purchases` · `/seller/orders(/:id)` · `/seller/pos` · `/seller/stock` ·
`/seller/catalog` · `/seller/demands` · `/seller/settlements` · `/seller/finance` ·
`/seller/pnl` · `/seller/analytics` · `/seller/ai` · `/seller/chatbot` ·
`/seller/direct-buyers` · `/seller/pickup` · `/seller/compliance` · `/seller/ratings` ·
`/seller/ads` · `/seller/diary` · `/seller/712` · `/seller/news` · `/seller/referrals` ·
`/seller/coins` · `/seller/connections` · `/seller/profile`

## 4. Execution flow (implementation, per module)

### 4.1 Rates board (SOP-04)
- **User:** `POST /v1/seller/rates`, `PATCH /rates/{id}`, `GET /rates/my` (`seller.py`).
- **Farmer side:** `GET /v1/mandi/vyapari-rates` (live "Aaj ke Bhav"); gov feed via
  `GET /v1/mandi/live` (Agmarknet/eNAM sync; `POST /v1/admin/mandi/sync` re-triggers).
- **Admin approval queue (SOP-04 §5):** `GET /v1/admin/rates/pending`,
  `POST /v1/admin/rates/{id}/approve` (publish to live feed),
  `POST /v1/admin/rates/{id}/reject` (with explanation). Validation rule: ±15% band around
  the Agmarknet modal price.

### 4.2 Lot discovery, offers & deals (SOP-05)
- **User:** `GET /v1/market/lots/browse`, `GET /market/lots/{id}` (`lots.py`);
  `POST /v1/offers`, `/mine`, `/counter`, `/withdraw` (`offers.py`).
- Deal room after acceptance: `farmer_deals.py` (`GET /v1/farmer/deals`, messages, respond,
  accept, evidence, milestones, disputes, vault).
- **Admin:** `GET /v1/admin/lots` (search/inspect), `PUT /v1/admin/lots/{id}/status`
  (force active/suspended/sold), `GET /v1/admin/procurements` (audit procurement records +
  weighbridge slips).

### 4.3 Buyer demands (demand board)
- `demands.py` — `POST /v1/demands`, `GET /demands(/browse|/matches|/standing)`,
  `/{id}/close|pause|resume|fulfil|duplicate|reopen`, `DELETE /{id}`; farmers bid via offers.

### 4.4 Purchases & escrow settlement (core money loop)
- **Lifecycle endpoints:** `purchases.py` — `POST /v1/purchases`, `/{id}/advance`,
  `/pickup`, `/dispatch`, `/deliver`, `/cancel`, disputes (+ evidence).
- **Settlement endpoints:** `purchase_settlement.py` —
  `POST /purchases/{id}/escrow/fund` → `GET /handover-otp` (farmer) →
  `POST /handover/verify` (vyapari enters OTP) → `POST /qc` + `/qc/photos` → `/resolve` →
  `POST /pay` (release minus commission) → `POST /rate`; `GET /invoice`, `/receipt`,
  `/chat-room`.
- **Admin:** escrow monitoring and payout approvals (SOP-07 "Monitor"); disputes arbitrated
  in the trade desk; settlement holds via `settlements.py`.

### 4.5 Price-lock contracts (SOP-07)
- **User:** `contracts.py` — `POST /v1/contracts`, `GET /contracts(/mine|/analytics|
  /templates)`, `PUT /{id}`, `/accept` (farmer, MPIN-signed), `/decline`, `/cancel`,
  `POST /{id}/deliveries` + `GET` (delivery milestones).
- **Admin:** `GET /v1/admin/contracts`, `POST /v1/admin/contracts` (publish approved
  institutional contract), `PUT /v1/admin/contracts/{id}/status`,
  `GET /v1/admin/contracts/{id}/acceptances` (signed farmer agreements).
- Collections: `buyer_contracts`, `contract_acceptances`.

### 4.6 Procurement, POS & stock
- `seller.py` — procurement: `GET/POST /v1/seller/procurement`,
  `POST /procurement/{lotId}/pay`, `/payment-status`, `GET /procurement/mine`,
  `/{paymentId}/receipt`; POS/sales: `POST /v1/seller/sales`, `GET /sales`,
  `/{saleId}/invoice.pdf`; ledgers: `GET/POST /v1/seller/ledgers` (→ `buyer_ledgers`);
  catalog: `seller_products.py` (`POST/GET/PUT /v1/seller/products`).

### 4.7 Orders, direct buyers, team & analytics
- Orders: `GET /v1/seller/orders`, `PATCH /orders/{id}/status`; bulk:
  `POST/GET /v1/seller/bulk-orders`; directory: `GET /v1/seller/buyer-directory`.
- Team: `POST /v1/seller/team/invites`, `GET /team/members`,
  `PUT /team/members/{id}/role`, `DELETE /team/members/{id}`.
- Dashboards: `GET /v1/seller/dashboard`, `/cashflow`, `/forecast`;
  `GET /v1/analytics/seller`; TDS: `GET /v1/seller/tds-statements(+statement.pdf)`.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Vyapari rate | `submitted → pending approval → live | rejected (±15% band rule)` **[ADMIN]** |
| Demand | `active → paused ↔ resumed → closed | fulfilled` (+ reopen) |
| Offer | `placed → accepted | rejected | countered ↔ … | withdrawn` |
| Purchase | `created → escrow_funded → pickup → dispatch → delivered → handover_verified → qc_passed/qcDisputed → paid` |
| Contract | `draft → admin_published → farmer MPIN-accepted → deliveries → completed | breach-cancelled` **[ADMIN]** |
| Settlement | `pending → (hold [ADMIN]) → approved → paid (RazorpayX/NEFT ref)` |

## 6. Business rules & guardrails (from SOP-04/05/07/25)

1. Rates go live only after admin approval and ±15%-of-modal validation.
2. Weighbridge slips / QC photos are auditable evidence; admin can verify or force lot status.
3. Contract acceptance is MPIN-signed and idempotent; institutional buyers are admin-verified.
4. Commission: trade/broker line **2%** (platform-configurable, SOP-25); payouts > ₹50,000 →
   dual-admin sign-off; every admin action writes `audit_logs`.
5. Collections soft-delete + audit-logged; DPDP masking on identity numbers.

## 7. Cross-persona hand-offs & notifications

| Vyapari action | Other persona | What happens |
|---|---|---|
| Submits rate | Superadmin → Farmer | approval queue → live in farmer Mandi Desk |
| Offers on lot / posts demand | Farmer | accept/counter; demand bids |
| Funds escrow → QC → pay | Farmer | payout minus commission; both rate |
| Publishes price-lock contract | Farmer + Superadmin | MPIN acceptance; delivery milestones |
| Books transport for pickup | Transporter | job inbox → trip → POD |

Notifications received: rate approved/rejected · offer accepted/countered · escrow & QC
events · demand matches · contract acceptances · settlement/TDS ready · team invite responses.
