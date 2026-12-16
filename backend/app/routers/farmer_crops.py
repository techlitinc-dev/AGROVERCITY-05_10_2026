from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.db import get_doc, query_with_ids, set_doc
from app.core.deps import current_user_id
from app.services import advisory as advisory_service
from app.services.users import get_user

router = APIRouter(prefix="/farmer", tags=["farmer"])


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


class CropCycleCreateIn(BaseModel):
    """Manual crop registration. Accepts both canonical fields (crop/areaAcres)
    and the Android My Crops form fields (name/acres)."""

    crop: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=100)
    nameMr: str | None = Field(default=None, max_length=100)
    variety: str | None = Field(default=None, max_length=100)
    acres: float | None = Field(default=None, gt=0, le=100000)
    areaAcres: float | None = Field(default=None, gt=0, le=100000)
    season: str | None = Field(default=None, max_length=50)
    plannedDate: str | None = Field(default=None, max_length=20)
    plotId: str | None = Field(default=None, max_length=200)
    stage: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


class CropCyclePatchIn(BaseModel):
    """Partial update of a farmer's own crop cycle."""

    stage: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)


@router.post("/crops", status_code=201)
async def create_crop_cycle(body: CropCycleCreateIn, uid: str = Depends(current_user_id)):
    """Register a crop manually; retrying the same crop + season updates in place."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    crop = (body.crop or body.name or "").strip()
    if not crop:
        _error(422, "VALIDATION_ERROR", "crop name is required", {"name": "must not be blank"})
    if body.plannedDate:
        try:
            datetime.fromisoformat(body.plannedDate[:10])
        except ValueError:
            _error(422, "VALIDATION_ERROR", "invalid plannedDate", {"plannedDate": "must be YYYY-MM-DD"})

    season = advisory_service.normalize_season(
        body.season
        or (
            advisory_service.season_for_date(body.plannedDate[:10])
            if body.plannedDate
            else advisory_service.current_season()
        )
    )
    now = datetime.now(timezone.utc).isoformat()
    existing = await advisory_service.find_crop_cycle(uid, crop, season)
    was_deleted = advisory_service.is_crop_cycle_deleted(existing)
    cycle_id = str(existing["id"]) if existing else f"{uid}_{crop}_{season}"
    doc = dict(existing) if existing else {
        "id": cycle_id,
        "userId": uid,
        "crop": crop,
        "season": season,
        "fromPlanner": False,
        "isIntent": False,
        "source": "manual",
        "createdAt": now,
    }
    if was_deleted:
        for key in ("isDeleted", "deletedAt", "deletedBy", "deletedByRole", "deleteReason"):
            doc.pop(key, None)
        doc["createdAt"] = now
    area = body.areaAcres if body.areaAcres is not None else body.acres
    updates = {
        "crop": crop,
        "name": body.name or crop,
        "nameMr": body.nameMr,
        "variety": body.variety,
        "areaAcres": area,
        "season": season,
        "plannedDate": body.plannedDate,
        "plotId": body.plotId,
        "stage": body.stage or ("growing" if was_deleted else doc.get("stage") or "growing"),
        "status": body.status or ("growing" if was_deleted else doc.get("status") or "growing"),
        "notes": body.notes,
        "updatedAt": now,
    }
    doc.update({k: v for k, v in updates.items() if v is not None})
    await set_doc("crop_cycles", cycle_id, doc)
    return doc


@router.get("/crops")
async def list_crop_cycles(uid: str = Depends(current_user_id)):
    """The caller's crop cycles (sowing intents + confirmed plans), newest first.

    Cycle documents are written without an id field, so the document id is
    injected here — the stage-update UI PATCHes /crops/{id} and is dead without it."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    docs = await query_with_ids("crop_cycles", [("userId", "==", uid)], limit=500)
    docs = [d for d in docs if not advisory_service.is_crop_cycle_deleted(d)]
    docs.sort(key=lambda d: d.get("createdAt", ""), reverse=True)
    return {"data": docs, "page": 1, "pageSize": 50, "total": len(docs)}


@router.patch("/crops/{cycle_id}")
async def patch_crop_cycle(
    cycle_id: str,
    body: CropCyclePatchIn,
    uid: str = Depends(current_user_id),
):
    """Update stage/status/notes on the caller's own cycle; anything else is a 404."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    doc = await get_doc("crop_cycles", cycle_id)
    if doc is None or doc.get("userId") != uid or advisory_service.is_crop_cycle_deleted(doc):
        _error(404, "CROP_CYCLE_NOT_FOUND", "crop cycle not found")
    now = datetime.now(timezone.utc).isoformat()
    changes = body.model_dump(exclude_none=True)
    doc.update(changes)
    if str(changes.get("status") or "").strip().lower() == "deleted":
        doc.update({
            "status": "deleted",
            "isDeleted": True,
            "deletedAt": now,
            "deletedBy": uid,
            "deletedByRole": "farmer",
        })
    doc["updatedAt"] = now
    await set_doc("crop_cycles", cycle_id, doc)
    return doc


@router.delete("/crops/{cycle_id}", status_code=204)
async def delete_crop_cycle(cycle_id: str, uid: str = Depends(current_user_id)):
    """Soft-delete the caller's own cycle so Superadmin keeps a Deleted record."""
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    doc = await get_doc("crop_cycles", cycle_id)
    if doc is None or doc.get("userId") != uid or advisory_service.is_crop_cycle_deleted(doc):
        _error(404, "CROP_CYCLE_NOT_FOUND", "crop cycle not found")
    now = datetime.now(timezone.utc).isoformat()
    doc.update({
        "status": "deleted",
        "isDeleted": True,
        "deletedAt": now,
        "deletedBy": uid,
        "deletedByRole": "farmer",
        "updatedAt": now,
    })
    await set_doc("crop_cycles", cycle_id, doc)
