# Persona: Agri Market Seller (E-Market Shop) 🛍️

| At a glance | |
|---|---|
| Persona id | `agriMarketSeller` |
| Home route | `/agriMarketSeller` |
| Frontend | `website/src/views/agrimarketseller/` |
| Primary router | `agri_market_seller` (`/v1/agri-market-seller/*`) |
| Also uses | `user_products` (`/v1/my-products`), `coupons`, `ads`, `analytics`, `marketplace`/`orders` (buyer side) |
| Spec doc | `agrisellerinstructions.md` (E-Market Seller implementation instructions) |

## 1. Who this persona is

The Agri Market Seller runs a **retail shop on the e-market**: a shop profile with KYC, a
product catalog with pricing and stock, order fulfilment with dispatch, customer
**enquiries → quotations → orders** conversion, coupons/offers, reviews, earnings and
reports. Distinct from the **Agri Vyapari** (bulk trader) — this persona sells packaged
goods/equipment/inputs to retail buyers through the mall.

## 2. Getting started (operational flow)

1. Register → pick **Agri Market Seller** → onboarding → KYC **[ADMIN]** verified.
2. Set up the **shop profile** (`/agriMarketSeller/shop`): name, address, categories,
   logo/banner, business details.
3. Add products with pricing; record opening **stock**.
4. Shop goes live in the marketplace; start receiving orders and enquiries.

## 3. Cockpit map (frontend routes)

`/agriMarketSeller` (dashboard) · `/shop` · `/products` · `/stock` · `/orders` ·
`/enquiries` · `/quotations` · `/reviews` · `/coupons` · `/earnings` · `/reports` ·
`/insights`

## 4. Modules — operational + implementation flow

All endpoints live in `backend/app/routers/agri_market_seller.py` under
`/v1/agri-market-seller`.

### 4.1 Shop Profile & KYC
- **User does:** create/edit the shop, view other shops' public pages.
- **Implementation:** `GET/PUT /v1/agri-market-seller/shop`, `GET /shops` (public listing).

### 4.2 Products & Pricing
- **User does:** list catalog products, adjust price/MRP/discount per product.
- **Implementation:** `GET /products`, `PUT /products/{productId}/pricing`.
  Own-brand product CRUD also via `user_products.py` (`/v1/my-products`).

### 4.3 Stock Management
- **User does:** record stock entries (purchases/additions), view current stock and the
  movement ledger (in/out per product).
- **Implementation:** `POST /stock/entries`, `GET /stock`, `GET /stock/movements`.

### 4.4 Orders & Dispatch
- **User does:** see incoming orders, open order detail, take actions (accept/pack/etc.),
  fill the dispatch sheet (courier/vehicle, AWB), update dispatch.
- **Implementation:** `GET /orders`, `GET /orders/{id}`, `POST /orders/{id}/action`,
  `GET/PUT /orders/{id}/dispatch`. Buyer-side order rails: `orders.py`
  (`/v1/orders*`, Razorpay pay, invoice) and `order_tracking.py` (timeline, returns).

### 4.5 Enquiries → Quotations (B2B-ish flow)
- **User does:** receive product enquiries from buyers; respond; **convert an enquiry into a
  quotation**; issue quotations with line items; respond to buyer counters; buyer accepts →
  becomes an order.
- **Implementation:** `GET /enquiries`, `POST /enquiries/{id}/respond`,
  `POST /enquiries/{id}/convert`; `GET/POST /quotations`, `GET /quotations/{id}`,
  `POST /quotations/{id}/respond`. (Buyers raise enquiries via
  `POST /products/{productId}/enquiries`.)

### 4.6 Reviews & Reputation
- **User does:** read product/shop reviews, post public replies.
- **Implementation:** `GET /reviews`, `POST /reviews/{ratingId}/respond` (shared
  `ratings.py` rails).

### 4.7 Offers & Coupons
- **User does:** create discount coupons (code, %, validity), view active offers.
- **Implementation:** `GET/POST /coupons`; buyer-side validation via
  `coupons.py` (`GET /v1/coupons`, `POST /coupons/validate`); promotions via `ads.py`.

### 4.8 Earnings, Reports & Insights
- **User does:** dashboard KPIs; earnings/payout view; sales reports (date range);
  AI/business insights.
- **Implementation:** `GET /dashboard`, `GET /earnings`, `GET /reports/sales`,
  `GET /insights`; deeper analytics via `analytics.py` (`GET /v1/analytics/seller`).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Order | `placed → accepted → packed → dispatched → delivered` (+ `cancelled`, `returned` via order_tracking) |
| Enquiry | `open → responded → converted (to quotation) | closed` |
| Quotation | `issued → countered ↔ … → accepted (→ order) | expired/rejected` |
| Coupon | `active → exhausted/expired` |

## 6. Cross-persona hand-offs

| Seller action | Other side | What happens |
|---|---|---|
| Lists products/stock | Customers (any persona shopping the mall) | products appear in `/mall` browse & search (`marketplace.py`) |
| Responds to enquiry / issues quotation | Buyer | buyer accepts → order created |
| Dispatches order | Buyer | timeline updates; POD on delivery |
| Creates coupon | Buyers | applied at checkout (`/coupons/validate`) |
| Receives review | shared ratings | shop/product reputation |

## 7. Notifications the seller receives

New order · new enquiry · quotation accepted/declined · low-stock signals · review posted ·
payout/earnings events · coupon redemption milestones. Delivery: in-app bell + FCM push.
