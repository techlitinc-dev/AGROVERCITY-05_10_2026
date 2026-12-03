# Persona: Transporter (Gadi) 🚚

| At a glance | |
|---|---|
| Persona id | `transporter` |
| Home route | `/transporter` |
| Frontend | `website/src/views/transporter/` |
| Primary routers | `transport`, `pickup`, `order_tracking`, `settlements` |
| Firestore collections | `vehicles`, `transport_bookings`, `transporter_settlements` (audit-logged, soft-delete) |
| Spec source | `backup/docs/superadmin-instructions/08-transport-fleet-and-dispatch.md` (**SOP-08**) + `25-settlements-commissions-and-payouts.md` (**SOP-25**) |
| Manual UAT | `manual_test/02_transporter.md` (TC-TRN-*) |

## 1. Who this persona is

The transporter runs the platform's on-demand rural logistics: registers a verified fleet,
keeps availability and location current, picks up jobs from the **job inbox** (farmer/vyapari
bookings), negotiates fares, executes trips with live tracking and **POD OTP**, issues digital
**bilty**, and is paid through nightly settlement batches minus platform commission. A **load
board** lets them bid on open loads instead of waiting for direct bookings.

## 2. Operational flow (step-by-step, per SOP-08)

1. **Register & verify** — register with phone+OTP, pick Transporter, complete KYC
   **[ADMIN: SOP-03]**. Add each vehicle with its commercial papers — **RC book, commercial
   insurance, fitness certificate** — which are **self-declared at onboarding (direct-connect: instantly
   bookable, `docReview: "self"`)**; the superadmin verifies or suspends them
   after the fact (`/v1/admin/transport/vehicles/{id}/verify`, ops
   `transporter_vehicles.approve/suspend`).
2. **Set up fleet** (`/transporter/fleet`) — capacity, type; set availability calendar;
   push live location so shippers and the admin **live dispatch map** can see active vehicles.
3. **Receive job** — a farmer/vyapari booking lands in the **job inbox** (`/transporter/inbox`).
   Fare is computed from the admin-managed **base fare + per-km pricing band for the district
   and vehicle class**; the transporter can accept, reject, or send a priced offer
   (counter-offers capped).
4. **Execute trip** — pickup confirmed → in-transit (live location updates) → delivered.
   Shipper watches the same milestone timeline.
5. **Close with POD** — at delivery the receiver reveals the **POD OTP**; transporter verifies
   it; digital **bilty** (lorry receipt) is issued. **[ADMIN]** audits the POD documentation
   before payout release (SOP-08 §3).
6. **Get paid** — the trip enters the **nightly settlement batch** (SOP-25): platform
   commission **10% (Transporter)** is deducted, net payout is approved on the admin payout
   dashboard and disbursed via **RazorpayX / NEFT** to the verified bank account. Payouts
   above ₹50,000 need dual-admin sign-off.

## 3. Cockpit map (frontend routes)

`/transporter` (home) · `/transporter/inbox` · `/transporter/fleet` · `/transporter/trips(/:id)` ·
`/transporter/bilty` · `/transporter/loads` · `/transporter/settlements` ·
`/transporter/ratings` · `/transporter/diary` · `/transporter/compliance` · `/transporter/ads` ·
`/transporter/connections` · `/transporter/profile`

## 4. Execution flow (implementation, per module)

### 4.1 Fleet & vehicle verification
- **User:** add/edit/delete vehicles; availability windows; live location ping.
- **API:** `transport.py` — `POST /v1/transport/vehicles`, `GET /vehicles/my`,
  `PUT/DELETE /vehicles/{id}`, `GET /vehicles/{id}/calendar`,
  `PUT /vehicles/{id}/availability`, `POST /vehicles/{id}/location`,
  `GET/PUT /v1/transport/profile`. Public catalog: `GET /v1/transport/vehicles`.
- **Admin (SOP-08 §5):** `GET /v1/admin/transport/vehicles` (fleet + KYC doc status),
  `POST /v1/admin/transport/vehicles/{id}/verify` (approve commercial papers).

### 4.2 Job inbox, fare engine & negotiation
- **User:** accept/reject requests; offer/counter within the capped negotiation rounds.
- **API:** `GET /v1/transport/bookings`, `POST /bookings/{id}/accept | /reject`,
  `POST /bookings/{id}/offer`, `GET /bookings/{id}/offers`,
  `POST /bookings/{id}/offers/{offerId}/counter` (shipper: `.../accept`, `.../decline`).
- **Fare engine:** `POST /v1/transport/fare-estimate` — computed from admin-managed base
  fares and per-km bands (district × vehicle class, SOP-08 §3 "Manage").

### 4.3 Trip execution & dispatch oversight
- **User:** advance milestones via `PATCH /v1/transport/bookings/{id}`; timeline via
  `GET /bookings/{id}`; order-linked trips also in `order_tracking.py`
  (`GET /v1/orders/{id}/timeline`, `PATCH /orders/{id}/status`).
- **Admin:** `GET /v1/admin/transport/bookings`; manual intervention
  `PUT /v1/admin/transport/bookings/{id}/status` (no-shows, breakdowns) — every intervention
  writes an `audit_logs` record.

### 4.4 POD & bilty
- **User:** `GET /v1/transport/bookings/{id}/pod-otp` (shipper reveals),
  `POST /bookings/{id}/verify-pod-otp`, `POST /bookings/{id}/confirm-delivery`; bilty at
  `/transporter/bilty`.
- **Rule (SOP-08):** POD verification closes the trip **and gates payout** — admin audits
  POD docs before releasing settlement.

### 4.5 Load board / auction
- `GET /v1/transport/loads`, shipper posts `POST /loads`, transporter bids
  `POST /loads/{loadId}/bid`; winning bid converts to a booking.
- `GET /loads/{loadId}/bids` is owner-scoped: the load owner (and platform admin) see
  every bid; any other caller sees only their own applications — competing quotes are
  never exposed.

### 4.6 Settlements (SOP-25 execution flow)
- Nightly batch aggregates completed trips → settlement rows in `transporter_settlements`
  → commission deducted (**Transporter 10%**, configurable via
  `PUT /v1/admin/platform-config/commissions`) → admin approves net payout → bulk transfer
  (RazorpayX/NEFT) → `POST /v1/admin/settlements/{id}/mark-paid` with payment reference.
- Transporter sees rows at `/transporter/settlements`; holds are released only by
  **[ADMIN]** (`POST /v1/settlements/holds/{lineId}/release`).

### 4.7 Reputation, compliance & extras
- Ratings: `ratings.py` (`GET /v1/ratings/mine`, `POST /ratings/{id}/reply`); abusive
  ratings removable by admin (`DELETE /v1/admin/ratings/{id}`, SOP-22).
- Compliance docs at `/transporter/compliance` (admin-verified); ads via `ads.py`;
  pickup agents admin-managed (`/v1/admin/pickup-agents`).

## 5. Booking status lifecycle

```
requested → (transporter) accepted | rejected
          → (transporter) offer sent → shipper accept/decline/counter (capped rounds)
accepted → pickup_confirmed → in_transit → delivered → pod_verified → settled
pre-pickup → cancelled · admin can force status (audited) for disputes/breakdowns
```

## 6. Business rules & guardrails (from SOP-08/25)

1. Vehicle bookable only after admin paper verification (RC, insurance, fitness).
2. POD audit precedes payout release; settlement holds need admin release.
3. Commission: Transporter **10%** (platform-configurable); nightly batch reconciliation.
4. Payouts > ₹50,000 → dual-admin sign-off; all admin actions write immutable `audit_logs`
   (adminUid, timestamp, ip, previous/new state).
5. Collections soft-delete + audit-logged; DPDP masking on identity numbers.

## 7. Cross-persona hand-offs & notifications

| Trigger | Other persona | What happens |
|---|---|---|
| Booking created by farmer/vyapari | Shipper | job inbox entry + notification |
| Offer/counter exchanged | Shipper | capped negotiation, both notified |
| POD verified | Shipper + platform | trip closes; settlement batch picks it up |
| Admin verifies vehicle / releases hold | Superadmin | bookable fleet / payout released |

Notifications received: new booking request · offer accepted/declined/countered · booking
cancelled · POD verified · settlement released / hold placed · vehicle papers verified /
rejected **[ADMIN]** · new rating · load-award result.
