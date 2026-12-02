# Persona: Equipment Owner (CHC) 🚜

| At a glance | |
|---|---|
| Persona id | `equipmentOwner` (aliases: `equipmentRental`, `equipment_rental`) |
| Home route | `/equipment` |
| Frontend | `website/src/views/equipment/` |
| Primary routers | `equipment_owner`, `equipment_rental` (owner side), `equipment` (shared marketplace), `settlements` |
| Renter side | the **Farmer** persona books machines — see [01_farmer.md](01_farmer.md) §4.7 |

## 1. Who this persona is

The equipment owner runs a **Custom Hiring Centre**: lists machines (tractor, harvester,
drone…), sets pricing rules and availability, approves/counters booking requests from
farmers, logs job execution, handles damage claims and maintenance, and receives settlements
minus platform commission. Verification badges and a demand heatmap help them run a
trustworthy, busy fleet.

## 2. Getting started (operational flow)

1. Register → pick **Equipment Owner** → onboarding → KYC **[ADMIN]**.
2. Submit **rental verification documents** → earn the verified **badge**.
3. Add machines to the **fleet** (`/equipment/fleet` or `/equipment/machines`): type, model,
   photos, capacity; set **pricing rules** (per hour/day/acre, minimums).
4. Set availability calendar; go live in the equipment marketplace.

## 3. Cockpit map (frontend routes)

`/equipment` (owner home) · `/equipment/fleet` + `/equipment/machines` ·
`/equipment/availability` + `/equipment/calendar` · `/equipment/requests` ·
`/equipment/bookings` · `/equipment/jobs` · `/equipment/claims` · `/equipment/roi` ·
`/equipment/settlements` · `/equipment/market` (browse as renter)

## 4. Modules — operational + implementation flow

### 4.1 Fleet & Pricing
- **User does:** add/edit machines; set pricing rules; view the fleet list.
- **Implementation:** `equipment_owner.py` — `POST /v1/equipment`,
  `PUT /equipment/{id}`, `PUT /equipment/{id}/pricing-rules`, `GET /equipment/owner/fleet`.

### 4.2 Booking Requests (approval desk)
- **User does:** see pending requests (`/equipment/requests`); **approve**, **reject**, or
  **counter** with a revised price/terms; farmer accepts the counter → booking confirmed.
- **Implementation:** `equipment_owner.py` — `GET /v1/equipment/bookings/pending`,
  `GET /owner/requests`, `POST /bookings/{id}/approve | /reject | /counter`;
  farmer side: `equipment.py` (`/{id}/slots`, `/{id}/quote`, `/slots/{id}/book|waitlist`) and
  `equipment_rental.py` (`POST /equipment/bookings/{id}/counter/accept`).

### 4.3 Contracts, Payments & Invoices
- **User does:** generate a rental **contract** for a booking, collect e-sign, download the
  PDF; record payments/refunds; issue invoices.
- **Implementation:** `equipment_rental.py` — `POST /v1/equipment/bookings/{id}/contract`,
  `/contract/esign`, `GET /contract/pdf`, `POST /bookings/{id}/payments`, `/refund`,
  `GET /bookings/{id}/invoice`.

### 4.4 Job Execution & Check-in
- **User does:** track the job (`/equipment/jobs`); record execution logs (start/stop,
  hours/acres, operator notes); **check-in** the machine at job start with photos.
- **Implementation:** `equipment_owner.py` — `GET/POST /v1/equipment/bookings/{id}/execution`,
  `POST /bookings/{id}/check-in`, `GET /bookings/{id}/check-in`.

### 4.5 Damage Claims & Disputes
- **User does:** file a **damage claim** with evidence; confirm the repair estimate; resolve;
  raise/respond to rental disputes with evidence.
- **Implementation:** `equipment_owner.py` — `GET/POST /v1/equipment/owner/damage-claims`,
  `POST /owner/damage-claims/{id}/confirm-estimate`, `/resolve`; **[ADMIN]** oversight via
  `GET /v1/admin/equipment/damage-claims`. Disputes: `equipment_rental.py` —
  `POST /equipment/bookings/{id}/disputes`, `GET /disputes(/​{id})`,
  `POST /disputes/{id}/evidence`.

### 4.6 Maintenance
- **User does:** log maintenance events per machine; view the maintenance book.
- **Implementation:** `equipment_owner.py` — `POST /v1/equipment/{id}/maintenance`,
  `GET /owner/maintenance`.

### 4.7 Trust & Safety (verification, blacklist, risk)
- **User does:** upload verification docs, check badge status; **blacklist** a misbehaving
  renter; view risk flags on farmers; report issues.
- **Implementation:** `equipment_rental.py` — `POST /v1/equipment-rental/verification/documents`,
  `GET /verification/status`, `GET /badge`, `POST/GET/DELETE /blacklist(/{userId})`,
  `GET /risk/farmers`, `POST /reports`.

### 4.8 Business Intelligence & Money
- **User does:** owner dashboard KPIs; **ROI/analytics** per machine; demand heatmap;
  recommendations; ranking explanation; settlements, commission and TDS statements.
- **Implementation:** `equipment_owner.py` — `GET /v1/equipment/owner/dashboard`,
  `/owner/analytics`, `/owner/tds-statements`; `equipment_rental.py` —
  `GET /v1/equipment-rental/demand-heatmap`, `/recommendations`, `/ranking/explain`,
  `/settlements`, `/commission`, `/monitoring/bookings`, `/policies`, `/reminders`;
  settlement holds released by **[ADMIN]** (`settlements.py`).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Booking | `requested → approved | rejected | countered → (renter accepts) → confirmed → checked_in → in_progress → completed → settled` (+ `cancelled`) |
| Damage claim | `filed → estimate_confirmed → resolved` (+ admin review) |
| Dispute | `open → evidence → resolved` |
| Verification | `documents_submitted → verified (badge) | rejected` **[ADMIN]** |

## 6. Cross-persona hand-offs

| Owner action | Other persona | What happens |
|---|---|---|
| Lists machine + pricing | Farmer | machine appears in `/farmer/equipment` marketplace |
| Approves/counters booking | Farmer | farmer confirms, pays (contract + invoice rails) |
| Check-in / execution logs | Farmer | shared job status; completion triggers settlement |
| Files damage claim | Farmer + Superadmin | claim resolution, possible hold on settlement |
| Blacklists renter | Farmer | renter blocked from owner's machines |

## 7. Notifications the owner receives

New booking request · counter accepted/declined · check-in reminders · job completion ·
damage-claim updates · dispute events · settlement released / hold · verification badge
decisions · demand-heatmap digests. Delivery: in-app bell + FCM push.
