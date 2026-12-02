# Persona: Women Hub (Mahila Gruh Udyog / SHG) 🪔

| At a glance | |
|---|---|
| Persona id | `womenHub` (aliases: `women_hub`, `womenShg`, `womanHub`) |
| Home route | `/womenHub` |
| Frontend | `website/src/views/womenhub/` |
| Primary router | `women_hub` (`/v1/women/...` owner side, `/v1/women-hub/...` public/buyer side) |
| Firestore collections | `women_businesses`, `women_business_orders`, `garden_crops`, `home_enterprise_months`, `home_enterprise_expenses` |
| Spec source | **`womeninstructions.md`** (root — from `womenhub 21nov.xlsx`, Part A Sr. 1–23 + Part B Sr. 1–6) + **SOP-24** (women & SHG admin) |
| Manual UAT | `manual_test/04_mahila_gruh_udyog.md` (TC-MGU-*) |

## 1. Who this persona is

Women home-entrepreneurs and SHG members run one or more **home businesses** (tiffin/dabba
service, tailoring, pickle-papad unit, ghee, dairy…), sell through a storefront, respond to
demands and enquiries, keep a customer khata, track **enterprise income** (profit = revenue
− cost per product per month), plan a **nutrition-focused kitchen garden** with a strict
growth-stage tracker, and use shared platform rails (diary, ads, courses, coins, tree hub,
chatbot) — with a farmer-facing directory that exposes **no phone numbers** (in-app chat only).

## 2. Scope rules (from the instruction file — binding)

1. Features come **only** from the source sheet; fields, statuses, buttons exactly as named.
2. Sheet numbering is preserved: Women Hub list skips Sr. 3.0 and 8.0 — the gaps are in the
   source, not omissions.
3. Where the sheet is silent, reuse platform conventions — **no new external services**:
   no payment gateway (sheet says order/payment **alerts**, not processing), no
   phone/SMS/WhatsApp exposure (in-app chat only), no external maps API (distance filter uses
   platform location data).

## 3. Part A — Women Hub operational flow (woman-facing, per Sr. no.)

### A1. Dashboard (Sr. 1) — `/womenHub`
Widgets pulling **only** from other Women Hub modules: kitchen-garden growth stages ·
**Total business** count · enterprise profit total · latest notifications · **Indian
calendar** (Saka date, computed in-app ±1 day) · reminders (garden water/fertilizer +
alerts). Implementation: `GET /v1/women/dashboard` (includes `businesses.count/activeCount`
+ `calendar`).

### A2. My Business & Management (Sr. 2) — `/womenHub/businesses`
- "Create Business" form with fields exactly: **business name, category, what the business
  does, photo, service area, working days/time**. A woman can own **multiple** businesses.
- "My Businesses" list + search bar (searches only her own businesses).
- Detail/edit with **edit / pause / delete**; per-business **products, orders, enquiries,
  ratings**.
- Implementation: `POST/GET/PUT /v1/women/businesses`, `POST /businesses/{id}/pause|resume`,
  `DELETE` (cascade), `q` search; detail aggregates sub-collections.

### A3. Kitchen Garden Planner (Sr. 4) — `/womenHub/garden`
- Vegetable catalog with **nutrition tags** (iron/vitamin); seed list ≥ spinach, methi,
  tomato, carrot, drumstick.
- Crop tracker with the exact stage pipeline **`sowing → sprout → vegetative → flowering →
  harvest`** (validated transitions).
- Seasonal planner; **water/fertilizer reminders** (feed dashboard + notifications);
  **yield log** per crop.
- Implementation: `garden_crops` collection; `GET /v1/women/garden-templates`,
  `GET/POST/PUT /v1/women/garden-plans`, `GET /v1/women/garden-crops`.

### A4. Home Enterprise Income (Sr. 5) — `/womenHub/enterprise`
- Product lines **pickle, papad, ghee** — add/edit with **quantity, price**.
- Monthly figures per product: revenue − cost = **profit**; **auto-calculated monthly total
  profit**; **expense entries**; **profit graph**; **export ledger** (CSV).
- Implementation: `home_enterprise_months`, `home_enterprise_expenses`;
  `GET /v1/women/home-enterprise/ledger`, `/graph`, `/export`.

### A5. Requirements / Demand Board (Sr. 6)
- View customer buy demands (vegetables, ghee, papad…); **respond with offer/price**;
  **accept/decline**; in-app **chat window**.
- Implementation: shared `demands.py` + `offers.py` + `chat.py`.

### A6. My Orders & Track (Sr. 7) — `/womenHub/orders`
- Orders where the woman is seller (from farmer orders + e-market); tracking pipeline
  exactly: **`packed → pickup → in transit → delivered`**.
- Implementation: `women_business_orders`; `GET /v1/women/businesses/{id}/orders`,
  `POST /women/businesses/orders/{id}/status`.

### A7. AI Analysis (Sr. 9)
Five report blocks, computed **only from in-platform data**: savings-group trend · loan
repayment health · garden yield prediction (avg yield/crop × active crops, deterministic) ·
livestock productivity · enterprise best-seller & price suggestion.
Implementation: `GET /v1/women/insights`.

### A8–A21. Shared-rail modules (reused, not rebuilt)
| Sr. | Feature | Rail |
|---|---|---|
| 10 | Give Advertisement (own products, target **village/district**) | `ads.py` |
| 11 | Gyansetu (tailoring, food processing, SHG bookkeeping; enroll + progress) | `courses.py`/`gyan.py` |
| 12 | Agri News (view all, share) | `content.py` |
| 13 | Diary (calendar notes: **name, quantity, price, Buy OR Sell**; search, delete) | `diary.py` |
| 14 | Refer & Earn (code, share, rewards, referred users) | `referrals.py` |
| 15 | Coin Rewards / Krushi Ratna (balance, earn/redeem history) | `gamification.py` |
| 16 | Tree Hub (search name/place/NGO-nursery; save, request, note; nursery profile; **chat unlocks only after request accepted**) | `tree.py`/`nursery.py` |
| 17 | Agri Market / Shopping (search, saved, order, chat; shopping profile = address, name, history, ratings, reviews) | `marketplace.py`/`wishlist.py` |
| 18 | My Seller Store (pickle/papad/ghee; stock, pricing, orders, ratings) | `seller_products.py`/`user_products.py` |
| 19 | Finance CEO (P/L graph, notes, search, history, purchase/sell, auto calculations) | `finance.py`/`pnl.py` |
| 20 | 7/12 & Land Records (**view & download PDF linked to profile only**) | `land_records.py` |
| 21 | Chatbot (reads her garden/livestock/enterprise data; history; **mic, keypad, camera, image upload**) | `chatbot.py` |
| 22 | Ratings & Reviews (self rating view; ratings she gave farmer-buyers; **reply to reviews**) | `ratings.py` |
| 23 | Notifications — exactly: **deposit due · vaccination due · loan approve/repay · order/payment alerts** | `notifications.py` |

## 4. Part B — farmer-facing flows (cross-persona, marked NEW in the sheet)

1. **Discover Women Hub Businesses (B1)** — directory of all Women Hub businesses; filters
   **category + distance** (haversine on profile coords); search; cards show exactly
   **photo, name, category, rating, location**. `GET /v1/women-hub/businesses`.
2. **Business Profile / Store (B2)** — what it does, products (photo/price/stock,
   out-of-stock hidden), ratings & reviews, working days/time; buttons exactly
   **Enquire, Order, Chat**; **no phone number exposed** (test-asserted).
   `GET /v1/women-hub/businesses/{id}`.
3. **Post Buy Demand (B3)** — fields exactly **product name, quantity, expected price,
   needed-by date**; view offers; accept/decline; chat. (`demands.py`+`offers.py`.)
4. **My Orders & Track (B4)** — farmer's orders to Women Hub/e-market; pipeline exactly
   **`placed → accepted → packed → pickup → in transit → delivered`**; **cancel only before
   acceptance** (stock restored on cancel).
5. **Post Requirement (B5)** — on any Women Hub product/service: **product + quantity +
   message**; enquiry history with status exactly **pending / responded**.
   `POST /v1/women-hub/businesses/{id}/enquiries`, `GET /v1/women-hub/enquiries`,
   woman responds via `POST /v1/women/businesses/enquiries/{id}/respond`.
6. **Chat (B6)** — 1:1 in-app: text, images, documents, product sharing; history persisted;
   **no external apps**. (`chat.py`, rooms opened via `/v1/chat/direct`.)

## 5. Status pipelines (exactly as in the sheet)

- Woman's order tracking: `packed → pickup → in transit → delivered`
- Farmer's order tracking: `placed → accepted → packed → pickup → in transit → delivered`
  (cancel before `accepted` only)
- Crop growth: `sowing → sprout → vegetative → flowering → harvest`
- Enquiry: `pending → responded`
- Demand: `open → offer made → accepted / declined`
- Business: `active ↔ paused` (+ delete with cascade)

## 6. Implementation status (from the instruction file, 2026-11-23)

**Built & tested** (backend `women_businesses` + `women` extensions; 22 new tests + 21
existing green; website views + routes wired):
A2 businesses CRUD · B1 directory (+distance filter) · B2 public store (no phone) ·
B5 requirements · A6/B4 order pipelines with cancel rules · A3 garden planner ·
A4 enterprise income (ledger/graph/CSV) · A1 dashboard blocks · A7 yield prediction.
Frontend: `website/src/lib/api/womenHub.ts`; views `MyBusinessesView`, `GardenPlannerView`,
`EnterpriseIncomeView` (+ farmer-side directory/profile/orders views).

**Deliberately reused** (per "no external features"): A5/B3, A8–A21 modules listed in §3.

**Known gaps (explicitly flagged in the spec):**
- A2 per-business "orders" come only from the Women Hub order flow; e-market orders are not
  yet merged into the business view (sheet says "from farmers/e-market").
- Woman-side dashboard UI does not yet render the `businesses`/`calendar` blocks (backend
  fields ready).

## 7. Business rules & guardrails

1. **Privacy by design:** no phone numbers in public payloads; chat in-app only; distance
   filter uses platform coordinates, no external maps API.
2. Order cancel restores stock; invalid transitions rejected server-side.
3. AI analysis reads only in-platform data listed in the sheet.
4. Admin (SOP-24 / `admin_women_hub`): business approval/suspension, SHG program oversight;
   all admin actions audited.

## 8. Cross-persona hand-offs & notifications

| Women Hub action | Other side | What happens |
|---|---|---|
| Publishes business + products | Farmer/buyers | directory cards (photo/name/category/rating/location) |
| Responds to enquiry (pending→responded) | Farmer | enquiry history updates; chat unlocks |
| Advances order status | Farmer | pipeline tracker; cancel window closes at `accepted` |
| Accepts tree request | Nursery/NGO | **chat unlocks only after acceptance** |
| Buyer rates business | shared ratings | reputation on cards & store |

Notifications received (exactly per sheet): deposit due reminder · vaccination due alert ·
loan approve/repay alert · order/payment alerts — plus enquiry/order events via the shared
inbox.
