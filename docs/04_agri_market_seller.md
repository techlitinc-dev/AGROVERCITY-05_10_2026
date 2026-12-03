# Persona: Agri Market Seller (E-Market Shop) 🛍️

| At a glance | |
|---|---|
| Persona id | `agriMarketSeller` |
| Home route | `/agriMarketSeller` |
| Frontend | `website/src/views/agrimarketseller/` |
| Primary router | `agri_market_seller` (`/v1/agri-market-seller/*`) |
| Also uses | `user_products`, `coupons`, `offers`, `ads`, `analytics`, `marketplace`/`orders`/`order_tracking`, `ratings`, `diary`, `courses`/`gyan`, `content`, `referrals`, `gamification`, `tree`, `pnl`/`finance`, `land_records`, `chatbot`, `notifications` |
| Firestore collections | `products`, `orders`, `users/{uid}/cart`, `users/{uid}/addresses`, `products/{id}/reviews`, `payments` (SOP-06; audit-logged, soft-delete) |
| Spec sources | **`agrisellerinstructions.md`** (root — from `Agri_market_seller 21 nov.xlsx`, features Sr. 1–27) + **SOP-06** `06-marketplace-catalog-orders.md` |

## 1. Who this persona is

The Agri Market Seller runs a **retail shop on the e-market**: shop profile (no new KYC —
reuses platform verification), product catalog with variants/bulk pricing, stock ledger,
order fulfilment (accept → process → pack → ship → deliver), enquiries → quotations → orders,
coupons/offers, verified-purchase reviews with moderated responses, earnings reconciled with
the platform settlement system, ads, AI analysis, and sales reports.

## 2. Scope rules (from the instruction file — binding)

1. Features come **only** from the source sheet; fields, statuses and buttons are exactly
   the ones named there — not extended or re-interpreted.
2. Where the sheet is silent, reuse existing Agrovercity platform conventions — **no new
   external services** (no new KYC workflow, no new payment gateway, no external AI).
3. **Sr. 21 is absent in the source sheet** — the gap is preserved deliberately.
4. "Where applicable / where available" fields (compliance attributes, tracking status) are
   **optional**, not mandatory.

## 3. Operational flow (a selling day, step-by-step)

1. **Set up shop** (Sr. 1) — shop name, bank details, delivery area, pickup address,
   documents. KYC/verification is **reused from the platform** — this module builds none.
2. **Morning check** (Sr. 2) — dashboard: revenue, orders received, product stats, ad
   performance, alerts + KPI strip (**enquiries, pending quotations, low stock, order
   status**) — each tile deep-links into its module.
3. **Top up stock** (Sr. 4) — record stock in/out; check availability vs **reserved stock**;
   low-stock threshold triggers alerts (feeds Sr. 2 KPI + Sr. 20 notifications).
4. **Work the order queue** (Sr. 5) — **accept / reject** new orders; progress
   **process → pack → ship → deliver**; handle cancellations; download invoices.
   Pack/ship steps link into the dispatch screen (Sr. 25): packing confirmation, dispatch
   date, delivery partner/reference, tracking status where available.
5. **Answer demand** (Sr. 22 → 23) — read farmer enquiries (requested quantity + product
   context), respond, **convert to quotation** (quotation number, items, unit price,
   quantity, discounts, taxes, delivery, validity, status); accepted quotations become
   orders (Sr. 5).
6. **Tune pricing & offers** (Sr. 3, 6, 24) — product catalog (title, photos, price, stock,
   category, status + variants, units, specifications, MOQ, batch/expiry, compliance where
   applicable); coupons with validity + usage stats; **bulk/quantity pricing** with
   quantity slabs and min/max order quantities.
7. **Promote & learn** (Sr. 8, 9) — ad campaigns (shop/products, targeting, performance)
   through the existing ad approval flow; AI analysis (demand forecast, pricing suggestions,
   sales insights) — enabled **only after marketplace data is reliable**.
8. **Close the books** (Sr. 7, 27, 17) — earnings (sales revenue, commission deduction,
   payout history — reconciled with the existing payment/settlement system); sales reports
   (daily/monthly sales, top products, order status, discounts, cancellations, returns,
   revenue); shop P&L / cash flow / party ledgers via the shared accounting modules.
9. **Reputation** (Sr. 26) — read **verified-purchase reviews**; submit a response that is
   held **subject to moderation rules** before display.

## 4. Cockpit map (frontend routes ↔ Sr. numbers)

`/agriMarketSeller` (Sr. 2 dashboard) · `/shop` (1) · `/products` (3, 24) · `/stock` (4) ·
`/orders` (5, 25) · `/enquiries` (22) · `/quotations` (23) · `/reviews` (26) ·
`/coupons` (6) · `/earnings` (7) · `/reports` (27) · `/insights` (9)
Shared pages cover Sr. 10–19: diary `/seller/diary`-style (10), Gyansetu (11), Agri News
(12), Refer & Earn (13), coins (14), Tree Hub (15), E-Market shopping `/mall` (16),
P&L (17), 7/12 (18), chatbot (19), notifications (20).

## 5. Execution flow (implementation, per Sr. number)

| Sr. | Feature | Implementation (existing modules per spec) |
|---|---|---|
| 1 | Shop profile & KYC (reuse) | `GET/PUT /v1/agri-market-seller/shop`; reuse `registration.py`, `users.py`, `bank_accounts.py`, `vault.py` — **no new KYC** |
| 2 | Dashboard | `GET /v1/agri-market-seller/dashboard` (revenue, orders, product stats, ad performance, alerts, KPI strip) |
| 3 | Products/Inventory | `GET /products`, `PUT /products/{id}/pricing` + `seller_products.py` (`POST /v1/seller/products` accepts both `seller` and `agriMarketSeller` personas)/`user_products.py` + `specs.py` (variants, units, specs, MOQ, batch/expiry) |
| 4 | Stock | `POST /stock/entries`, `GET /stock`, `GET /stock/movements` (availability, reserved, adjustment history) |
| 5 | Orders received | `GET /orders(/​{id})`, `POST /orders/{id}/action`, invoice via `orders.py`; lifecycle engine `orders.py` + `order_tracking.py` |
| 6 | Offers & discounts | `GET/POST /coupons`; `coupons.py` (`POST /v1/coupons/validate`), `offers.py` (bulk/quantity pricing, discount rules). Seller coupons are redeemable at mall checkout via the shared resolver (`resolve_coupon_for_cart`): platform coupons take precedence, a seller coupon applies only when every cart item belongs to that seller, and validity window / usage limits / exact paisa math are enforced with `usedCount` written back to `seller_coupons` |
| 7 | Earnings & payouts | `GET /earnings`; reconcile via `payments.py`, `settlements.py`, `purchase_settlement.py` — **no new payment provider** |
| 8 | Ads | `ads.py` + existing ad approval flow (**[ADMIN]** `services/approvals.py`) |
| 9 | AI analysis | `GET /insights`; in-platform AI only: `intelligence.py`, `ai_analysis.py` (`GET /v1/ai-analysis`) — gated on data reliability |
| 10 | Farm diary | shared `diary.py` (+ analytics) |
| 11 | Gyansetu | shared `courses.py`, `gyan.py`, `teachers.py` |
| 12 | Agri news | shared `content.py` |
| 13 | Refer & earn | shared `referrals.py` |
| 14 | Coin rewards | shared `gamification.py` (+ coins service) |
| 15 | Tree hub | shared `tree.py`, `nursery.py` |
| 16 | E-Market shopping | reuse `marketplace.py`, `wishlist.py` (open question preserved: seller shops as farmer persona vs shared page — until decided, reuse customer pages) |
| 17 | Profit & loss | shared `pnl.py`, `finance.py` (surfaced shop-scoped) |
| 18 | 7/12 & land records | shared `land_records.py` — profile-linked utility, outside the transaction flow |
| 19 | Chatbot | shared `chatbot.py` — **not a substitute for farmer-seller chat** (`chat.py`) |
| 20 | Notification center | `notifications.py` — types: new orders, payouts, ad approvals, enquiries, messages, quotations, low stock, cancellations |
| 22 | Enquiries | `GET /enquiries`, `POST /enquiries/{id}/respond`, `/convert`; buyer raises via `POST /products/{id}/enquiries` |
| 23 | Quotations | `GET/POST /quotations(/​{id})`, `POST /quotations/{id}/respond` |
| 24 | Bulk pricing & variants | dedicated pricing view over Sr. 3/6 fields (`PUT /products/{id}/pricing`) |
| 25 | Delivery & dispatch | `GET/PUT /v1/agri-market-seller/orders/{id}/dispatch` |
| 26 | Reviews | `GET /reviews`, `POST /reviews/{ratingId}/respond` — verified-purchase only; response moderated (`ratings.py` + moderation rules) |
| 27 | Sales reports | `GET /reports/sales` + `analytics.py` (`GET /v1/analytics/seller`) |

**Admin oversight (SOP-06):** product catalog & QR certificate verification, order
monitoring (`placed → confirmed → dispatched → delivered → cancelled`), manual Razorpay
refunds (`POST /v1/admin/marketplace/orders/{id}/refund`), review moderation, dealer
commission management.

## 6. Status pipelines (exactly as named in the spec)

- **Order:** `accept → process → pack → ship → deliver`, with `reject` at acceptance and
  cancellation handling. (Engine labels map onto `orders.py`/`order_tracking.py`.)
- **Enquiry:** response status tracked; convertible to quotation or order.
- **Quotation:** `status` + `validity` window; originates from enquiry; accepted → order.
- **Stock:** availability vs reserved stock; low-stock threshold → alert.

## 7. Cross-cutting entities (fields per spec)

Shop profile (name, bank details, delivery area, pickup address, documents) · Product
(title, photos, price, stock, category, status, variants, units, specs, MOQ, batch/expiry,
compliance) · Stock ledger (in/out, availability, reserved, movements, adjustments) · Order
(items, status, invoice) · Offer/coupon (code, validity, usage stats, bulk pricing, rules) ·
Payout (revenue, commission deduction, history) · Ad campaign (target, performance,
approval) · Enquiry (farmer, qty, product context, response status) · Quotation (number,
items, unit price, qty, discounts, taxes, delivery, validity, status) · Dispatch (packing,
date, partner/ref, tracking) · Review (verified-purchase flag, text, seller response,
moderation status) · Notification (8 types above).

## 8. Explicitly out of scope (do not add)

New KYC/verification workflow · new payment gateway or settlement engine · external AI
services · external chat apps or phone-number exposure · anything not listed in the sheet
(auctions/bidding, multi-warehouse, tax filing, courier-aggregator booking, seller
loans/insurance).

## 9. Cross-persona hand-offs & notifications

| Seller action | Other side | What happens |
|---|---|---|
| Lists products/stock | Buyers (any persona in `/mall`) | catalog + search (`marketplace.py`) |
| Converts enquiry → quotation → order | Farmer/buyer | quotation accepted becomes order |
| Ships order (dispatch sheet) | Buyer | timeline + delivery tracking |
| Submits review response | Superadmin | moderation before public display |
| Ad campaign | Superadmin | existing ad approval flow |

Notifications received (Sr. 20): new orders · payouts · ad approvals · enquiries · messages ·
quotations · low stock · cancellations.
