import json
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.db import get_doc, query, set_doc
from app.core.deps import current_user_id
from app.models.courses import BatchSessionCreateIn
from app.models.teachers import (
    AssignmentGradeIn,
    AssignmentSubmitIn,
    AttendanceMarkIn,
    BatchCreateIn,
    CertificateRevokeIn,
    CourseCreateIn,
    EnquiryAnswerIn,
    EnquiryCounterIn,
    EnquiryCreateIn,
    FeeQuoteIn,
    TeacherAnnouncementIn,
    TeacherAvailabilityIn,
    TeacherCertificateIssueIn,
    TeacherCredentialUploadIn,
    TeacherProfileUpdateIn,
)
from app.services import course_access
from app.services.users import get_user

router = APIRouter(prefix="/teachers", tags=["teachers"])


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


async def _user(uid: str = Depends(current_user_id)) -> dict:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    return user


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_instructor(user: dict) -> bool:
    profiles = user.get("linkedProfiles") or [user.get("activeProfile") or "farmer"]
    return "instructor" in profiles or user.get("isAdmin", False) or user.get("activeProfile") == "instructor"


# ---------------------------------------------------------------------------
# Teacher Profile Management
# ---------------------------------------------------------------------------
@router.get("/me")
async def get_my_teacher_profile(user: dict = Depends(_user)):
    doc = await get_doc("teacher_profiles", user["id"])
    if doc is None:
        role_profile = (user.get("roleProfiles") or {}).get("instructor", {})
        doc = {
            "id": user["id"],
            "userId": user["id"],
            "name": user.get("name") or "GyanSetu Instructor",
            "headline": "Agricultural Science & Practical Farming Specialist",
            "bio": "Experienced educator and agronomist dedicated to high-yield sustainable cultivation techniques, crop protection, and modern farm tech.",
            "institution": "Agrovercity Gurukul / ICAR Affiliate",
            "qualification": role_profile.get("qualification") or "M.Sc. / Ph.D. Agriculture",
            "expertise": role_profile.get("expertise") or ["Agronomy", "Crop Protection", "Organic Farming"],
            "experienceYears": 8,
            "avatarUrl": "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=300",
            "websiteUrl": "https://agrovercity.com",
            "email": user.get("phone", "") + "@agrovercity.org",
            "phone": user.get("phone") or "",
            "isVerified": True,
            "bankAccountName": user.get("name") or "",
            "bankAccountNumber": "987654321012",
            "bankIfsc": "SBIN0001234",
            "createdAt": _now(),
            "updatedAt": _now(),
        }
        await set_doc("teacher_profiles", user["id"], doc)
    return doc


@router.put("/me")
async def update_my_teacher_profile(body: TeacherProfileUpdateIn, user: dict = Depends(_user)):
    profile = await get_doc("teacher_profiles", user["id"])
    if profile is None:
        profile = {
            "id": user["id"],
            "userId": user["id"],
            "name": user.get("name") or "Instructor",
            "isVerified": True,
            "createdAt": _now(),
        }

    fields = body.model_dump(exclude_none=True)
    profile.update(fields)
    profile["updatedAt"] = _now()
    await set_doc("teacher_profiles", user["id"], profile)
    return profile


# ---------------------------------------------------------------------------
# Teacher Student Management & Announcements (Static routes before /{teacher_id})
# ---------------------------------------------------------------------------
@router.get("/students")
async def list_all_teacher_students(
    courseId: str | None = None,
    search: str | None = None,
    user: dict = Depends(_user),
):
    if not _is_instructor(user):
        _error(403, "NOT_INSTRUCTOR", "only instructors can manage students")

    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    purchases = [p for p in purchases if course_access.is_granted(p)]

    if courseId:
        purchases = [p for p in purchases if p.get("courseId") == courseId]

    if search:
        needle = search.lower()
        purchases = [
            p for p in purchases
            if needle in p.get("studentName", "").lower()
            or needle in p.get("studentPhone", "").lower()
            or needle in p.get("courseTitle", "").lower()
        ]

    purchases.sort(key=lambda p: p.get("paidAt", "") or p.get("grantedAt", "") or p.get("createdAt", ""), reverse=True)

    students = []
    for p in purchases:
        students.append({
            "enrollmentId": p.get("id"),
            "studentId": p.get("userId"),
            "studentName": p.get("studentName") or "Enrolled Farmer",
            "studentPhone": p.get("studentPhone") or "",
            "courseId": p.get("courseId"),
            "courseTitle": p.get("courseTitle") or "Course",
            "enrolledAt": p.get("grantedAt") or p.get("paidAt") or p.get("createdAt"),
            "progressPercent": p.get("progressPercent", 0),
            "isCompleted": p.get("isCompleted", False),
            "certificateId": p.get("certificateId") if course_access.is_certificate_approved(p) else None,
            "certificateStatus": course_access.certificate_status(p),
            "certificateRejectionReason": (p.get("certificateRejection") or {}).get("reason"),
            "accessType": p.get("accessType"),
            "accessStatus": p.get("accessStatus") or "granted",
            "learningStatus": course_access.learning_status(p),
            "amountPaidRupees": p.get("amountRupees", 0),
            "coinsRedeemed": p.get("coinsRedeemed", 0),
        })

    return {"data": students, "total": len(students)}


@router.get("/courses/{course_id}/students")
async def list_course_students(course_id: str, user: dict = Depends(_user)):
    return await list_all_teacher_students(courseId=course_id, user=user)


@router.post("/courses/{course_id}/students/{student_id}/certificate")
async def issue_student_certificate(
    course_id: str,
    student_id: str,
    body: TeacherCertificateIssueIn,
    user: dict = Depends(_user),
):
    pid = f"{student_id}_{course_id}"
    purchase = await get_doc("course_purchases", pid)
    if purchase is None or not course_access.is_granted(purchase):
        _error(404, "ENROLLMENT_NOT_FOUND", "student enrollment not found")

    if purchase.get("instructorId") != user["id"] and not user.get("isAdmin"):
        _error(403, "FORBIDDEN", "not your course")

    already_approved = course_access.is_certificate_approved(purchase)
    cert_id = purchase.get("certificateId") or f"CERT-GS-{course_id[:4].upper()}-{uuid.uuid4().hex[:6].upper()}"
    purchase["isCompleted"] = True
    purchase["progressPercent"] = 100.0
    purchase["certificateId"] = cert_id
    if not already_approved:
        purchase["certificateStatus"] = course_access.CERT_STATUS_PENDING
        purchase["certificateRequestedAt"] = _now()
        purchase.pop("certificateIssuedAt", None)
        purchase.pop("certificateRejection", None)
    if body.customNote:
        purchase["certificateNote"] = body.customNote

    # WS-06 task 6.10 — learning-path suggestion on certificate request (C20).
    from app.services import academy_ai

    if not purchase.get("learningPath"):
        await academy_ai.apply_learning_path(purchase)

    await set_doc("course_purchases", pid, purchase)
    from app.services.notify import notify_user

    if not already_approved:
        await notify_user(
            purchase.get("userId"),
            type="certificate_pending",
            title="Certificate under verification / प्रमाणपत्र सत्यापन में",
            body=f"Your instructor generated the certificate for {purchase.get('courseTitle')}. It will be available once verified by admin.",
            deepLink=f"/dashboard/p/courses/{course_id}/certificate",
        )
    return {
        "success": True,
        "certificateId": cert_id,
        "certificateStatus": course_access.certificate_status(purchase),
        "studentId": student_id,
        "courseId": course_id,
        "requestedAt": purchase.get("certificateRequestedAt") or purchase.get("certificateIssuedAt"),
        "issuedAt": purchase.get("certificateIssuedAt"),
        "learningPath": purchase.get("learningPath"),
    }


@router.post("/courses/{course_id}/announcements", status_code=201)
async def post_course_announcement(
    course_id: str,
    body: TeacherAnnouncementIn,
    user: dict = Depends(_user),
):
    course = await get_doc("courses", course_id)
    if course is None:
        _error(404, "COURSE_NOT_FOUND", "course not found")
    if course["instructorId"] != user["id"]:
        _error(403, "FORBIDDEN", "not your course")

    announcement_id = uuid.uuid4().hex[:12]
    now = _now()
    doc = {
        "id": announcement_id,
        "courseId": course_id,
        "courseTitle": course.get("title", ""),
        "instructorId": user["id"],
        "instructorName": user.get("name") or "Course Instructor",
        "title": body.title,
        "message": body.message,
        "createdAt": now,
    }
    await set_doc(f"courses/{course_id}/announcements", announcement_id, doc)
    return doc


@router.get("/courses/{course_id}/announcements")
async def list_course_announcements(course_id: str):
    announcements = await query(f"courses/{course_id}/announcements", [], limit=50)
    announcements.sort(key=lambda a: a.get("createdAt", ""), reverse=True)
    return {"data": announcements, "total": len(announcements)}


# ---------------------------------------------------------------------------
# Teacher Analytics Dashboard
# ---------------------------------------------------------------------------
@router.get("/analytics")
async def get_teacher_analytics(user: dict = Depends(_user)):
    # WS-02 task 2.23: the full analytics view is a Pro capability. Instructors
    # without the `analytics_full` entitlement receive only the basic subset.
    from app.services.billing import has_feature

    if not await has_feature(user["id"], "instructor", "analytics_full"):
        courses = await query("courses", [("instructorId", "==", user["id"])], limit=500)
        purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
        return {
            "coursesCount": len(courses),
            "studentsCount": sum(1 for p in purchases if course_access.is_granted(p)),
        }

    courses = await query("courses", [("instructorId", "==", user["id"])], limit=500)
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    paid_purchases = [p for p in purchases if course_access.is_granted(p)]

    total_revenue = sum(float(c.get("instructorEarningsRupees", 0)) for c in courses)
    total_sales = len(paid_purchases)
    completed_students = sum(1 for p in paid_purchases if p.get("isCompleted"))
    completion_rate = round((completed_students / max(1, total_sales)) * 100, 1) if total_sales else 0

    ratings = [c.get("ratingAverage", 5.0) for c in courses if c.get("ratingCount", 0) > 0]
    avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 4.9

    return {
        "totalCourses": len(courses),
        "publishedCourses": sum(1 for c in courses if c.get("status") == "published"),
        "pendingReviewCourses": sum(1 for c in courses if c.get("status") == "pendingReview"),
        "totalStudents": total_sales,
        "completedStudents": completed_students,
        "completionRatePercent": completion_rate,
        "totalEarningsRupees": round(total_revenue, 2),
        "averageRating": avg_rating,
    }


# ---------------------------------------------------------------------------
# Teacher Course Studio, Batches, Enquiries & Academy Operations
# ---------------------------------------------------------------------------
@router.get("/courses/mine")
async def list_my_courses(user: dict = Depends(_user)):
    courses = await query("courses", [("instructorId", "==", user["id"])], limit=500)
    courses.sort(key=lambda c: c.get("createdAt", ""), reverse=True)
    return {"data": courses, "total": len(courses)}


@router.post("/courses/create", status_code=201)
async def create_course(body: CourseCreateIn, user: dict = Depends(_user)):
    if not _is_instructor(user):
        _error(403, "NOT_INSTRUCTOR", "only instructors can publish courses")
    # Course creation is open to every registered instructor — no KYC gate.
    # WS-02 step 5: Free tier = 1 course; further courses need `instructor_pro`.
    existing = await query("courses", [("instructorId", "==", user["id"])], limit=500)
    owned = [c for c in existing if c.get("status") in ("published", "pending_review", "pendingReview")]
    from app.services.billing import require_unlimited_courses

    await require_unlimited_courses(user["id"], len(owned))
    cid = f"crs_{uuid.uuid4().hex[:8]}"
    doc = {
        "id": cid,
        "title": body.title,
        "category": body.category,
        "instructorId": user["id"],
        "instructorName": user.get("name") or "Agrovercity Certified Trainer",
        "syllabus": body.syllabus,
        "sessionCount": body.sessionCount,
        "practicalHours": body.practicalHours,
        "mode": body.mode,
        "feeRupees": body.feeRupees,
        "batchCapacity": body.batchCapacity,
        "prerequisites": body.prerequisites,
        "materialsList": body.materialsList,
        "enrolledCount": 0,
        "ratingAverage": 5.0,
        "ratingCount": 0,
        # Starts in the admin moderation queue — goes live only via
        # POST /v1/admin/courses/{id}/review (action: publish).
        "status": "pendingReview",
        # WS-02 task 2.24: phase-07 module 27 admin course-moderation queue
        # consumes this. `status` lifecycle is unchanged for the learner flow.
        "moderationStatus": "pending_review",
        "createdAt": _now(),
    }
    await set_doc("courses", cid, doc)
    return doc


@router.get("/batches")
async def list_teacher_batches(user: dict = Depends(_user)):
    batches = await query("course_batches", [("instructorId", "==", user["id"])], limit=200)
    return {"data": batches, "total": len(batches)}


@router.post("/batches", status_code=201)
async def create_teacher_batch(body: BatchCreateIn, user: dict = Depends(_user)):
    # Batches are open to every registered instructor — no KYC gate.
    bid = f"btc_{uuid.uuid4().hex[:8]}"
    doc = {
        "id": bid,
        "instructorId": user["id"],
        "courseId": body.courseId,
        "batchName": body.batchName,
        "startDate": body.startDate,
        "endDate": body.endDate,
        "locationPin": body.locationPin,
        "maxSeats": body.maxSeats,
        "enrolledSeats": 0,
        "scheduleDays": body.scheduleDays,
        "status": "upcoming",
        "createdAt": _now(),
    }
    await set_doc("course_batches", bid, doc)
    return doc


@router.get("/enquiries")
async def list_teacher_enquiries(user: dict = Depends(_user)):
    enquiries = await query("course_enquiries", [("instructorId", "==", user["id"])], limit=200)
    return {"data": enquiries, "total": len(enquiries)}


@router.post("/enquiries/{enquiry_id}/quote")
async def quote_enquiry_fee(enquiry_id: str, body: FeeQuoteIn, user: dict = Depends(_user)):
    enquiry = await get_doc("course_enquiries", enquiry_id)
    if enquiry is None:
        _error(404, "ENQUIRY_NOT_FOUND", "enquiry not found")

    enquiry["quotedFeeRupees"] = body.proposedFeeRupees
    enquiry["terms"] = body.terms
    enquiry["status"] = "quoted"
    enquiry["quotedAt"] = _now()
    await set_doc("course_enquiries", enquiry_id, enquiry)
    return enquiry


# ---------------------------------------------------------------------------
# Fee negotiation: instructor counter with TTL, farmer accept (spec F6/T7/C6)
# ---------------------------------------------------------------------------
def _parse_dt(value) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


@router.post("/enquiries/{enquiry_id}/counter")
async def counter_enquiry(enquiry_id: str, body: EnquiryCounterIn, user: dict = Depends(_user)):
    enquiry = await get_doc("course_enquiries", enquiry_id)
    if enquiry is None:
        _error(404, "ENQUIRY_NOT_FOUND", "enquiry not found")
    if enquiry.get("instructorId") != user["id"]:
        _error(403, "FORBIDDEN", "only the instructor of this enquiry can counter")
    if enquiry.get("status") not in ("open", "quoted", "countered"):
        _error(409, "ENQUIRY_NOT_COUNTERABLE", f"enquiry status is {enquiry.get('status')}")

    ttl_hours = body.ttlHours or 24
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)
    enquiry["quotedFeeRupees"] = body.quotedFeeRupees
    enquiry["status"] = "countered"
    enquiry["ttlHours"] = ttl_hours
    enquiry["counteredAt"] = _now()
    enquiry["expiresAt"] = expires_at.isoformat()
    await set_doc("course_enquiries", enquiry_id, enquiry)

    from app.services.notify import notify_user

    await notify_user(
        enquiry.get("farmerId"),
        type="fee_counter_offer",
        title="New fee offer / नया शुल्क प्रस्ताव",
        body=f"{user.get('name') or 'Instructor'} quoted ₹{body.quotedFeeRupees:.0f} (valid {ttl_hours}h)",
        deepLink="/dashboard/p/courses/enquiries",
    )
    return enquiry


@router.post("/enquiries/{enquiry_id}/accept")
async def accept_enquiry(enquiry_id: str, user: dict = Depends(_user)):
    enquiry = await get_doc("course_enquiries", enquiry_id)
    if enquiry is None:
        _error(404, "ENQUIRY_NOT_FOUND", "enquiry not found")
    if enquiry.get("farmerId") != user["id"]:
        _error(403, "FORBIDDEN", "only the farmer who asked can accept")
    if enquiry.get("status") not in ("quoted", "countered"):
        _error(409, "ENQUIRY_NOT_ACCEPTABLE", f"enquiry status is {enquiry.get('status')}")

    expires_at = _parse_dt(enquiry.get("expiresAt"))
    if expires_at is not None and datetime.now(timezone.utc) > expires_at:
        _error(410, "ENQUIRY_EXPIRED", "the instructor's offer has expired")

    enquiry["status"] = "accepted"
    enquiry["acceptedAt"] = _now()
    enquiry["lockedFeeRupees"] = enquiry.get("quotedFeeRupees")
    enquiry["feeLocked"] = True
    await set_doc("course_enquiries", enquiry_id, enquiry)

    from app.services.notify import notify_user

    await notify_user(
        enquiry.get("instructorId"),
        type="fee_accepted",
        title="Fee accepted / शुल्क स्वीकृत",
        body=f"{user.get('name') or 'Farmer'} accepted the ₹{enquiry.get('lockedFeeRupees')} fee for {enquiry.get('courseTitle') or 'the course'}",
        deepLink="/dashboard/p/instructor/enquiries",
    )
    return enquiry


# ---------------------------------------------------------------------------
# Batch sessions with QR check-in tokens (spec F8/T10)
# ---------------------------------------------------------------------------
@router.post("/batches/{batch_id}/sessions", status_code=201)
async def create_batch_session(batch_id: str, body: BatchSessionCreateIn, user: dict = Depends(_user)):
    batch = await get_doc("course_batches", batch_id)
    if batch is None:
        _error(404, "BATCH_NOT_FOUND", "batch not found")
    if batch.get("instructorId") != user["id"]:
        _error(403, "FORBIDDEN", "only the batch instructor can schedule sessions")

    starts_at = body.startsAt
    if _parse_dt(starts_at) is None:
        _error(422, "VALIDATION_ERROR", "startsAt must be an ISO-8601 timestamp", {"startsAt": "invalid"})
    if body.endsAt and _parse_dt(body.endsAt) is None:
        _error(422, "VALIDATION_ERROR", "endsAt must be an ISO-8601 timestamp", {"endsAt": "invalid"})
    if body.endsAt and _parse_dt(body.endsAt) <= _parse_dt(starts_at):
        _error(422, "VALIDATION_ERROR", "endsAt must be after startsAt", {"endsAt": "must be after startsAt"})

    session_id = f"ses_{uuid.uuid4().hex[:10]}"
    doc = {
        "id": session_id,
        "batchId": batch_id,
        "courseId": batch.get("courseId"),
        "instructorId": user["id"],
        "title": body.title or "Session",
        "topic": body.topic or "",
        "startsAt": starts_at,
        "endsAt": body.endsAt,
        "qrToken": str(uuid.uuid4()),
        "status": "scheduled",
        "createdAt": _now(),
    }
    await set_doc("batch_sessions", session_id, doc)
    return doc


# ---------------------------------------------------------------------------
# Availability & blackout calendar (spec T3)
# ---------------------------------------------------------------------------
def _valid_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except (TypeError, ValueError):
        return False


def _valid_time(value: str) -> bool:
    try:
        datetime.strptime(value, "%H:%M")
        return True
    except (TypeError, ValueError):
        return False


@router.put("/availability")
async def update_availability(body: TeacherAvailabilityIn, user: dict = Depends(_user)):
    _is_instructor_or_404(user)
    for day in body.blackoutDates:
        if not _valid_date(day):
            _error(422, "VALIDATION_ERROR", f"invalid blackout date: {day!r}", {"blackoutDates": "YYYY-MM-DD"})
    for slot in body.oneOnOneSlots:
        if not _valid_date(slot.date):
            _error(422, "VALIDATION_ERROR", f"invalid slot date: {slot.date!r}", {"oneOnOneSlots.date": "YYYY-MM-DD"})
        if not _valid_time(slot.startTime) or not _valid_time(slot.endTime):
            _error(422, "VALIDATION_ERROR", "slot times must be HH:MM", {"oneOnOneSlots": "HH:MM"})
        if slot.endTime <= slot.startTime:
            _error(422, "VALIDATION_ERROR", "slot endTime must be after startTime", {"oneOnOneSlots.endTime": "after startTime"})

    profile = await get_doc("teacher_profiles", user["id"]) or {
        "id": user["id"],
        "userId": user["id"],
        "name": user.get("name") or "Instructor",
        "isVerified": True,
        "createdAt": _now(),
    }
    profile["availability"] = {
        "blackoutDates": list(body.blackoutDates),
        "oneOnOneSlots": [s.model_dump() for s in body.oneOnOneSlots],
    }
    profile["updatedAt"] = _now()
    await set_doc("teacher_profiles", user["id"], profile)
    return {
        "teacherId": user["id"],
        "blackoutDates": profile["availability"]["blackoutDates"],
        "oneOnOneSlots": profile["availability"]["oneOnOneSlots"],
        "updatedAt": profile["updatedAt"],
    }


@router.get("/sessions/{session_id}/attendance")
async def get_session_attendance(session_id: str, user: dict = Depends(_user)):
    doc = await get_doc("session_attendance", session_id)
    if doc is None:
        # No fabricated rows: an unrecorded session simply has no records yet.
        doc = {
            "sessionId": session_id,
            "sessionDate": _now()[:10],
            "records": [],
            "totalPresent": 0,
            "totalEnrolled": 0,
        }
        await set_doc("session_attendance", session_id, doc)
    return doc


@router.post("/sessions/{session_id}/attendance")
async def mark_session_attendance(session_id: str, body: AttendanceMarkIn, user: dict = Depends(_user)):
    doc = await get_session_attendance(session_id, user)
    records = doc.get("records", [])
    updated = False
    for r in records:
        if r.get("studentId") == body.studentId:
            r["status"] = body.status
            r["verifiedAt"] = _now()
            updated = True
            break
    if not updated:
        records.append({
            "studentId": body.studentId,
            "studentName": "Trainee Farmer",
            "status": body.status,
            "verifiedAt": _now(),
        })

    doc["records"] = records
    doc["totalPresent"] = sum(1 for r in records if r.get("status") == "present")
    await set_doc("session_attendance", session_id, doc)
    return doc


@router.get("/assignments")
async def list_practical_assignments(user: dict = Depends(_user)):
    assignments = await query("course_assignments", [("instructorId", "==", user["id"])], limit=200)
    # WS-06 task 6.7: when the instructor views a submitted assignment, generate
    # (once) the objective AI grade suggestion and store it as a PREFILL on the
    # submission doc. `require_confirm` — the grade is never published here; the
    # instructor still calls POST /assignments/{id}/grade explicitly.
    from app.services import academy_ai

    user_lang = str(user.get("preferredLanguage") or user.get("language") or "hi")
    for assignment in assignments:
        if assignment.get("status") != "submitted" or assignment.get("aiSuggestion"):
            continue
        suggestion = await academy_ai.suggest_assignment_grade(assignment, user_lang=user_lang)
        if suggestion is not None:
            assignment["aiSuggestion"] = suggestion
            await set_doc("course_assignments", assignment["id"], assignment)
    return {"data": assignments, "total": len(assignments)}


@router.post("/assignments/{assignment_id}/grade")
async def grade_assignment(assignment_id: str, body: AssignmentGradeIn, user: dict = Depends(_user)):
    assignment = await get_doc("course_assignments", assignment_id)
    if assignment is None:
        _error(404, "ASSIGNMENT_NOT_FOUND", "assignment not found")

    assignment["grade"] = body.grade
    assignment["feedback"] = body.feedback
    assignment["passed"] = body.passed
    assignment["status"] = "graded"
    assignment["gradedAt"] = _now()
    await set_doc("course_assignments", assignment_id, assignment)

    # WS-06 task 6.13: outcome hook — published grade vs the AI rubric suggestion.
    from app.services.ai import outcomes

    suggestion = assignment.get("aiSuggestion") or {}
    if suggestion:
        await outcomes.record_grade_delta_outcome(
            assignment_id,
            body.grade,
            suggestion.get("suggestedScorePct"),
            suggestion.get("decision_id"),
        )
    return assignment


@router.get("/certificates/verify/{certificate_id}")
async def verify_certificate_public(certificate_id: str):
    """Public certificate verification for employers / third parties.

    Intentionally unauthenticated, but returns only the certificate's real
    public fields (no demo fallback, no PII beyond the learner's name).
    Revoked certificates stay resolvable but surface `isValid: false` plus
    the revocation record (spec C13/E19)."""
    purchases = await query("course_purchases", [("certificateId", "==", certificate_id)], limit=1)
    if not purchases or not course_access.is_certificate_approved(purchases[0]):
        _error(404, "CERTIFICATE_NOT_FOUND", "certificate not found")
    p = purchases[0]
    revoked = p.get("certificateRevoked")
    return {
        "isValid": not revoked,
        "certificateId": certificate_id,
        "recipientName": p.get("certificateRecipientName") or p.get("studentName"),
        "courseTitle": p.get("courseTitle"),
        "issuedAt": p.get("certificateIssuedAt"),
        "credential": p.get("credential"),
        "revoked": revoked,
    }


@router.post("/certificates/{certificate_id}/revoke")
async def revoke_certificate(certificate_id: str, body: CertificateRevokeIn, user: dict = Depends(_user)):
    """Revoke a completion certificate (spec C13/E19): the certificate stays
    resolvable on the public verify page but reads as invalid. Only the
    instructor who taught the course (or an admin) can revoke."""
    purchases = await query("course_purchases", [("certificateId", "==", certificate_id)], limit=1)
    if not purchases:
        _error(404, "CERTIFICATE_NOT_FOUND", "certificate not found")
    p = purchases[0]
    if p.get("instructorId") != user["id"] and not user.get("isAdmin"):
        _error(403, "FORBIDDEN", "only the course instructor or an admin can revoke this certificate")

    now = _now()
    p["certificateIsValid"] = False
    p["certificateRevoked"] = {"reason": body.reason, "at": now, "by": user["id"]}
    await set_doc("course_purchases", p["id"], p)

    from app.services.notify import notify_user

    await notify_user(
        p.get("userId"),
        type="certificate_revoked",
        title="Certificate revoked / प्रमाणपत्र रद्द",
        body=f"Your certificate for {p.get('courseTitle') or 'the course'} was revoked: {body.reason}",
        deepLink="/dashboard/p/courses",
    )
    return {"certificateId": certificate_id, "isValid": False, "revoked": p["certificateRevoked"]}


@router.get("/earnings")
async def get_instructor_earnings(user: dict = Depends(_user)):
    """Instructor earnings ledger (WS-02 step 3 / task 2.19).

    Rebuilt on the real config-driven commission: gross − commission = payout,
    all integer paisa. `onHold` mirrors the phase-00 bank-verification rule used
    by the settlement payout rails; `nextPayoutDate` is the next weekly run.
    """
    from app.services.settlements import _config, _has_verified_bank_account, course_gmv_pct

    config = await _config()
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    paid_purchases = [p for p in purchases if p.get("status") == "paid"]

    by_course: dict[str, dict] = {}
    for purchase in paid_purchases:
        amount_paisa = int(round(float(purchase.get("amountRupees") or 0) * 100))
        course = await get_doc("courses", purchase.get("courseId") or "")
        pct = course_gmv_pct(config, (course or {}).get("category"))
        course_id = purchase.get("courseId") or ""
        bucket = by_course.setdefault(
            course_id,
            {
                "courseId": course_id,
                "courseTitle": purchase.get("courseTitle") or "",
                "grossPaisa": 0,
                "commissionPaisa": 0,
                "netPaisa": 0,
            },
        )
        bucket["grossPaisa"] += amount_paisa
        bucket["commissionPaisa"] += amount_paisa * pct // 100
        bucket["netPaisa"] = bucket["grossPaisa"] - bucket["commissionPaisa"]

    by_course_list = list(by_course.values())
    gross_paisa = sum(bucket["grossPaisa"] for bucket in by_course_list)
    commission_paisa = sum(bucket["commissionPaisa"] for bucket in by_course_list)

    today = datetime.now(timezone.utc).date()
    days_ahead = (7 - today.weekday()) % 7 or 7  # next Monday, always in the future
    next_payout = today + timedelta(days=days_ahead)

    return {
        "grossPaisa": gross_paisa,
        "commissionPaisa": commission_paisa,
        "netPaisa": gross_paisa - commission_paisa,
        "currency": "INR",
        "commissionPct": course_gmv_pct(config),
        "byCourse": by_course_list,
        "nextPayoutDate": next_payout.isoformat(),
        "onHold": not await _has_verified_bank_account(user["id"]),
    }


# ---------------------------------------------------------------------------
# Instructor hub: card, credentials, home, payments, feedback, student detail,
# per-student doubt chat, certificate download (extension-2026-10-12).
# Everything is computed from real collections — no synthetic fallbacks.
# ---------------------------------------------------------------------------


def _is_instructor_or_404(user: dict) -> None:
    if not _is_instructor(user):
        _error(403, "NOT_INSTRUCTOR", "only instructors can access this")


def _languages_taught(courses: list[dict]) -> list[str]:
    langs = sorted({c.get("language", "") for c in courses if c.get("language")})
    return [l for l in langs if l]


@router.get("/home")
async def teacher_home(user: dict = Depends(_user)):
    """Instructor dashboard: identity header (name, qualification, languages,
    domain, verified letters), latest uploaded course, all courses, rated
    courses, level-wise lists and the 'other courses' discovery section."""
    _is_instructor_or_404(user)
    profile = await get_doc("teacher_profiles", user["id"]) or {}
    from app.services.kyc import latest_instructor_case

    case = await latest_instructor_case(user["id"])
    letters = [
        {"type": d.get("type"), "status": d.get("status"), "verifiedAt": d.get("reviewedAt")}
        for d in (case or {}).get("docs") or []
        if d.get("type") in ("experience_letter", "qualification_certificate")
    ]
    courses = await query("courses", [("instructorId", "==", user["id"])], limit=500)
    courses.sort(key=lambda c: c.get("createdAt", ""), reverse=True)
    published = [c for c in courses if c.get("status") == "published"]
    rated = sorted(
        [c for c in published if c.get("ratingCount", 0) > 0],
        key=lambda c: c.get("ratingAverage", 0),
        reverse=True,
    )
    level_wise: dict[str, list] = {}
    for c in published:
        level_wise.setdefault(c.get("level") or "all_levels", []).append(c)
    others = [
        c for c in await query("courses", [("status", "==", "published")], limit=1000)
        if c.get("instructorId") != user["id"]
    ]
    others.sort(key=lambda c: (c.get("ratingAverage", 0), c.get("salesCount", 0)), reverse=True)
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    granted = [p for p in purchases if course_access.is_granted(p)]
    contact_requests = await query("course_contact_requests", [("instructorId", "==", user["id"])], limit=500)
    unanswered_questions = 0
    for c in courses:
        for q in await query(f"courses/{c['id']}/questions", [], limit=100):
            if not any(a.get("isInstructor") for a in (q.get("answers") or [])):
                unanswered_questions += 1
    upcoming_sessions = [
        s for s in await query("batch_sessions", [("instructorId", "==", user["id"])], limit=500)
        if s.get("status") == "scheduled" and (s.get("startsAt") or "") >= _now()
    ]
    ratings = [c.get("ratingAverage") for c in published if c.get("ratingCount", 0) > 0]
    unread = len(
        [n for n in await query("notifications", [("userId", "==", user["id"])], limit=1000) if not n.get("read")]
    )
    badges = await course_access.badge_map([user["id"]])
    my_badge = badges.get(user["id"]) or {}
    return {
        "profile": {
            "instructorId": user["id"],
            "name": profile.get("name") or user.get("name", ""),
            "headline": profile.get("headline", ""),
            "qualification": profile.get("qualification", ""),
            "experienceYears": profile.get("experienceYears"),
            "domain": profile.get("expertise") or [],
            "languages": _languages_taught(published),
            "letters": letters,
            "isVerified": bool(profile.get("isVerified")),
        },
        "verification": {
            "identityVerified": bool(my_badge.get("identity")),
            "expertiseVerified": bool(my_badge.get("expertise")),
            "kycCaseStatus": (case or {}).get("status"),
        },
        "latestCourse": courses[0] if courses else None,
        "allCourses": courses,
        "ratedCourses": rated,
        "levelWise": level_wise,
        "otherCourses": others[:10],
        "stats": {
            "totalCourses": len(courses),
            "publishedCourses": len(published),
            "totalStudents": len(granted),
            "totalEnrolments": len(granted),
            "completedStudents": sum(1 for p in granted if p.get("isCompleted")),
            "newContactRequests": sum(
                1 for r in contact_requests
                if r.get("status") == "contacted"
            ),
            "unansweredQuestions": unanswered_questions,
            "upcomingSessions": len(upcoming_sessions),
            "totalEarningsRupees": round(
                sum(float(c.get("instructorEarningsRupees", 0)) for c in courses), 2
            ),
            "averageRating": round(sum(ratings) / len(ratings), 1) if ratings else None,
            "unreadNotifications": unread,
        },
    }


@router.post("/me/credentials", status_code=201)
async def upload_teacher_credential(body: TeacherCredentialUploadIn, user: dict = Depends(_user)):
    """Experience letter / qualification certificate upload. The document is
    stored on the instructor's real KYC case as pending and renders on the
    teacher card once admin-verified."""
    from app.services import kyc as kyc_service

    _is_instructor_or_404(user)
    payload = body
    case_id = kyc_service.case_id_for(user["id"], "instructor")
    case = await kyc_service.get_case(case_id)
    doc_entry = {
        "docId": f"{case_id}:{payload.docType}",
        "type": payload.docType,
        "storagePath": payload.fileUrl,
        "status": "pending",
        "reason": None,
        "issuer": payload.issuer,
        "referenceNo": payload.referenceNo,
        "issuedAt": payload.issuedAt,
        "reverifyRequired": False,
        "updatedAt": _now(),
    }
    if case is None:
        case = {
            "caseId": case_id,
            "userId": user["id"],
            "persona": "instructor",
            "docs": [doc_entry],
            "status": "pending",
            "submittedAt": _now(),
            "reviewedBy": None,
            "reviewedAt": None,
        }
    else:
        docs = case.setdefault("docs", [])
        existing = next((d for d in docs if d.get("type") == payload.docType), None)
        if existing is not None:
            existing.update(doc_entry)
        else:
            docs.append(doc_entry)
        case["status"] = kyc_service._recompute_case_status(case)
    await set_doc("kyc_cases", case_id, case)
    return {"case": case, "document": doc_entry}


@router.get("/payments/history")
async def teacher_payment_history(user: dict = Depends(_user)):
    """Per-booking payment ledger: every paid course purchase with the admin
    commission split, plus totals (fees collected, commission, net)."""
    from app.services.settlements import _config, _has_verified_bank_account, course_gmv_pct

    _is_instructor_or_404(user)
    config = await _config()
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    paid = [p for p in purchases if p.get("status") == "paid"]
    paid.sort(key=lambda p: p.get("paidAt") or "", reverse=True)
    data = []
    for p in paid:
        course = await get_doc("courses", p.get("courseId") or "") or {}
        pct = course_gmv_pct(config, course.get("category"))
        amount = float(p.get("amountRupees") or 0)
        commission = round(amount * pct / 100, 2)
        data.append(
            {
                "purchaseId": p.get("id"),
                "studentId": p.get("userId"),
                "studentName": p.get("studentName", ""),
                "courseId": p.get("courseId"),
                "courseTitle": p.get("courseTitle", ""),
                "amountRupees": amount,
                "commissionPercent": pct,
                "commissionRupees": commission,
                "netRupees": round(amount - commission, 2),
                "paidAt": p.get("paidAt"),
                "payoutStatus": "onHold" if not await _has_verified_bank_account(user["id"]) else "scheduled",
            }
        )
    gross = round(sum(d["amountRupees"] for d in data), 2)
    commission_total = round(sum(d["commissionRupees"] for d in data), 2)
    today = datetime.now(timezone.utc).date()
    next_payout = today + timedelta(days=(7 - today.weekday()) % 7 or 7)
    return {
        "data": data,
        "total": len(data),
        "feesCollectedRupees": gross,
        "adminCommissionRupees": commission_total,
        "netEarningsRupees": round(gross - commission_total, 2),
        "commissionPercent": course_gmv_pct(config),
        "nextPayoutDate": next_payout.isoformat(),
        "onHold": not await _has_verified_bank_account(user["id"]),
    }


@router.get("/commission-structure")
async def teacher_commission_structure(user: dict = Depends(_user)):
    """Admin commission visibility for course trade: config-driven GMV percent
    (15–20 band) charged from the instructor side of each booking."""
    from app.services.settlements import _config, course_gmv_pct

    _is_instructor_or_404(user)
    config = await _config()
    pct = course_gmv_pct(config)
    return {
        "trade": "instructorCourses",
        "commissionPercent": pct,
        "bandPercent": [15, 20],
        "chargedFrom": "instructor",
        "configSource": "platform_config/settlements courseGMVPct",
    }


@router.get("/feedback")
async def teacher_feedback(user: dict = Depends(_user)):
    """All feedback received from farmers/students across my courses: real
    course reviews + course_enrollment ratings, newest first, with averages."""
    _is_instructor_or_404(user)
    courses = await query("courses", [("instructorId", "==", user["id"])], limit=500)
    feedback = []
    for course in courses:
        reviews = await query(f"courses/{course['id']}/reviews", [], limit=200)
        for r in reviews:
            feedback.append(
                {
                    "source": "course_review",
                    "courseId": course["id"],
                    "courseTitle": course.get("title", ""),
                    "fromName": r.get("userName", ""),
                    "rating": r.get("rating"),
                    "text": r.get("reviewText", ""),
                    "at": r.get("createdAt", ""),
                }
            )
    ratings = await query(
        "ratings", [("providerId", "==", user["id"]), ("bookingKind", "==", "course_enrollment")], limit=1000
    )
    for r in ratings:
        purchase = await get_doc("course_purchases", r.get("bookingId") or "") or {}
        feedback.append(
            {
                "source": "course_enrollment_rating",
                "courseId": purchase.get("courseId"),
                "courseTitle": purchase.get("courseTitle", ""),
                "fromName": "",
                "rating": r.get("stars"),
                "text": r.get("comment", ""),
                "at": r.get("createdAt", ""),
            }
        )
    feedback.sort(key=lambda f: f.get("at") or "", reverse=True)
    stars = [f["rating"] for f in feedback if f.get("rating")]
    return {
        "average": round(sum(stars) / len(stars), 1) if stars else None,
        "count": len(stars),
        "total": len(feedback),
        "data": feedback[:50],
    }


@router.get("/students/{student_id}")
async def teacher_student_detail(student_id: str, user: dict = Depends(_user)):
    """One enrolled farmer's full detail for the instructor: identity, address,
    real-time product info (active crops + open market lots) and every course
    they bought from this instructor with the learning record."""
    _is_instructor_or_404(user)
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    purchases = [p for p in purchases if p.get("userId") == student_id and course_access.is_granted(p)]
    if not purchases:
        _error(404, "STUDENT_NOT_FOUND", "no enrolled student with this id")
    student = await get_user(student_id) or {}
    lots = await query("market_lots", [("farmerId", "==", student_id)], limit=200)
    open_lots = [l for l in lots if l.get("status") == "open"]
    purchases.sort(key=lambda p: p.get("paidAt") or "", reverse=True)
    return {
        "studentId": student_id,
        "name": student.get("name") or purchases[0].get("studentName", ""),
        "phone": student.get("phone") or purchases[0].get("studentPhone", ""),
        "address": {
            "village": student.get("village", ""),
            "district": student.get("district", ""),
            "state": student.get("state", ""),
        },
        "products": sorted(
            {c for c in (student.get("activeCrops") or []) if c}
            | {l.get("crop", "") for l in open_lots if l.get("crop")}
        ),
        "openLots": [
            {"crop": l.get("crop", ""), "quantityQuintals": l.get("quantityQuintals", 0)}
            for l in open_lots
        ],
        "courses": [
            {
                "purchaseId": p.get("id"),
                "courseId": p.get("courseId"),
                "courseTitle": p.get("courseTitle", ""),
                "amountRupees": p.get("amountRupees", 0),
                "enrolledAt": p.get("paidAt"),
                "progressPercent": p.get("progressPercent", 0),
                "isCompleted": p.get("isCompleted", False),
                "certificateId": p.get("certificateId"),
            }
            for p in purchases
        ],
    }


@router.post("/chat/open", status_code=201)
async def open_student_chat(body: dict, user: dict = Depends(_user)):
    """Open the dedicated doubt-solving window with one enrolled student.
    One stable 1:1 room per instructor-student pair; the student must hold a
    paid purchase with this instructor."""
    _is_instructor_or_404(user)
    student_id = str(body.get("studentId") or "")
    if not student_id:
        _error(422, "VALIDATION_ERROR", "studentId is required", {"studentId": "required"})
    if student_id == user["id"]:
        _error(400, "SELF_CHAT", "cannot open a chat with yourself")
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    purchase = next(
        (p for p in purchases if p.get("userId") == student_id and course_access.is_granted(p)), None
    )
    if purchase is None:
        _error(403, "CHAT_LOCKED_FOR_ENROLLMENT", "chat unlocks only with enrolled students")
    from app.services.chat import ensure_direct_room

    student = await get_user(student_id) or {}
    course = await get_doc("courses", purchase.get("courseId") or "") or {}
    room = await ensure_direct_room(
        student_id,
        student.get("name", ""),
        user["id"],
        user.get("name", ""),
        crop=course.get("title", ""),
    )
    return {"roomId": room["id"], "studentId": student_id, "courseId": purchase.get("courseId")}


@router.get("/chat/rooms")
async def list_student_chat_rooms(user: dict = Depends(_user)):
    """Every doubt-solving window of this instructor: the enrolled student,
    the course the chat belongs to, and unread state — one row per student."""
    _is_instructor_or_404(user)
    purchases = await query("course_purchases", [("instructorId", "==", user["id"])], limit=1000)
    enrolled = {p.get("userId"): p for p in purchases if course_access.is_granted(p)}
    rooms = await query("chat_rooms", [("buyerId", "==", user["id"])], limit=500)
    rooms += await query("chat_rooms", [("farmerId", "==", user["id"])], limit=500)
    seen: dict[str, dict] = {}
    for room in rooms:
        other = room.get("farmerId") if room.get("buyerId") == user["id"] else room.get("buyerId")
        if other not in enrolled or other in seen:
            continue
        purchase = enrolled[other]
        seen[other] = {
            "roomId": room.get("id"),
            "studentId": other,
            "studentName": (await get_user(other) or {}).get("name", ""),
            "courseId": purchase.get("courseId"),
            "courseTitle": purchase.get("courseTitle", ""),
            "lastMessageAt": room.get("lastMessageAt"),
            "unreadByInstructor": not room.get("readByBuyer") if room.get("buyerId") == user["id"] else not room.get("readByFarmer"),
        }
    data = sorted(seen.values(), key=lambda r: r.get("lastMessageAt") or "", reverse=True)
    return {"data": data, "total": len(data)}


@router.get("/certificates/{certificate_id}/download")
async def download_certificate(certificate_id: str):
    """Downloadable completion certificate: platform co-branded payload with a
    tamper-evident SHA-256 fingerprint and the verifiable QR content. Public
    (only the learner's name is exposed)."""
    import hashlib

    purchases = await query("course_purchases", [("certificateId", "==", certificate_id)], limit=1)
    if not purchases:
        _error(404, "CERTIFICATE_NOT_FOUND", "certificate not found")
    p = purchases[0]
    if not course_access.is_certificate_approved(p):
        _error(403, "CERTIFICATE_NOT_VERIFIED", "certificate is awaiting admin verification")
    course = await get_doc("courses", p.get("courseId") or "") or {}
    issued_at = p.get("certificateIssuedAt") or _now()
    institution = "GyanSetu Digital Krishi Gurukul"
    payload = {
        "certificateId": certificate_id,
        "recipientName": p.get("certificateRecipientName") or p.get("studentName"),
        "courseTitle": p.get("courseTitle") or course.get("title"),
        "instructorName": course.get("instructorName", ""),
        "issuedAt": issued_at,
        "institution": institution,
        "platform": "Agrovercity",
    }
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    verification_url = f"https://agrovercity.com/verify/cert/{certificate_id}"
    return {
        **payload,
        "certificateTitle": course.get("certificateTitle") or f"Certificate of Completion in {payload['courseTitle']}",
        "fingerprintSha256": fingerprint,
        "verificationUrl": verification_url,
        "qrPayload": json.dumps(
            {"v": verification_url, "cert": certificate_id, "sha256": fingerprint}, separators=(",", ":")
        ),
        "note": "Verify the QR at the verification URL; the SHA-256 fingerprint "
        "must match the issued payload (tamper-evident).",
    }


@router.get("/{teacher_id}/card")
async def teacher_card(teacher_id: str, user: dict = Depends(_user)):
    """Public teacher card: name, experience/qualification letters (with
    verification status), languages taught, domain, rating and course counts —
    strictly from real teacher_profiles / kyc_cases / courses docs."""
    from app.services.kyc import latest_instructor_case

    teacher = await get_doc("teacher_profiles", teacher_id)
    owner = await get_user(teacher_id)
    if teacher is None and owner is None:
        _error(404, "TEACHER_NOT_FOUND", "teacher not found")
    courses = await query("courses", [("instructorId", "==", teacher_id), ("status", "==", "published")], limit=100)
    case = await latest_instructor_case(teacher_id)
    letters = [
        {
            "type": d.get("type"),
            "status": d.get("status"),
            "verifiedAt": d.get("reviewedAt"),
            "issuer": d.get("issuer", ""),
        }
        for d in (case or {}).get("docs") or []
        if d.get("type") in ("experience_letter", "qualification_certificate")
    ]
    ratings = [c.get("ratingAverage") for c in courses if c.get("ratingCount", 0) > 0]
    review_count = sum(c.get("ratingCount", 0) for c in courses)
    return {
        "teacherId": teacher_id,
        "name": (teacher or {}).get("name") or (owner or {}).get("name", ""),
        "headline": (teacher or {}).get("headline", ""),
        "qualification": (teacher or {}).get("qualification", ""),
        "experienceYears": (teacher or {}).get("experienceYears"),
        "institution": (teacher or {}).get("institution", ""),
        "domain": (teacher or {}).get("expertise") or [],
        "languages": _languages_taught(courses),
        "letters": letters,
        "isVerified": bool((teacher or {}).get("isVerified")),
        "totalCourses": len(courses),
        "totalStudents": sum(c.get("salesCount", 0) for c in courses),
        "ratingAverage": round(sum(ratings) / len(ratings), 1) if ratings else None,
        "reviewCount": review_count,
    }


# ---------------------------------------------------------------------------
# Public Teachers Directory & Teacher Profile by ID
# ---------------------------------------------------------------------------
@router.get("")
async def list_teachers(page: int = 1, pageSize: int = 20):
    teachers = await query("teacher_profiles", [], limit=100)
    if not teachers:
        return {"data": [], "total": 0, "page": page, "pageSize": pageSize}
    teachers.sort(key=lambda t: t.get("experienceYears", 0), reverse=True)
    start = (page - 1) * pageSize
    return {"data": teachers[start : start + pageSize], "total": len(teachers), "page": page, "pageSize": pageSize}


@router.get("/{teacher_id}")
async def get_teacher_public_profile(teacher_id: str):
    teacher = await get_doc("teacher_profiles", teacher_id)
    if teacher is None:
        u = await get_user(teacher_id)
        if u is None:
            _error(404, "TEACHER_NOT_FOUND", "teacher profile not found")
        teacher = {
            "id": teacher_id,
            "userId": teacher_id,
            "name": u.get("name") or "Expert Instructor",
            "headline": "Agronomy Specialist",
            "bio": "Certified agricultural instructor and farm advisor.",
            "institution": "GyanSetu Gurukul",
            "qualification": "Certified Agronomist",
            "expertise": ["Agronomy", "Crop Protection"],
            "experienceYears": 5,
            "avatarUrl": "",
            "isVerified": True,
        }

    courses = await query("courses", [("instructorId", "==", teacher_id), ("status", "==", "published")], limit=100)
    for c in courses:
        c.pop("rejectedReason", None)
        c.pop("mediaUrl", None)

    total_students = sum(c.get("salesCount", 0) for c in courses)
    ratings = [c.get("ratingAverage", 5.0) for c in courses if c.get("ratingCount", 0) > 0]
    avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 4.9

    teacher_public = dict(teacher)
    teacher_public.pop("bankAccountNumber", None)
    teacher_public.pop("bankIfsc", None)
    teacher_public.pop("bankAccountName", None)
    teacher_public["courses"] = courses
    teacher_public["totalCourses"] = len(courses)
    teacher_public["totalStudents"] = total_students
    teacher_public["ratingAverage"] = avg_rating

    return teacher_public
