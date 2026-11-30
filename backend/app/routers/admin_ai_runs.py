"""Superadmin oversight for AI analysis runs (Common Feature 05.04).

Global read surface over the anonymized `ai_decisions` run log: filters by
module, failure flag and input text; DELETE prunes individual runs (the only
sane mutation for an immutable log). The log carries no user identity by
design — user-level AI analytics live under the farmer-360 endpoints.

Mutations use `admin_action(...)` (Rule 8): X-Audit-Reason mandatory.
"""

import json

from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel

from app.core.db import delete_doc, get_doc, query
from app.core.deps import admin_action, get_current_superadmin

router = APIRouter(prefix="/admin/ai", tags=["admin-ai-runs"])


def _error(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


def _page(items: list, page: int, page_size: int) -> dict:
    total = len(items)
    start = (page - 1) * page_size
    return {"data": items[start:start + page_size], "total": total, "page": page, "pageSize": page_size}


def _failed(run: dict) -> bool:
    if run.get("fallbackUsed"):
        return True
    answers = run.get("answers")
    if isinstance(answers, dict) and answers.get("error"):
        return True
    return False


@router.get("/analysis-runs")
async def list_analysis_runs(
    module: str = "",
    failed: str = "",
    search: str = "",
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    admin: dict = Depends(get_current_superadmin),
):
    docs = await query("ai_decisions", limit=2000)
    if module:
        docs = [d for d in docs if module.lower() in str(d.get("module", "")).lower()]
    if failed in ("true", "1"):
        docs = [d for d in docs if _failed(d)]
    elif failed in ("false", "0"):
        docs = [d for d in docs if not _failed(d)]
    if search:
        needle = search.lower()
        docs = [d for d in docs if needle in json.dumps(d.get("answers") or {}, ensure_ascii=False).lower()]
    docs.sort(key=lambda d: d.get("at", ""), reverse=True)
    return _page(docs, page, pageSize)


@router.delete("/analysis-runs/{decision_id}", status_code=204)
async def delete_analysis_run(decision_id: str, admin: dict = Depends(admin_action("ai_run_prune"))):
    if await get_doc("ai_decisions", decision_id) is None:
        _error(404, "NOT_FOUND", "analysis run not found")
    await delete_doc("ai_decisions", decision_id)
