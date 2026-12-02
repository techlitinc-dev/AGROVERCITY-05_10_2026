# Persona: Farm Landlord 🏡

| At a glance | |
|---|---|
| Persona id | `landlord` (aliases: `farmLandlord`, `farm_landlord`) |
| Home route | `/landlord` |
| Frontend | `website/src/views/landlord/` |
| Primary routers | `land`, `land_ops`, `land_records`, `contracts` |
| Related doc | `farmer-landlord-summary.md` (farmer↔landlord connections) |

## 1. Who this persona is

The farm landlord monetizes land: registers **plots**, publishes **listings** for lease,
handles **lease requests** from farmers (accept/reject/counter), executes **leases** with
agreement PDFs, collects **rent**, manages renewals/termination/handover, tracks
**harvest declarations** and expenses, and watches a **profit dashboard**. A leads CRM and
document verification keep the pipeline trustworthy.

## 2. Getting started (operational flow)

1. Register → pick **Farm Landlord** → onboarding → KYC **[ADMIN]**.
2. Add plots (`/landlord/plots`): survey no., area, soil, water, location.
3. Create a **listing** from a plot (`/landlord/listings`): photos, expected rent, terms;
   attach ownership documents → request **verification** (`/landlord/verification`).
4. Start receiving lease requests and leads.

## 3. Cockpit map (frontend routes)

`/landlord` (home) · `/landlord/plots` · `/landlord/listings` + `/landlord/listings/:id` ·
`/landlord/requests` (lease requests) · `/landlord/inbox` · `/landlord/leases/:id` ·
`/landlord/rent` · `/landlord/leads` (CRM) · `/landlord/profit` · `/landlord/connections` ·
`/landlord/verification`

## 4. Modules — operational + implementation flow

### 4.1 Plots (land bank)
- **User does:** CRUD plots; record per-plot expenses.
- **Implementation:** `land.py` — `GET/POST/PUT/DELETE /v1/land/plots`;
  `land_ops.py` — `POST/GET /v1/land/plots/{id}/expenses`.

### 4.2 Listings (lease marketplace)
- **User does:** create/edit listings; add photos; set availability; use **price
  suggestion**; **boost** a listing; view/save/waitlist counts; attach documents and request
  document verification **[ADMIN]**.
- **Implementation:** `land.py` — `POST /v1/land/listings`, `GET /listings(/mine)`,
  `PUT/DELETE /listings/{id}`, `POST /listings/{id}/documents`, `/verify-documents`;
  `land_ops.py` — `POST /listings/{id}/photos`, `PUT /availability`,
  `GET /v1/land/price-suggestion`, `POST /listings/{id}/boost`, `/view`; renter-side save/
  waitlist: `/save`, `/waitlist`, `GET /saved-listings`, `/waitlist/mine`.

### 4.3 Lease Requests (negotiation)
- **User does:** see incoming requests (`/landlord/requests`); **accept**, **reject**, or
  **counter**; share contact on acceptance; record the outcome; farmer sees status under
  "my requests".
- **Implementation:** `land.py` — `POST /v1/land/lease-requests` (farmer),
  `GET /lease-requests` (landlord inbox), `/{id}/accept`, `/reject`, `/counter`,
  `/accept-contact`, `/outcome`, `GET /lease-requests/mine` (farmer).
  Requirements board (farmers post "land wanted"): `POST /v1/land/requirements`,
  `GET /requirements/browse`, `/{id}/respond`, `/responded`.

### 4.4 Leases & Agreements
- **User does:** manage active leases (`/landlord/leases/:id`); download the **agreement
  PDF**; renew (either side proposes, other responds); **terminate**; record **handover**.
- **Implementation:** `land.py` — `GET/POST/PUT/DELETE /v1/land/leases`,
  `GET /leases/{id}/agreement-pdf`; `land_ops.py` — `GET /v1/land/tenancies`,
  `POST /leases/{id}/renew`, `GET /renewals`, `POST /lease-renewals/{id}/respond`,
  `POST /leases/{id}/terminate`, `POST/GET /leases/{id}/handover`.

### 4.5 Rent Collection
- **User does:** view rent dues; record rent payments against a lease.
- **Implementation:** `land.py` — `POST /v1/land/leases/{id}/payments`,
  `GET /leases/{id}/payments`; `land_ops.py` — `GET /v1/land/rent/dues`.

### 4.6 Harvest Share & Settlements
- **User does:** receive **harvest declarations** from tenant farmers (crop, yield, share);
  settle the declared share.
- **Implementation:** `land_ops.py` — `POST /v1/land/leases/{id}/harvest-declarations`,
  `GET .../harvest-declarations`, `POST .../{declId}/settle`.

### 4.7 Leads CRM & Connections
- **User does:** manage enquiry **leads** (status pipeline, notes); view farmer connections.
- **Implementation:** `land_ops.py` — `GET /v1/land/leads`,
  `POST /leads/{id}/status`, `POST /leads/{id}/notes`, `DELETE /leads/{id}`;
  generic leads rails in `leads.py`. Farmer-side "My Connections" shows the landlord link
  (`views/farmer/FarmerLandConnectionsSection.tsx`).

### 4.8 Profit Dashboard & Reviews
- **User does:** portfolio profit view (rent + harvest share − expenses), export; listing
  reviews.
- **Implementation:** `land_ops.py` — `GET /v1/land/profit-dashboard`,
  `/profit-dashboard/export`, `POST/GET /listings/{id}/reviews`;
  analytics: `GET /v1/land/analytics` (`land.py`).

### 4.9 Land Records (7/12)
- Search/import official records to back listings — `land_records.py`
  (`GET /v1/land-records/search`, `/{id}/pdf`, `/{id}/import`); admin doc review via
  `admin_land_docs` **[ADMIN]**.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Listing | `draft → live (verified?) → leased/paused → closed` (+ boost cycles) |
| Lease request | `pending → accepted | rejected | countered ↔ … → outcome recorded` |
| Lease | `active → renewed ↔ … → terminated → handover_complete` |
| Rent | `due → paid (recorded) → overdue (in dues list)` |
| Harvest declaration | `declared → settled` |

## 6. Cross-persona hand-offs

| Landlord action | Other persona | What happens |
|---|---|---|
| Publishes listing | Farmer | farmer browses, saves, waitlists, requests lease |
| Accepts lease request | Farmer | lease created; agreement PDF both sides |
| Records rent payment | Farmer | dues clear; receipt trail |
| Settles harvest declaration | Farmer | share payout recorded |
| Submits docs for verification | Superadmin | verified badge on listing |

## 7. Notifications the landlord receives

New lease request · counter responses · rent due/overdue · renewal proposed/answered ·
termination/handover events · harvest declaration filed · new lead · listing verified /
document rejected · new review. Delivery: in-app bell + FCM push.
