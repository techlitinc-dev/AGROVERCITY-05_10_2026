# Persona: Equipment Owner (CHC) 🚜

| At a glance | |
|---|---|
| Persona id | `equipmentOwner` (aliases: `equipmentRental`, `equipment_rental`) |
| Home route | `/equipment` |
| Frontend | `website/src/views/equipment/` |
| Primary routers | `equipment_owner`, `equipment_rental` (owner side), `equipment` (shared marketplace), `settlements` |
| Firestore collections | `equipment`, `equipment_slots`, `equipment_bookings` (audit-logged, soft-delete) |
| Spec source | **SOP-09** `backup/docs/superadmin-instructions/09-equipment-and-slot-management.md` + **SOP-25** (commission) |
| Renter side | the **Farmer** persona books machines — see [01_farmer.md](01_farmer.md) §4.7 |

## 1. Who this persona is

The equipment owner runs a **Custom Hiring Centre / Yantra rental** on the farm-mechanization
sharing platform: lists machines (tractors, harvesters, rotavators, laser levelers), sells
them in **4-hour Yantra time-slots** (max **2 slots/day** rule), confirms FPO bookings
instantly while private bookings pass through the owner's **approval queue**, handles
waitlists, logs job execution, manages damage claims and security-deposit forfeitures, and is
paid via settlement batches minus **12% (Equipment)** platform commission.

## 2. Operational flow (step-by-step, per SOP-09)

1. **Register & verify** — register → pick Equipment Owner → KYC **[ADMIN: SOP-03]**.
   Submit **rental verification documents**; the superadmin verifies **commercial machinery
   papers and operator licensing** before machines are publicly bookable
   (`PUT /v1/admin/equipment/{id}/verify`).
2. **List machines & pricing** (`/equipment/fleet`) — add machine with photos/specs; set
   **pricing rules** (per slot/hour/day); machines enter the marketplace inventory that
   admin can inspect (`GET /v1/admin/equipment`).
3. **Open the slot calendar** (`/equipment/availability`) — the platform slices availability
   into **4-hour slots**; the **max 2 slots/day** rule is enforced; farmers see open slots.
4. **Handle booking requests** (`/equipment/requests`) —
   - **FPO bookings confirm instantly** (no owner action needed);
   - **private bookings land in the owner's approval queue** → approve / reject / **counter**
     with revised price-terms (farmer accepts the counter → confirmed);
   - full slots push farmers to a **waitlist**.
5. **Execute the job** (`/equipment/jobs`) — check-in with photos at start; log execution
   (hours/acres, operator notes); complete.
6. **Handle incidents** — damage → file a **damage claim** with evidence; confirm repair
   estimate; resolve — including **security-deposit forfeiture** where applicable;
   admin oversees claims (`GET /v1/admin/equipment/damage-claims`) and resolves
   double-booking anomalies.
7. **Get paid** — completed bookings enter the settlement batch; **Equipment commission 12%**
   deducted (platform-configurable); payout to verified bank account; TDS statements
   available.

## 3. Cockpit map (frontend routes)

`/equipment` (owner home) · `/fleet` + `/machines` · `/availability` + `/calendar` ·
`/requests` · `/bookings` · `/jobs` · `/claims` · `/roi` · `/settlements` · `/market`
(browse as renter)

## 4. Execution flow (implementation, per module)

### 4.1 Fleet & pricing rules
- **API:** `equipment_owner.py` — `POST /v1/equipment`, `PUT /equipment/{id}`,
  `PUT /equipment/{id}/pricing-rules`, `GET /equipment/owner/fleet`.
- **Collections:** `equipment` (machine + status), slots derived into `equipment_slots`.

### 4.2 Slot engine & booking requests
- **Renter side:** `equipment.py` — `GET /v1/equipment`, `/{id}/slots`, `POST /{id}/quote`,
  `POST /slots/{id}/book`, `/slots/{id}/waitlist`, `/bookings/{id}/cancel`;
  demand posts: `equipment_rental.py` (`POST /v1/equipment/demand-posts`).
- **Owner side:** `equipment_owner.py` — `GET /v1/equipment/bookings/pending`,
  `GET /owner/requests`, `POST /bookings/{id}/approve | /reject | /counter`;
  counter acceptance: `POST /v1/equipment/bookings/{id}/counter/accept`.
- **Admin:** `GET /v1/admin/equipment/bookings` (bookings + waitlists),
  `DELETE /v1/admin/equipment/bookings/{id}` (force-cancel with refund).

### 4.3 Contracts, payments & invoices
- `equipment_rental.py` — `POST /v1/equipment/bookings/{id}/contract`, `/contract/esign`,
  `GET /contract/pdf`, `POST /bookings/{id}/payments`, `/refund`, `GET /invoice`.

### 4.4 Job execution & check-in
- `equipment_owner.py` — `GET/POST /v1/equipment/bookings/{id}/execution`,
  `POST /bookings/{id}/check-in` (+GET).

### 4.5 Damage claims, deposits & disputes
- Owner: `GET/POST /v1/equipment/owner/damage-claims`,
  `POST /owner/damage-claims/{id}/confirm-estimate`, `/resolve`.
- Disputes: `POST /v1/equipment/bookings/{id}/disputes`, `GET /disputes(/​{id})`,
  `POST /disputes/{id}/evidence`.
- **Admin:** `GET /v1/admin/equipment/damage-claims` — deposit forfeiture decisions are
  audited like all financial overrides.

### 4.6 Trust & safety
- Verification: `POST /v1/equipment-rental/verification/documents`,
  `GET /verification/status`, `GET /badge`; blacklist: `POST/GET/DELETE
  /v1/equipment-rental/blacklist(/{userId})`; risk flags: `GET /risk/farmers`;
  reports: `POST /reports`.

### 4.7 Maintenance & BI
- Maintenance: `POST /v1/equipment/{id}/maintenance`, `GET /owner/maintenance`.
- BI: `GET /v1/equipment/owner/dashboard`, `/owner/analytics`, `/owner/tds-statements`;
  `GET /v1/equipment-rental/demand-heatmap`, `/recommendations`, `/ranking/explain`,
  `/settlements`, `/commission`, `/monitoring/bookings`, `/policies`, `/reminders`.
- **Admin monitors FPO-vs-private utilization and pricing fairness** (SOP-09 §3).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Machine | `listed → papers_verified (admin) → bookable ↔ maintenance` |
| Booking | `requested → approved | rejected | countered → confirmed → checked_in → in_progress → completed → settled` (+ `cancelled`, admin force-cancel with refund; FPO path: instant `confirmed`) |
| Slot | `open → booked` (max 2/day per machine) `→ waitlist when full` |
| Damage claim | `filed → estimate_confirmed → resolved` (+ deposit forfeiture, admin oversight) |
| Verification | `documents_submitted → verified (badge) | rejected` **[ADMIN]** |

## 6. Business rules & guardrails (from SOP-09/25)

1. **4-hour Yantra slots; max 2 slots/day** per machine — enforced by the slot engine.
2. Machines bookable only after admin verification of machinery papers + operator license.
3. Commission: Equipment **12%** (platform-configurable); payouts > ₹50,000 → dual-admin
   sign-off; deposit forfeitures and force-cancels are audited financial overrides.
4. Admin resolves double-booking anomalies and mediates damage disputes.
5. Collections soft-delete + audit-logged; every admin action writes `audit_logs`.

## 7. Cross-persona hand-offs & notifications

| Owner action | Other persona | What happens |
|---|---|---|
| Lists machine + slots | Farmer | machine bookable in `/farmer/equipment` |
| Approves/counters booking | Farmer | confirmation → contract/payment rails |
| Check-in / execution logs | Farmer | shared job status; completion → settlement |
| Files damage claim | Farmer + Superadmin | claim resolution; possible deposit forfeiture |
| Blacklists renter | Farmer | blocked from owner's machines |

Notifications received: new booking request · counter accepted/declined · waitlist promoted ·
check-in reminders · job completion · damage-claim/dispute updates · settlement released /
hold · verification badge decisions · demand-heatmap digests.
