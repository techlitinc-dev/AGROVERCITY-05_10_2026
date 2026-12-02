# Persona: Women Hub (Mahila Gruh Udyog / SHG) 🪔

| At a glance | |
|---|---|
| Persona id | `womenHub` (aliases: `women_hub`, `womenShg`, `womanHub`) |
| Home route | `/womenHub` |
| Frontend | `website/src/views/womenhub/` |
| Primary router | `women_hub` (`/v1/women/...` owner side, `/v1/women-hub/...` public/buyer side) |
| Manual UAT | `manual_test/04_mahila_gruh_udyog.md` (TC-MGU-*) |
| Admin side | `admin_women_hub` **[ADMIN]** |

## 1. Who this persona is

The Women Hub persona serves women home-entrepreneurs and self-help groups (SHGs): run one
or more **home businesses** (papad, pickles, masala, tailoring…), list **products**, receive
**enquiries and orders**, keep a customer **khata** (records), track **household/enterprise
income**, and plan a **kitchen garden**. The public side (`/v1/women-hub/...`) lets any
buyer discover women-led businesses, order, and rate them.

## 2. Getting started (operational flow)

1. Register → pick **Women Hub / Mahila Gruh Udyog** → onboarding → KYC **[ADMIN]**
   (needed for payouts and public listing).
2. Create a **business** (`/womenHub/businesses`): name, category, story, service area.
3. Add **products** with photos and prices → business becomes discoverable.
4. Land on the **Women Hub dashboard** (`/womenHub`): orders, enquiries, income snapshot.

## 3. Cockpit map (frontend routes)

`/womenHub` (dashboard) · `/womenHub/businesses` (My Businesses) · `/womenHub/store`
(storefront/products) · `/womenHub/orders` · `/womenHub/enterprise` (income tracker) ·
`/womenHub/garden` (kitchen-garden planner)

## 4. Modules — operational + implementation flow

### 4.1 Businesses (multi-business owner side)
- **User does:** create/edit businesses; **pause** (temporarily stop orders) / **resume**;
  delete a business.
- **Implementation:** `women_hub.py` — `POST /v1/women/businesses`,
  `GET /women/businesses(/​{id})`, `PUT /women/businesses/{id}`,
  `POST /businesses/{id}/pause | /resume`, `DELETE /women/businesses/{id}`.
  Views: `MyBusinessesView.tsx`, `DashboardView.tsx`.

### 4.2 Products (storefront)
- **User does:** add/edit/delete products under a business (name, price, unit, photos,
  stock note).
- **Implementation:** `women_hub.py` — `POST /v1/women/businesses/{id}/products`,
  `PUT/DELETE /women/businesses/{id}/products/{productId}`.

### 4.3 Orders (owner side)
- **User does:** see orders per business; advance the **status** (accept → ready →
  delivered/completed; cancel with reason).
- **Implementation:** `women_hub.py` — `GET /v1/women/businesses/{id}/orders`,
  `POST /women/businesses/orders/{orderId}/status`.

### 4.4 Enquiries (owner side)
- **User does:** read buyer enquiries; respond (price, availability, custom order terms).
- **Implementation:** `women_hub.py` — `GET /v1/women/businesses/{id}/enquiries`,
  `POST /women/businesses/enquiries/{enquiryId}/respond`.

### 4.5 Customers & Khata Records
- **User does:** maintain a customer book per business; add customers; keep **records**
  (udhaar/credit entries, order notes) per customer; edit/delete entries.
- **Implementation:** `women_hub.py` — `GET/POST /v1/women/businesses/{id}/customers`,
  `PUT/DELETE /customers/{customerId}`, and nested records:
  `POST/PUT/DELETE /customers/{customerId}/records(/{recordId})`.

### 4.6 Enterprise Income Tracker
- **User does:** log and review household/enterprise income entries; see trends.
- **Implementation:** view `EnterpriseIncomeView.tsx`; income data rides on the business
  order/record rails in `women_hub.py`.

### 4.7 Kitchen Garden Planner
- **User does:** pick from **garden templates**; create a garden plan (crops, area,
  season); track plan steps; browse recommended garden crops.
- **Implementation:** `women_hub.py` — `GET /v1/women/garden-templates`,
  `GET/POST /women/garden-plans`, `PUT /garden-plans/{id}`, `GET /women/garden-crops`.
  View: `GardenPlannerView.tsx`.

### 4.8 Public marketplace side (buyers)
- **Any buyer** (customer, farmer, vyapari…) can: browse women-led businesses; open a
  business page; send an enquiry; place an order; cancel their order; rate the business.
- **Implementation:** `women_hub.py` — `GET /v1/women-hub/businesses(/​{id})`,
  `POST /women-hub/businesses/{id}/enquiries`, `POST /women-hub/businesses/{id}/orders`,
  `GET /women-hub/enquiries`, `GET /women-hub/orders`,
  `POST /women-hub/orders/{id}/cancel`, `POST /women-hub/businesses/{id}/rate`.

### 4.9 SHG features (savings & loans, per UAT suite)
- The manual UAT suite (`04_mahila_gruh_udyog.md`) also covers **SHG savings ledger**,
  **SHG directory & join requests**, and the **SHG loan fund** flows (website "My SHG" /
  mobile SHG tabs). These ride on the shared groups/savings services; treat the UAT doc as
  the operational source for those screens.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Business | `active ↔ paused → resumed` · `deleted` |
| Order (buyer side) | `placed → accepted → ready/in_progress → delivered/completed` (+ `cancelled` by buyer or owner) |
| Enquiry | `open → responded → (converted to order offline) | closed` |
| Garden plan | `created → in_progress (steps) → completed` |

## 6. Cross-persona hand-offs

| Women Hub action | Other side | What happens |
|---|---|---|
| Publishes business + products | All buyer personas | discoverable via `/v1/women-hub/businesses` |
| Responds to enquiry | Buyer | negotiation → order |
| Advances order status | Buyer | status notifications; completion → rating prompt |
| Rates flow (buyer rates business) | shared ratings | business reputation |
| KYC / public listing review | Superadmin | approve/suspend businesses **[ADMIN]** |

## 7. Notifications the owner receives

New enquiry · new order · order cancelled by buyer · rating received · business
approved/suspended **[ADMIN]** · payout events. Delivery: in-app bell + FCM push.

## 8. Notes

- The landing page card is "Mahila Gruh Udyog & SHG"; historical docs/commits may use
  `womenShg` — `PERSONA_ALIASES` in `website/src/lib/personas.ts` normalizes all variants to
  `womenHub`.
- Language support (English/हिन्दी among 9 languages) applies across the hub — important
  for this persona's primary audience.
