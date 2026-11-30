import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.cache import cache_delete, cache_get, cache_set
from app.core.db import get_doc, query
from app.core.deps import current_user_id
from app.services import mandi_gov_data
from app.services.mandi_forecast import CACHE_COLLECTION as FORECAST_COLLECTION
from app.services.mandi_forecast import forecast_doc_id
from app.services.mandi_smart import build_smart_select_state, decide_smart_select
from app.services.mandi_gov_data import GovFeedError
from app.services.users import get_user

router = APIRouter(prefix="/mandi", tags=["mandi"])

# Mandi prices are government open data (an anonymous slice is already served at
# /mandi/public/live) — every signed-in persona may read them; only the user
# doc must exist. Persona-specific writes live in their own routers.

# Government open-data feed (services/mandi_gov_data.py owns the live price
# cache keys): the filter catalog built from stored snapshots is cached 15 min.
FILTERS_CACHE_TTL_SECONDS = 15 * 60

# Smart mandi selection (brief M12, SDR) — question set / AI-feature tag / cache
# live in services/mandi_smart.py (rule 10); the AI call is never triggered by a
# page view (task 1.12).
SMART_SELECT_CACHE_TTL_SECONDS = 900


def _error(status_code: int, code: str, message: str, field_errors: dict | None = None):
    raise HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "fieldErrors": field_errors or {}},
    )


async def _mandi_user(uid: str = Depends(current_user_id)) -> dict:
    user = await get_user(uid)
    if user is None:
        _error(404, "NOT_FOUND", "user not found")
    return user


def _crop_match(crop: str, commodity: str) -> bool:
    return crop.lower() in commodity.lower()


async def _default_mandi(user: dict) -> str | None:
    """Fallback mandi for history/forecast when the caller omits `mandi`:
    the first registered mandi in the farmer's own district, else the
    district name itself (matches `… District APMC`-style mandi names)."""
    district = (user.get("district") or "").strip()
    if not district:
        return None
    docs = await query("mandis", [], limit=1000)
    for doc in docs:
        if (doc.get("district") or "").strip().lower() == district.lower() and doc.get("name"):
            return str(doc["name"])
    return district


@router.get("/prices")
async def list_prices(
    crop: str | None = None,
    district: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    page: int = 1,
    pageSize: int = 20,
    user: dict = Depends(_mandi_user),
):
    docs = await query("mandi_prices", [], limit=1000)
    if crop:
        docs = [d for d in docs if _crop_match(crop, d.get("commodity", ""))]
    total = len(docs)
    start = (page - 1) * pageSize
    return {"data": docs[start:start + pageSize], "page": page, "pageSize": pageSize, "total": total}


@router.get("/list")
async def mandi_list(user: dict = Depends(_mandi_user)):
    docs = await query("mandis", [], limit=1000)
    return {
        "data": [
            {"id": d["id"], "name": d["name"], "district": d["district"], "state": d["state"]}
            for d in docs
        ]
    }


@router.get("/vyapari-rates")
async def vyapari_rates(crops: str | None = None, user: dict = Depends(_mandi_user)):
    key = f"vyapari_rates:{crops or 'all'}"
    cached = await cache_get(key)
    if cached is not None:
        return json.loads(cached)
    docs = await query("vyapari_rates", [], limit=1000)
    if crops:
        wanted = [c.strip().lower() for c in crops.split(",")]
        docs = [d for d in docs if any(c in d.get("crop", "").lower() for c in wanted)]
    payload = {"data": docs, "cachedAt": datetime.now(timezone.utc).isoformat()}
    await cache_set(key, json.dumps(payload), ttl_seconds=7200)
    return payload


@router.get("/compare")
async def compare(
    crop: str | None = None,
    commodity: str | None = None,
    quantityQuintals: float = 20.0,
    lat: float | None = None,
    lng: float | None = None,
    user: dict = Depends(_mandi_user),
):
    target_crop = crop or commodity
    if not target_crop:
        _error(422, "VALIDATION_ERROR", "crop is required", {"crop": "required"})
    if quantityQuintals <= 0:
        _error(422, "INVALID_QUANTITY", "quantityQuintals must be greater than 0", {"quantityQuintals": "must be greater than 0"})
    docs = await query("mandi_prices", [], limit=1000)
    # National Agmarknet aggregates are benchmarks, not sellable mandis.
    docs = [d for d in docs if d.get("source") != "agmarknet"]
    docs = [d for d in docs if _crop_match(target_crop, d.get("commodity", ""))]
    if not docs:
        # Fallback to all nearby mandis for benchmark comparison
        docs = await query("mandi_prices", [], limit=20)
    items = [
        {
            "mandiName": d.get("mandiName", "APMC Mandi"),
            "commodity": d.get("commodity", crop),
            "modalPrice": d.get("modalPrice", 0),
            # Transport is priced at a flat ₹12/km (the spec'd rate): the raw
            # product is returned (not rounded) so the client sees the exact fare.
            "transportCost": float(d.get("distanceKm", 10)) * 12,
            "netProfit": round(float(d.get("modalPrice", 0)) * quantityQuintals - float(d.get("distanceKm", 10)) * 12),
        }
        for d in docs
    ]
    items.sort(key=lambda i: i["netProfit"], reverse=True)
    return {"data": items}


@router.get("/prices/history")
async def price_history(
    crop: str | None = None,
    commodity: str | None = None,
    mandi: str | None = None,
    months: int = 3,
    user: dict = Depends(_mandi_user),
):
    target = crop or commodity
    target_mandi = (mandi or "").strip() or await _default_mandi(user)
    if not target or not target_mandi:
        _error(
            422,
            "VALIDATION_ERROR",
            "crop and mandi are required",
            {k: "required" for k, v in (("crop", target), ("mandi", target_mandi)) if not v},
        )
    months = max(1, min(36, months))
    docs = await query("mandi_price_history", [], limit=10000)
    filtered = [
        d
        for d in docs
        if _crop_match(target, d.get("commodity", ""))
        and target_mandi.lower() in d.get("mandiName", "").lower()
    ]
    filtered.sort(key=lambda d: d.get("date", ""))
    filtered = filtered[-months * 30:]
    return {"data": [{"date": d["date"], "modalPrice": d["modalPrice"]} for d in filtered]}


@router.get("/forecast")
async def forecast(
    crop: str | None = None,
    commodity: str | None = None,
    mandi: str | None = None,
    user: dict = Depends(_mandi_user),
):
    target_crop = crop or commodity
    target_mandi = (mandi or "").strip() or await _default_mandi(user)
    missing = {}
    if not target_crop:
        missing["crop"] = "required"
    if not target_mandi:
        missing["mandi"] = "required"
    if missing:
        _error(422, "VALIDATION_ERROR", "crop and mandi are required", missing)
    doc = await get_doc(FORECAST_COLLECTION, forecast_doc_id(target_crop, target_mandi))
    if doc is None:
        _error(404, "FORECAST_NOT_FOUND", "no forecast cached for this crop and mandi — run the nightly job")
    return {"data": doc}


class SmartSelectRequest(BaseModel):
    crop: str
    quantityQuintals: float = Field(gt=0)
    district: str | None = None
    state: str | None = None


def _smart_select_candidates(docs: list[dict]) -> list[dict]:
    """Map mandi_prices docs to the state-builder candidate shape.

    `modalPrice` is stored in rupees/quintal (services/mandi_smart converts once
    to paisa). Commission is deducted only when a doc states it — never invented
    (rule 1); the default is no commission.
    """
    return [
        {
            "mandi": doc.get("mandiName") or "",
            "modalPrice": doc.get("modalPrice"),
            "distanceKm": doc.get("distanceKm", 0),
            "commission_paisa": doc.get("commissionPaisa"),
        }
        for doc in docs
        if doc.get("mandiName")
    ]


@router.post("/smart-select")
async def smart_select(body: SmartSelectRequest, user: dict = Depends(_mandi_user)):
    """Smart mandi selection (brief M12, SDR) — launches at `suggest`.

    Net-after-transport is always plain integer-paisa arithmetic
    (`services/mandi_smart.net_after_transport_paisa`): the AI (via the gateway —
    rule 10) only supplies the ordering + a vernacular `explain_key`, and any
    missing/invalid answer degrades to the deterministic net ranking.
    """
    crop = body.crop.strip()
    if not crop:
        _error(422, "VALIDATION_ERROR", "crop is required", {"crop": "required"})
    qty = int(round(body.quantityQuintals))
    if qty < 1:
        _error(422, "INVALID_QUANTITY", "quantityQuintals must be at least 1")

    docs = await query("mandi_prices", [], limit=1000)
    # National Agmarknet aggregates are benchmarks, not sellable mandis.
    docs = [d for d in docs if d.get("source") != "agmarknet"]
    docs = [d for d in docs if _crop_match(crop, d.get("commodity", ""))]
    if not docs:
        _error(
            422,
            "NO_MANDI_DATA",
            "crop has no mandi data",
            {"crop": "no mandi data for this crop"},
        )

    district = (body.district or user.get("district") or "").strip()
    state = await build_smart_select_state(
        {"crop": crop, "quantity_quintals": qty, "district": district},
        {
            "district": district,
            "state": (body.state or user.get("state") or "").strip(),
            "village": str(user.get("village") or ""),
        },
        _smart_select_candidates(docs),
    )

    cache_key = "mandi_smart_select:" + ":".join(
        [
            crop.lower(),
            district.lower(),
            ",".join(sorted(candidate["mandi"].lower() for candidate in state["candidates"])),
        ]
    )
    decision: dict | None = None
    raw = await cache_get(cache_key)
    if raw is not None:
        try:
            decision = json.loads(raw)
        except ValueError:
            decision = None
    if decision is None:
        result = await decide_smart_select(state, str(user.get("id") or ""))
        decision = {
            "ranking": list((result.answers or {}).get("ranking") or []),
            "explainKey": (result.answers or {}).get("explain_key"),
            "confidence": float(result.confidence or 0.0),
            "decisionId": result.decision_id,
            "source": result.source,
        }
        await cache_set(
            cache_key, json.dumps(decision), ttl_seconds=SMART_SELECT_CACHE_TTL_SECONDS
        )

    # Deterministic net ranking is the truth the AI order is validated against.
    deterministic = [candidate["mandi"] for candidate in state["candidates"]]
    by_name = {candidate["mandi"]: candidate for candidate in state["candidates"]}
    ai_ranking = [str(name) for name in (decision.get("ranking") or [])]
    used_ai = (
        decision.get("source") in ("jev", "gemini", "shim")
        and len(ai_ranking) == len(deterministic)
        and set(ai_ranking) == set(deterministic)
    )
    ranking = ai_ranking if used_ai else deterministic

    candidates = []
    for index, name in enumerate(ranking, start=1):
        item = by_name[name]
        candidates.append(
            {
                "rank": index,
                "mandi": name,
                "modalPricePaisa": item["modal_price_paisa"],
                "distanceKm": item["distance_km"],
                "transportFarePaisa": item["transport_fare_paisa"],
                "commissionPaisa": item["commission_paisa"],
                "netPaisa": item["net_paisa"],
            }
        )

    return {
        "data": {
            "crop": crop,
            "quantityQuintals": qty,
            "district": district,
            "source": "ai" if used_ai else "fallback",
            "automationLevel": "suggest",
            "confidence": float(decision.get("confidence") or 0.0),
            "decisionId": decision.get("decisionId"),
            "explainKey": str(decision.get("explainKey") or "net_after_transport"),
            "best": candidates[0] if candidates else None,
            "candidates": candidates,
        }
    }


# ---------- Government open-data live feed (data.gov.in via techlitinc.in) ----------


def _gov_error(exc: GovFeedError):
    """Map upstream failures onto the standard error envelope — never leak raw
    upstream bodies, stack traces or credentials."""
    if exc.kind == "validation":
        _error(422, "VALIDATION_ERROR", str(exc))
    if exc.kind == "malformed":
        _error(502, "UPSTREAM_MALFORMED", "government price feed returned an unusable response")
    if exc.kind == "http" and exc.status is not None and exc.status < 500:
        _error(502, "UPSTREAM_REJECTED", "government price feed rejected the request")
    _error(503, "UPSTREAM_UNAVAILABLE", "government price feed is unavailable right now — please try again shortly")


def _resolve_live_params(district: str | None, commodity: str | None, user: dict) -> tuple[str, str | None]:
    """District defaults to the caller's profile district; both names are
    validated as non-empty bounded strings before they reach the upstream."""
    try:
        resolved = (
            mandi_gov_data.clean_name(district, "district")
            if district
            else (user.get("district") or "").strip()
        )
        if not resolved:
            _error(422, "VALIDATION_ERROR", "district is required — pick one", {"district": "required"})
        cleaned_commodity = mandi_gov_data.clean_name(commodity, "commodity") if commodity else None
    except GovFeedError as exc:
        _error(422, "VALIDATION_ERROR", str(exc))
    return resolved, cleaned_commodity


@router.get("/live/filters")
async def live_filters(user: dict = Depends(_mandi_user)):
    """Distinct districts / commodities / mandis from the stored genuine snapshots.

    The government feed exposes no upstream filter catalog, so filters are
    derived from accumulated `mandi_price_history` snapshot docs (source
    "gov-data") — never scraped.
    """
    cached = await cache_get("mandi-gov:filters")
    if cached is not None:
        return json.loads(cached)
    docs = await query("mandi_price_history", [("source", "==", "gov-data")], limit=10000)
    districts = sorted({d["district"] for d in docs if d.get("district")})
    commodities = sorted({d["commodity"] for d in docs if d.get("commodity")})
    mandis = [
        {"name": name, "district": district}
        for name, district in sorted(
            {(d.get("mandiName"), d.get("district")) for d in docs if d.get("mandiName")}
        )
    ]
    payload = {
        "districts": districts,
        "commodities": commodities,
        "mandis": mandis,
        "records": len(docs),
        "source": mandi_gov_data.SOURCE,
    }
    await cache_set("mandi-gov:filters", json.dumps(payload), ttl_seconds=FILTERS_CACHE_TTL_SECONDS)
    return payload


@router.get("/live")
async def live_prices(
    district: str | None = None,
    commodity: str | None = None,
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(_mandi_user),
):
    """Latest reported mandi prices from government open data.

    Daily reported figures — NOT a real-time stream. District defaults to the
    caller's profile district.
    """
    if offset < 0:
        _error(422, "VALIDATION_ERROR", "offset must be >= 0", {"offset": "must be >= 0"})
    resolved, cleaned_commodity = _resolve_live_params(district, commodity, user)
    try:
        return await mandi_gov_data.get_live_prices(
            resolved, commodity=cleaned_commodity, limit=limit, offset=offset
        )
    except GovFeedError as exc:
        _gov_error(exc)


@router.post("/live/refresh")
async def live_refresh(
    district: str | None = None,
    commodity: str | None = None,
    limit: int = 100,
    offset: int = 0,
    user: dict = Depends(_mandi_user),
):
    """Invalidate the gov-feed cache for these params and fetch fresh data.

    One cheap upstream GET — never runs the retired Agmarknet scraper. When the
    upstream fails, the last-good snapshot is returned flagged stale.
    """
    if offset < 0:
        _error(422, "VALIDATION_ERROR", "offset must be >= 0", {"offset": "must be >= 0"})
    resolved, cleaned_commodity = _resolve_live_params(district, commodity, user)
    await cache_delete(
        mandi_gov_data.live_cache_key(
            resolved, cleaned_commodity, mandi_gov_data.clamp_limit(limit), offset
        )
    )
    try:
        payload = await mandi_gov_data.get_live_prices(
            resolved, commodity=cleaned_commodity, limit=limit, offset=offset, refresh=True
        )
    except GovFeedError as exc:
        _gov_error(exc)
    return {**payload, "refreshed": True}


# Public landing-page showcase slice of the government feed. Anonymous callers
# have no profile district, so requests are restricted to a small whitelist of
# major markets (bounds the upstream/cache surface) and a tight result cap.
PUBLIC_LIVE_DISTRICTS = ("Pune", "Nashik", "Indore", "Rajkot", "Karnal", "Ludhiana")
PUBLIC_LIVE_MAX_LIMIT = 12


@router.get("/public/live")
async def public_live_prices(
    district: str | None = None,
    commodity: str | None = None,
    limit: int = 10,
    offset: int = 0,
):
    """Anonymous-safe read of the government open-data mandi feed for the
    public landing page. Same payload shape as /mandi/live; the district must
    come from PUBLIC_LIVE_DISTRICTS and defaults to the first showcase market."""
    if offset < 0:
        _error(422, "VALIDATION_ERROR", "offset must be >= 0", {"offset": "must be >= 0"})
    limit = max(1, min(PUBLIC_LIVE_MAX_LIMIT, limit))
    try:
        cleaned = mandi_gov_data.clean_name(district, "district") if district else PUBLIC_LIVE_DISTRICTS[0]
        match = next((d for d in PUBLIC_LIVE_DISTRICTS if d.lower() == cleaned.lower()), None)
        if match is None:
            _error(
                422,
                "VALIDATION_ERROR",
                f"district must be one of: {', '.join(PUBLIC_LIVE_DISTRICTS)}",
                {"district": "unsupported showcase district"},
            )
        cleaned_commodity = mandi_gov_data.clean_name(commodity, "commodity") if commodity else None
    except GovFeedError as exc:
        _error(422, "VALIDATION_ERROR", str(exc))
    try:
        return await mandi_gov_data.get_live_prices(
            match, commodity=cleaned_commodity, limit=limit, offset=offset
        )
    except GovFeedError as exc:
        _gov_error(exc)


@router.get("/analytics/movers")
async def analytics_movers(user: dict = Depends(_mandi_user)):
    """Gainers/losers are not computable from the government feed: it reports
    one day of prices (no previous-day figures). Explicitly unsupported rather
    than silently scraping the retired source — genuine movers need accumulated
    `mandi_price_history` snapshots, which the daily snapshot job is building."""
    _error(
        501,
        "UNSUPPORTED_ANALYTICS",
        "gainers/losers need stored day-over-day history — not available for the government data feed yet",
    )
