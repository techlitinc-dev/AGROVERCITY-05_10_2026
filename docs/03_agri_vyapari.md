# Persona: Agri Vyapari (Trader / Merchant) 🏪

| At a glance | |
|---|---|
| Persona id | `seller` |
| Home route | `/seller` |
| Frontend | `website/src/views/seller/` (~20 views) |
| Primary routers | `seller`, `seller_products`, `lots` (browse), `demands` (post), `offers` (make), `purchases` + `purchase_settlement` (buyer side), `settlements`, `contracts`, `marketplace` |
| Also uses | `mandi` (rates), `transport` (book gadi for pickup), `ads`, `analytics`, `chatbot`, `diary`, `pnl` |
| Manual UAT | `manual_test/03_vyapari.md` (TC-VYP-*) |

## 1. Who this persona is

The vyapari is the market's **buyer-trader**: publishes buying rates, discovers farmer lots,
posts demands, negotiates offers, executes **escrow-protected purchases** with QC, runs a POS
counter and stock book, and settles with farmers — with TDS statements and team management
for larger operations.

> Naming note: persona id `seller` = "Agri Vyapari" in the finalized matrix. The separate
> **Agri Market Seller** (`agriMarketSeller`) is the e-market retail shop persona — see
> [04_agri_market_seller.md](04_agri_market_seller.md).

## 2. Getting started (operational flow)

1. Register → pick **Agri Vyapari** → onboarding (business name, mandi/shop address).
2. **KYC** + business details → verified by **[ADMIN]** (needed for escrow purchases).
3. Add bank account (penny-drop verified) for settlements/refunds.
4. Land on **Vyapari Home** (`/seller`): today's rates, active purchases, demands, cashflow.

## 3. Cockpit map (frontend routes)

`/seller` (home) · `/seller/rates` · `/seller/lots` (lot discovery) · `/seller/procure` +
`/seller/procurement` · `/seller/purchases` · `/seller/orders(/:id)` · `/seller/pos` ·
`/seller/stock` · `/seller/catalog` · `/seller/demands` · `/seller/settlements` ·
`/seller/finance` · `/seller/pnl` · `/seller/analytics` · `/seller/ai` · `/seller/chatbot` ·
`/seller/direct-buyers` · `/seller/pickup` · `/seller/compliance` · `/seller/ratings` ·
`/seller/ads` · `/seller/diary` · `/seller/712` · `/seller/news` · `/seller/referrals` ·
`/seller/coins` · `/seller/connections` · `/seller/profile`

## 4. Modules — operational + implementation flow

### 4.1 Rates Board (vyapari rates)
- **User does:** publish today's buying rates per commodity (`/seller/rates`); farmers see
  them in Mandi Desk as "trader rates".
- **Implementation:** `seller.py` — `POST /v1/seller/rates`, `PATCH /rates/{id}`,
  `GET /rates/my`; surfaced to farmers via `GET /v1/mandi/vyapari-rates`.

### 4.2 Lot Discovery & Offers (buying loop)
- **User does:** browse live farmer lots (`/seller/lots`) with filters; open a lot; place an
  **offer** (price, quantity — partial allowed); negotiate counters (capped rounds); on
  acceptance a **purchase** is created.
- **Implementation:** `lots.py` — `GET /v1/market/lots/browse`, `GET /market/lots/{id}`;
  `offers.py` — `POST /v1/offers`, `/mine`, `/counter`, `/withdraw`.

### 4.3 Buyer Demands (demand board)
- **User does:** post what they want to buy (`/seller/demands`) — commodity, qty, price,
  window; pause/resume/close/fulfil; duplicate a demand; farmers bid on it.
- **Implementation:** `demands.py` — `POST /v1/demands`, `GET /demands` (mine), `/browse`,
  `/matches`, `/{id}/close|pause|resume|fulfil|duplicate|reopen`, `DELETE /{id}`.

### 4.4 Purchases & Escrow Settlement (core money loop)
- **User does:** track purchases (`/seller/purchases`); **fund escrow**; schedule
  pickup → dispatch → delivery; enter the farmer's **handover OTP** at the gate; run **QC**
  (pass/fail with photos); resolve QC disputes; release **payment**; rate the farmer;
  download invoice/receipt.
- **Implementation:** `purchases.py` — `POST /v1/purchases`, `/{id}/advance`, `/pickup`,
  `/dispatch`, `/deliver`, `/cancel`, disputes; `purchase_settlement.py` —
  `POST /purchases/{id}/escrow/fund`, `POST /handover/verify` (buyer enters OTP),
  `POST /qc` + `/qc/photos`, `/resolve`, `POST /pay` (escrow release minus ~2% commission),
  `POST /rate`, `GET /invoice`, `/receipt`, `/chat-room`.
- Commission/TDS: `GET /v1/seller/settlements`, `GET /seller/tds-statements`
  (+ `statement.pdf`).

### 4.5 Procurement & POS & Stock
- **User does:** record procurement payments to farmers (`/seller/procurement`), pay for a
  lot, get receipts; run the **POS** counter for walk-in sales (`/seller/pos`); keep a stock
  book (`/seller/stock`) and product catalog (`/seller/catalog`).
- **Implementation:** `seller.py` — `GET/POST /v1/seller/procurement`,
  `POST /procurement/{lotId}/pay`, `/payment-status`, `GET /procurement/mine`,
  `/{paymentId}/receipt`; sales/POS: `POST /v1/seller/sales`, `GET /sales`,
  `/{saleId}/invoice.pdf`; ledgers: `GET/POST /v1/seller/ledgers`; catalog:
  `seller_products.py` — `POST/GET/PUT /v1/seller/products`.

### 4.6 Orders, Direct Buyers & Bulk
- **User does:** manage incoming orders (`/seller/orders/:id` status updates); build a
  direct-buyer directory; place bulk orders; manage connections.
- **Implementation:** `seller.py` — `GET /v1/seller/orders`,
  `PATCH /orders/{orderId}/status`, `GET /buyer-directory`, `POST /bulk-orders`,
  `GET /bulk-orders`. Connections UI uses `views/trade` (`MyConnectionsView`) on shared
  follow/chat rails.

### 4.7 Analytics, AI & Team
- **Dashboard/cashflow/forecast:** `GET /v1/seller/dashboard`, `/cashflow`, `/forecast`;
  analytics via `analytics.py` (`GET /v1/analytics/seller`); AI insights (`/seller/ai`) and
  chatbot (`/seller/chatbot`).
- **Team management:** invite members, assign roles, remove —
  `POST /v1/seller/team/invites`, `GET /team/members`, `PUT /team/members/{id}/role`,
  `DELETE /team/members/{id}`.
- **Contracts:** longer-term supply contracts — `contracts.py` (`POST /v1/contracts`,
  `/accept`, `/decline`, `/deliveries`).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Demand | `active → paused ↔ resumed → closed | fulfilled` (+ reopen) |
| Offer (as buyer) | `placed → accepted | rejected | countered ↔ … | withdrawn` |
| Purchase | `created → escrow_funded → pickup → dispatch → delivered → handover_verified → qc_passed/qcDisputed → paid` |
| Settlement | `pending → (hold [ADMIN]) → released` |

## 6. Cross-persona hand-offs

| Vyapari action | Other persona | What happens |
|---|---|---|
| Publishes rates | Farmer | visible in farmer Mandi Desk |
| Offers on a lot | Farmer | farmer accepts/counters/rejects |
| Posts a demand | Farmer | farmers bid from `/farmer/demands` |
| Funds escrow → QC → pay | Farmer | farmer receives payout minus commission |
| Books transport for pickup | Transporter | job inbox → trip → POD |
| Rates farmer | shared ratings | farmer reputation |

## 7. Notifications the vyapari receives

Offer accepted/countered/rejected · escrow funding confirmations · handover/QC events ·
demand matches & farmer bids · order status changes · settlement/TDS statements ready ·
team invite responses. Delivery: in-app bell + FCM push.
