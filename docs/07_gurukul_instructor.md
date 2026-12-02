# Persona: Gurukul Instructor 🎓

| At a glance | |
|---|---|
| Persona id | `instructor` (alias: `teacher`) |
| Home route | `/instructor` (academy learner surface at `/academy`) |
| Frontend | `website/src/views/academy/` |
| Primary routers | `teachers` (`/v1/teachers/*`), `courses` (`/v1/courses*`), `gyan` |
| Admin side | `admin_gurukul` **[ADMIN]** |

## 1. Who this persona is

The instructor runs the **Gurukul Academy**: builds courses (modules/lessons), runs batches
with live sessions and attendance, handles enrolment requests and paid enquiries, grades
assignments, issues verifiable certificates, announces to students, chats 1:1, and earns
from course sales minus platform commission. The learner side (any persona) browses the
catalog at `/academy`.

## 2. Getting started (operational flow)

1. Register → pick **Gurukul Instructor** → onboarding → KYC **[ADMIN]**.
2. Fill the **instructor profile** (`/instructor/home` → profile) and upload **credentials**
   (degrees, experience proofs) for verification badges.
3. Create the first course in the **Course Builder** (`/instructor/course-builder`), publish.
4. Create a **batch** with schedule; set weekly availability.

## 3. Cockpit map (frontend routes)

Instructor: `/instructor` (+ `/home`, `/dashboard`) · `/instructor/courses` +
`/instructor/courses/:id/edit` · `/instructor/course-builder` · `/instructor/batches` ·
`/instructor/enquiries` · `/instructor/enrollment-requests` · `/instructor/students` ·
`/instructor/assignments` · `/instructor/certificates` · `/instructor/chat`

Learner (all personas): `/academy` (catalog) · `/academy/courses/:id/learn` ·
`/academy/courses/:id/certificate` · `/academy/my-learning` · `/academy/instructors(/:id)`

## 4. Modules — operational + implementation flow

### 4.1 Instructor Profile & Credentials
- **User does:** edit public profile; upload credentials; see verification badges.
- **Implementation:** `teachers.py` — `GET/PUT /v1/teachers/me`,
  `POST /teachers/me/credentials`; badges UI `views/academy/VerificationBadges.tsx`.

### 4.2 Course Builder
- **User does:** create a course (title, category, price, thumbnail); add **modules** and
  lessons; edit; duplicate; publish/unpublish; view "my courses".
- **Implementation:** `teachers.py` — `POST /v1/teachers/courses/create`,
  `GET /teachers/courses/mine`; `courses.py` — `POST /v1/courses`,
  `PUT /courses/{id}`, `POST /courses/{id}/duplicate`, `DELETE /courses/{id}`,
  `POST /courses/{id}/modules`, `PUT/DELETE /courses/{id}/modules/{moduleId}`,
  `GET /courses/{id}/curriculum`.

### 4.3 Batches, Sessions & Attendance
- **User does:** create batches (`/instructor/batches`); schedule **sessions**; set
  availability; take **attendance** per session.
- **Implementation:** `teachers.py` — `GET/POST /v1/teachers/batches`,
  `POST /batches/{id}/sessions`, `PUT /teachers/availability`,
  `GET/POST /sessions/{id}/attendance`.

### 4.4 Enrolments & Enquiries
- **User does:** approve enrolment requests (`/instructor/enrollment-requests`); answer
  paid-enquiry pipeline — **quote**, **counter**, **accept** (`/instructor/enquiries`).
- **Implementation:** `teachers.py` — `GET /v1/teachers/enquiries`,
  `POST /enquiries/{id}/quote | /counter | /accept`;
  learner side: `courses.py` — `POST /courses/{id}/enroll`,
  `POST /courses/{id}/contact-requests`, `GET /contact-requests/mine`.
  Purchases: `POST /courses/{id}/purchase`, `POST /courses/purchases/verify`.

### 4.5 Students, Assignments & Grading
- **User does:** view student roster per course; see assignments; **grade** submissions.
- **Implementation:** `teachers.py` — `GET /v1/teachers/students`,
  `GET /courses/{id}/students`, `GET /students/{id}`, `GET /teachers/assignments`,
  `POST /assignments/{id}/grade`; Q&A: `courses.py` — `POST /courses/{id}/questions`,
  `.../questions/{qid}/answers`.

### 4.6 Certificates (verifiable)
- **User does:** issue certificates to eligible students; download; **revoke** if needed;
  anyone can verify a certificate id.
- **Implementation:** `teachers.py` — `POST /v1/teachers/courses/{id}/students/{sid}/certificate`,
  `GET /certificates/verify/{certificateId}` (public), `POST /certificates/{id}/revoke`,
  `GET /certificates/{id}/download`; learner: `GET /courses/{id}/certificate`.

### 4.7 Announcements & Chat
- **User does:** post course announcements; open 1:1 chat rooms with students.
- **Implementation:** `teachers.py` — `POST/GET /v1/teachers/courses/{id}/announcements`,
  `POST /teachers/chat/open`, `GET /teachers/chat/rooms` (on shared `chat.py` rails).

### 4.8 Earnings & Analytics
- **User does:** home KPIs (`/instructor/home`); earnings with commission structure;
  payment history; feedback; per-course analytics.
- **Implementation:** `teachers.py` — `GET /v1/teachers/home`, `/analytics`, `/earnings`,
  `/payments/history`, `/commission-structure`, `/feedback`.

### 4.9 Gyansetu Content (workshops & media)
- Workshops, expert talks, videos, blogs with enroll/register/questions —
  `gyan.py` (`GET /v1/workshops`, `POST /workshops/{id}/enroll`,
  `GET /expert-talks`, `POST /expert-talks/{id}/register`, `/questions`,
  `GET /videos`, `/blogs`, bookmark/like).

## 5. Statuses & lifecycles

| Entity | Lifecycle |
|---|---|
| Course | `draft → published → (unpublished/archived)` |
| Enrolment | `requested → approved | rejected` or `purchased (paid) → active → completed` |
| Enquiry | `open → quoted → countered ↔ … → accepted | closed` |
| Session | `scheduled → held (attendance marked)` |
| Certificate | `issued → (revoked)` — public verify endpoint always reflects current state |

## 6. Cross-persona hand-offs

| Instructor action | Other side | What happens |
|---|---|---|
| Publishes course/batch | All personas (learners) | appears in `/academy` catalog & recommendations |
| Approves enrolment / accepts enquiry | Learner | access to course player; payment captured |
| Grades assignment / issues certificate | Learner | progress + verifiable certificate |
| Revokes certificate | Public verifier | verify endpoint shows revoked |
| Earns from sales | Platform | commission split, payment history |

## 7. Notifications the instructor receives

New enrolment request · new enquiry/counter · assignment submitted · question asked ·
payment received · credential verification result **[ADMIN]** · review posted. Delivery:
in-app bell + FCM push.
