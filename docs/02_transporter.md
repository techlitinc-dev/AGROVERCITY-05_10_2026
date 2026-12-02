# Persona: Transporter (Gadi) 🚚

| At a glance | |
|---|---|
| Persona id | `transporter` |
| Home route | `/transporter` |
| Frontend | `website/src/views/transporter/` |
| Primary routers | `transport`, `pickup`, `order_tracking`, `settlements` |
| Also uses | `notifications`, `chat`, `ratings`, `ads`, `diary`, `support` |
| Manual UAT | `manual_test/02_transporter.md` (TC-TRN-*) |

## 1. Who this persona is

The transporter runs the platform's logistics: registers vehicles, keeps availability and
location current, picks up jobs from the **job inbox** (farmer/vyapari bookings), negotiates
fares, executes trips with live tracking and **POD OTP**, issues digital **bilty**, and
receives settlements. A **load board** lets them bid on open loads instead of waiting for
direct bookings.

## 2. Getting started (operational flow)

1. Register (`/register`) → pick **Transporter** → onboarding → set MPIN.
2. Complete **KYC** (verified by **[ADMIN]**) — required before payouts.
3. Add vehicles to the **fleet** (`/transporter/fleet`): type, capacity, registration;
   set availability calendar; add a primary bank account.
4. Land on the **Logistics Cockpit** (`/transporter`): pending requests, active trips,
   earnings snapshot.

## 3. Cockpit map (frontend routes)

`/transporter` (home) · `/transporter/inbox` (job inbox) · `/transporter/fleet` ·
`/transporter/trips` + `/transporter/trips/:id` · `/transporter/bilty` · `/transporter/loads`
(load board) · `/transporter/settlements` · `/transporter/ratings` · `/transporter/diary` ·
`/transporter/compliance` · `/transporter/ads` · `/transporter/connections` ·
`/transporter/profile`

## 4. Modules — operational + implementation flow

### 4.1 Fleet & Vehicle Management
- **User does:** add/edit/delete vehicles; set per-vehicle availability windows; push live
  location; view vehicle calendar.
- **Implementation:** `transport.py` — `POST /v1/transport/vehicles`, `GET /vehicles/my`,
  `PUT/DELETE /vehicles/{id}`, `GET /vehicles/{id}/calendar`,
  `PUT /vehicles/{id}/availability`, `POST /vehicles/{id}/location`. Public catalog for
  shippers: `GET /v1/transport/vehicles`. Profile: `GET/PUT /v1/transport/profile`.

### 4.2 Job Inbox & Negotiation
- **User does:** see incoming booking requests (from farmers/vyaparis); accept or reject;
  or send a priced **offer**, handle counter-offers (negotiation cap); the shipper can
  accept/decline/counter in return.
- **Implementation:** `transport.py` — `GET /v1/transport/bookings` (inbox filter),
  `POST /bookings/{id}/accept | /reject`; negotiation: `POST /bookings/{id}/offer`,
  `GET /bookings/{id}/offers`, `POST /bookings/{id}/offers/{offerId}/counter`
  (shipper side: `.../accept`, `.../decline`). Fare tool: `POST /v1/transport/fare-estimate`.

### 4.3 Trip Execution (state machine)
- **User does:** run the trip through its milestones — confirm pickup, mark in-transit,
  update status, confirm delivery; shipper sees the same timeline live.
- **Implementation:** `transport.py` — `PATCH /v1/transport/bookings/{id}` drives status
  transitions; `GET /bookings/{id}` returns the milestone timeline. Order-linked trips also
  surface in `order_tracking.py` (`GET /v1/orders/{id}/timeline`,
  `PATCH /orders/{id}/status`).

### 4.4 Proof of Delivery (POD) & Bilty
- **User does:** at delivery, ask the receiver for the **POD OTP** (the shipper/farmer
  reveals it), verify it to close the trip; issue/view the digital **bilty** (lorry receipt)
  at `/transporter/bilty`.
- **Implementation:** `GET /v1/transport/bookings/{id}/pod-otp` (shipper side),
  `POST /bookings/{id}/verify-pod-otp`, `POST /bookings/{id}/confirm-delivery`.
  POD verification is the trigger for settlement release.

### 4.5 Load Board / Auction
- **User does:** browse open loads posted by shippers (`/transporter/loads`), place bids,
  win the load → it converts into a booking.
- **Implementation:** `transport.py` — `GET /v1/transport/loads`, `POST /loads` (shipper
  posts), `POST /loads/{loadId}/bid`.

### 4.6 Money — Settlements, Expenses, P&L
- **User does:** track settlements per trip (`/transporter/settlements`), log trip expenses
  in the diary, view receipts; payout to verified bank account after POD; platform commission
  is deducted automatically.
- **Implementation:** `settlements.py` (settlement lines & holds — holds are released by
  **[ADMIN]**: `POST /v1/settlements/holds/{lineId}/release`); trip financials ride on the
  booking record; diary via `diary.py`.

### 4.7 Reputation, Compliance & Extras
- **Ratings:** receive shipper ratings, reply — `ratings.py` (`GET /v1/ratings/mine`,
  `POST /ratings/{id}/reply`); UI `/transporter/ratings`.
- **Compliance:** documents/permits surface at `/transporter/compliance` (admin-verified).
- **Ads:** promote services (`ads.py`, `/transporter/ads`).
- **Connections/chat:** shipper chat rooms open from bookings (`chat.py`,
  `/transporter/connections`).
- **Pickup agents:** platform pickup agents (managed by admin via
  `pickup.py` `/v1/admin/pickup-agents`) can be assigned for order pickups —
  `GET /v1/pickup/agents`.

## 5. Booking status lifecycle

```
requested → (transporter) accepted | rejected
          → (transporter) offer sent → shipper accept/decline/counter (capped rounds)
accepted → pickup_confirmed → in_transit → delivered → pod_verified → settled
any pre-pickup state → cancelled (by shipper or transporter, per rules)
```

Illegal transitions (e.g. cancel after delivery) are rejected server-side.

## 6. Cross-persona hand-offs

| Trigger | Other persona | What happens |
|---|---|---|
| Farmer/vyapari creates booking | Shipper | lands in transporter job inbox |
| Transporter sends offer | Shipper | accept/decline/counter notification |
| POD OTP verified | Shipper + platform | trip closes; settlement released minus commission |
| Transporter bids on load | Shipper | load award → booking created |
| Shipper rates trip | shared ratings | reputation score updates |

## 7. Notifications the transporter receives

New booking request · offer accepted/declined/countered · booking cancelled · POD verified ·
settlement released / hold placed **[ADMIN]** · new rating · load-award result · compliance
document expiry. Delivery: in-app bell + FCM push.
