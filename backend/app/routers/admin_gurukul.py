"""Superadmin operations for the Gurukul Instructor persona (Module 04.06).

Admin surface over the gurukul domain: courses (full management incl. approve
via review + suspend), batches, per-course questions (collection group), and
the academic studio content feed (videos + articles).

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory, every
action recorded in the upstream audit_logs collection.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_db, get_doc, query, set_doc
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/gurukul", tags=["admin-gurukul"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _admin_uid(claims: dict) -> str:
    return claims.get("uid") or claims.get("id", "")


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


# -------------------------------------------------------------------- courses

@router.get("/courses")
async def list_courses_admin(
    status: str = "",
    instructor: str = "",
    search: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("courses", limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("status") or d.get("reviewStatus") or "").lower()]
    if instructor:
        needle = instructor.lower()
        docs = [d for d in docs if needle in str(d.get("instructorId", "")).lower() or needle in str(d.get("instructor", "")).lower()]
    if search:
        needle = search.lower()
        docs = [d for d in docs if needle in str(d.get("title", "")).lower() or needle in str(d.get("certificateTitle", "")).lower()]
    for d in docs:
        d.setdefault("id", d.get("courseId", ""))
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class CourseAdminIn(BaseModel):
    instructorId: str = ""
    title: str = Field(..., min_length=2)
    category: str = ""
    description: str = ""
    priceRupees: int = Field(0, ge=0)
    status: str = "draft"


@router.post("/courses", status_code=201)
async def create_course_admin(body: CourseAdminIn, admin: dict = Depends(admin_action("gurukul_course_create"))):
    doc_id = str(uuid.uuid4())
    doc = body.model_dump()
    doc.update({"id": doc_id, "createdBy": "admin", "adminId": _admin_uid(admin),
                "createdAt": _now(), "updatedAt": _now(), "enrollments": 0})
    await set_doc("courses", doc_id, doc)
    return doc


@router.put("/courses/{course_id}")
async def update_course_admin(course_id: str, body: CourseAdminIn, admin: dict = Depends(admin_action("gurukul_course_update"))):
    existing = await get_doc("courses", course_id)
    if existing is None:
        _error(404, "NOT_FOUND", "course not found")
    doc = {**existing, **body.model_dump(), "id": course_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("courses", course_id, doc)
    return doc


@router.delete("/courses/{course_id}", status_code=204)
async def delete_course_admin(course_id: str, admin: dict = Depends(admin_action("gurukul_course_delete"))):
    if await get_doc("courses", course_id) is None:
        _error(404, "NOT_FOUND", "course not found")
    await delete_doc("courses", course_id)


class CourseModerationIn(BaseModel):
    reason: str = ""


@router.post("/courses/{course_id}/suspend")
async def suspend_course_admin(course_id: str, body: CourseModerationIn, admin: dict = Depends(admin_action("gurukul_course_suspend"))):
    existing = await get_doc("courses", course_id)
    if existing is None:
        _error(404, "NOT_FOUND", "course not found")
    doc = {**existing, "id": course_id, "status": "suspended", "suspensionReason": body.reason, "updatedAt": _now(),
           "adminReview": {"decision": "suspended", "reason": body.reason, "by": _admin_uid(admin), "at": _now()}}
    await set_doc("courses", course_id, doc)
    return doc


# -------------------------------------------------------------------- batches

@router.get("/batches")
async def list_batches_admin(
    status: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("course_batches", limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("status", "")).lower()]
    for d in docs:
        d.setdefault("id", d.get("batchId", ""))
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)


class BatchEditIn(BaseModel):
    name: str | None = None
    status: str | None = None
    startDate: str | None = None
    notes: str | None = None


@router.put("/batches/{batch_id}")
async def update_batch_admin(batch_id: str, body: BatchEditIn, admin: dict = Depends(admin_action("gurukul_batch_update"))):
    existing = await get_doc("course_batches", batch_id)
    if existing is None:
        _error(404, "NOT_FOUND", "batch not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    doc = {**existing, **changes, "id": batch_id, "updatedAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await set_doc("course_batches", batch_id, doc)
    return doc


@router.delete("/batches/{batch_id}", status_code=204)
async def delete_batch_admin(batch_id: str, admin: dict = Depends(admin_action("gurukul_batch_delete"))):
    if await get_doc("course_batches", batch_id) is None:
        _error(404, "NOT_FOUND", "batch not found")
    await delete_doc("course_batches", batch_id)


# ------------------------------------------------------------------- questions

@router.get("/questions")
async def list_questions_admin(
    answered: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    rows = []
    snaps = get_db().collection_group("questions").stream()
    async for snap in snaps:
        course_id = snap.reference.parent.parent.id
        d = snap.to_dict() or {}
        d["id"] = snap.id
        d["courseId"] = course_id
        rows.append(d)
    if answered in ("true", "1"):
        rows = [r for r in rows if r.get("answered") or r.get("answer")]
    elif answered in ("false", "0"):
        rows = [r for r in rows if not (r.get("answered") or r.get("answer"))]
    rows.sort(key=lambda r: r.get("askedAt") or r.get("createdAt", ""), reverse=True)
    return _page(rows, page, pageSize)


class QuestionEditIn(BaseModel):
    answer: str | None = None
    answered: bool | None = None
    notes: str | None = None


@router.put("/questions/{course_id}/{question_id}")
async def update_question_admin(course_id: str, question_id: str, body: QuestionEditIn,
                                admin: dict = Depends(admin_action("gurukul_question_update"))):
    snap = await get_db().collection("courses").document(course_id).collection("questions").document(question_id).get()
    if not snap.exists:
        _error(404, "NOT_FOUND", "question not found")
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if "answer" in changes:
        changes.setdefault("answered", True)
    doc = {**(snap.to_dict() or {}), **changes, "id": question_id, "answeredAt": _now(),
           "lastAdminAction": {"by": _admin_uid(admin), "at": _now(), "action": "update"}}
    await snap.reference.set(doc)
    return doc


@router.delete("/questions/{course_id}/{question_id}", status_code=204)
async def delete_question_admin(course_id: str, question_id: str, admin: dict = Depends(admin_action("gurukul_question_delete"))):
    snap = await get_db().collection("courses").document(course_id).collection("questions").document(question_id).get()
    if not snap.exists:
        _error(404, "NOT_FOUND", "question not found")
    await snap.reference.delete()


# ---------------------------------------------------------------------- studio

@router.get("/studio")
async def list_studio_admin(
    type: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """Academic studio feed: videos + articles merged into one typed list."""
    items = []
    for v in await query("videos", limit=1000):
        items.append({**v, "itemType": "video", "id": v.get("id") or v.get("videoId", ""),
                      "publishedAt": v.get("publishedDate") or v.get("createdAt", "")})
    for b in await query("blogs", limit=1000):
        items.append({**b, "itemType": "article", "id": b.get("id") or b.get("blogId", ""),
                      "publishedAt": b.get("publishedDate") or b.get("createdAt", "")})
    if type:
        items = [i for i in items if i["itemType"] == type]
    items.sort(key=lambda i: i.get("publishedAt", ""), reverse=True)
    return _page(items, page, pageSize)


# ------------------------------------------------------------------ enrollments

@router.get("/enrollments")
async def list_enrollments_admin(
    status: str = "",
    course: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    """All course enrollments (course_purchases) with learner names resolved."""
    docs = await query("course_purchases", limit=2000)
    if status:
        docs = [d for d in docs if status.lower() in str(d.get("learningStatus", "")).lower()]
    if course:
        docs = [d for d in docs if course.lower() in str(d.get("courseId", "")).lower()]
    cache: dict[str, str] = {}
    for d in docs:
        uid = d.get("userId") or d.get("learnerId") or ""
        if uid and uid not in cache:
            user = await get_doc("users", uid)
            cache[uid] = (user or {}).get("name", "")
        d.setdefault("id", d.get("purchaseId", d.get("courseId", "")))
        d["learnerName"] = cache.get(uid, "")
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return _page(docs, page, pageSize)
