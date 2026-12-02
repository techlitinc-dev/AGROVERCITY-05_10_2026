# Persona: Gurukul Instructor 🎓

| At a glance | |
|---|---|
| Persona id | `instructor` (alias: `teacher`) |
| Home route | `/instructor` (learner surface at `/academy`) |
| Frontend | `website/src/views/academy/` |
| Primary routers | `teachers` (`/v1/teachers/*`), `courses` (`/v1/courses*`), `gyan` |
| Firestore collections | `courses`, `course_purchases`, `users/{uid}/role_profiles` |
| Spec sources | **SOP-27** `backup/docs/superadmin-instructions/27-instructor-courses-and-podcasts.md` + **SOP-20** (content CMS/workshops) |
| Admin side | `admin_gurukul` + `/v1/admin/courses/*` **[ADMIN]** |

## 1. Who this persona is

The instructor (प्रशिक्षक) sells knowledge: structured **course materials** (PDF/DOC/PPT/ZIP),
**audio podcasts**, and **video podcasts**, plus live batches with sessions, attendance,
assignments, and verifiable certificates. **Every upload enters `pendingReview` and must be
approved by a superadmin before it becomes purchasable** — instructors cannot self-publish.
Paid sales are commissioned at **10%** (platform constant `DEFAULT_COMMISSION_PERCENT`), with
instructor earnings accrued per course and cleared through the settlements module.

## 2. Operational flow (step-by-step, per SOP-27)

1. **Register as instructor** — pick Gurukul Instructor; the role profile requires at least
   one **expertise** area (`InstructorRoleProfile.expertise`, non-empty — validated like all
   role profiles). KYC via the standard pipeline **[ADMIN: SOP-03]** — superadmins verify
   instructor identity **before approving high-value content**.
2. **Build content** (`/instructor/course-builder`) — create course: title, description,
   **kind** (`courseMaterial` | `audioPodcast` | `videoPodcast`), language, category, price,
   thumbnail, media. Upload → status **`pendingReview`**.
3. **Wait for moderation** — superadmin reviews in the **review queue** (default filter
   `pendingReview`) with media/thumbnail preview:
   - **प्रकाशित करें (Publish)** → course goes live in the farmer storefront;
   - **अस्वीकृत (Reject)** → **mandatory reason**, shown verbatim to the instructor in-app;
     instructor edits and resubmits (edit of an unpublished course re-enters review).
4. **Run batches** (`/instructor/batches`) — create batches, schedule sessions, mark
   attendance; set weekly availability.
5. **Handle enrolments & enquiries** — approve enrolment requests; for paid enquiries:
   quote → counter → accept.
6. **Teach & certify** — grade assignments, answer Q&A, post announcements, chat 1:1;
   issue **certificates** (publicly verifiable; revocable).
7. **Get paid** — purchases are Razorpay-verified; each paid purchase snapshots the
   commission % and accrues `commissionRupees` / `instructorEarningsRupees` on the course;
   the settlements module clears instructor payouts.

## 3. Cockpit map (frontend routes)

Instructor: `/instructor(/home|/dashboard)` · `/courses(/:id/edit)` · `/course-builder` ·
`/batches` · `/enquiries` · `/enrollment-requests` · `/students` · `/assignments` ·
`/certificates` · `/chat`
Learner (all personas): `/academy` · `/academy/courses/:id/learn` ·
`/academy/courses/:id/certificate` · `/academy/my-learning` · `/academy/instructors(/:id)`

## 4. Execution flow (implementation, per module)

### 4.1 Course marketplace (SOP-27 API contract)
Instructor/user endpoints (`courses.py`, user-authenticated):

| Method & path | Behavior |
|---|---|
| `POST /v1/courses` | instructor-only create → `pendingReview` |
| `GET /v1/courses/mine` | own courses, all statuses |
| `PUT /v1/courses/{id}` | owner edit (unpublished only) → re-enters review |
| `DELETE /v1/courses/{id}` | owner delete (unpublished only) |
| `GET /v1/courses` | learner browse — **published only, featured first**, `isPurchased` annotated |
| `GET /v1/courses/{id}` | detail; **`mediaUrl` hidden unless purchased/claimed/owner** (server-enforced) |
| `POST /v1/courses/{id}/purchase` | free → instant entitlement; paid → Razorpay order |
| `POST /v1/courses/purchases/verify` | signature-verified entitlement; updates sales & earnings |
| `GET /v1/courses/purchased/list` | buyer's library |

Admin endpoints (superadmin claim required):

| Method & path | Behavior |
|---|---|
| `GET /v1/admin/courses/queue?status=pendingReview\|published\|rejected\|all` | review queue, newest first |
| `POST /v1/admin/courses/{id}/review` | `{action: publish\|reject, reason?}` — reason **required** on reject; writes `audit_logs` (`REVIEW_COURSE`) |
| `POST /v1/admin/courses/{id}/feature` | `{isFeatured}` — published only; featured sort first |
| `GET /v1/admin/courses/report` | KPIs: counts by status, sales, free claims, GMV, commission, instructor earnings |

### 4.2 Purchase & entitlement rules (SOP-27 §6)
- Purchase docs keyed **`{userId}_{courseId}`** — idempotent; re-purchase short-circuits.
- `paid` only via **Razorpay signature verification** (dev signature accepted only when no
  secret configured). No card data stored.
- **Instructors cannot buy their own courses.**
- Media entitlement is **server-enforced** — never rely on client-side hiding.

### 4.3 Teaching operations (batches, attendance, assignments, certificates)
- `teachers.py` — profile/credentials: `GET/PUT /v1/teachers/me`, `POST /me/credentials`;
  courses: `POST /courses/create`, `GET /courses/mine`; batches/sessions/attendance:
  `GET/POST /batches`, `POST /batches/{id}/sessions`, `PUT /availability`,
  `GET/POST /sessions/{id}/attendance`; students: `GET /students`,
  `GET /courses/{id}/students`, `GET /students/{id}`; assignments:
  `GET /assignments`, `POST /assignments/{id}/grade`; certificates:
  `POST /courses/{id}/students/{sid}/certificate`, `GET /certificates/verify/{cid}`
  (public), `POST /certificates/{id}/revoke`, `GET /certificates/{id}/download`;
  enquiries: `GET /enquiries`, `POST /enquiries/{id}/quote | /counter | /accept`;
  announcements + chat: `POST/GET /courses/{id}/announcements`, `POST /chat/open`,
  `GET /chat/rooms`.
- Curriculum builder: `courses.py` — `POST /courses/{id}/modules`,
  `PUT/DELETE /courses/{id}/modules/{mid}`, `GET /curriculum`, progress endpoints.

### 4.4 Earnings & analytics
- `teachers.py` — `GET /v1/teachers/home`, `/analytics`, `/earnings`,
  `/payments/history`, `/commission-structure`, `/feedback`.
- Payout clearance from `instructorEarningsRupees` via the settlements module (SOP-25).

### 4.5 Gyansetu & content (SOP-20 adjacency)
- `gyan.py` — workshops (`GET /v1/workshops`, enroll + verify), expert talks (register,
  questions), videos, blogs (bookmark/like). Platform-curated content is admin-managed CMS
  (`/v1/admin/content/{collection}`) — it complements, not replaces, instructor marketplace
  items.

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Course | `pendingReview → published | rejected(reason → edit → re-review)`; edit of unpublished → re-enters review; featured toggle on published |
| Purchase | `awaiting_payment → paid` (Razorpay signature-verified, idempotent) |
| Enrolment (batch) | `requested → approved | rejected` |
| Enquiry | `open → quoted → countered ↔ … → accepted | closed` |
| Certificate | `issued → (revoked)` — public verify reflects current state |

## 6. Business rules & guardrails (from SOP-27)

1. **Nothing goes live unmoderated** — only the superadmin review endpoint can set
   `published`.
2. **Rejection requires a reason**, displayed verbatim to the instructor; empty/abusive
   rejections are an audit violation.
3. **Media is entitlement-gated server-side.**
4. **Purchases idempotent + signature-verified**; instructors can't self-purchase.
5. **Commission 10%** snapshot per purchase; settlements module pays instructors.
6. **Featured placement is a superadmin decision** (published courses only).
7. Every review decision writes `audit_logs` (`REVIEW_COURSE` with admin id, reason,
   timestamp).

## 7. Cross-persona hand-offs & notifications

| Instructor action | Other side | What happens |
|---|---|---|
| Submits course | Superadmin | review queue → publish/reject(reason) |
| Publishes (via admin) | All personas (learners) | storefront listing, featured ordering |
| Approves enrolment / accepts enquiry | Learner | course player access; payment captured |
| Issues/revokes certificate | Public verifier | verify endpoint reflects state |
| Earns from sales | Platform settlements | 10% commission split; payout clearance |

Notifications received: new enrolment request · new enquiry/counter · assignment submitted ·
question asked · payment received · **course published / rejected (with reason)** ·
credential verification result · review posted.
