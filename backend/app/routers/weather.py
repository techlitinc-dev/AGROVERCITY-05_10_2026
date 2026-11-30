import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.cache import cache_get, cache_set
from app.core.db import set_doc
from app.core.deps import current_user_id
from app.services.users import get_user
from app.services.weather import fetch_weather

router = APIRouter(tags=["weather"])


@router.get("/weather")
async def get_weather(lat: float = 20.0, lng: float = 73.8, uid: str = Depends(current_user_id)):
    key = f"weather:{round(lat, 1)}:{round(lng, 1)}"
    cached = await cache_get(key)
    if cached is not None:
        data = json.loads(cached)
    else:
        data = await fetch_weather(lat, lng)
        await cache_set(key, json.dumps(data), ttl_seconds=1800)
    # Superadmin analytics (Common Feature 05.06): log the lookup with the
    # exact payload the user saw. Never blocks the response.
    try:
        user = await get_user(uid) or {}
        place = data.get("place") or data.get("location") or {}
        await set_doc("weather_lookups", str(uuid.uuid4()), {
            "userId": uid,
            "userName": user.get("name", ""),
            "userPersona": user.get("activeProfile") or user.get("primaryProfile") or "",
            "lat": lat,
            "lng": lng,
            "state": place.get("state") or user.get("state") or "",
            "district": place.get("district") or place.get("name") or user.get("district") or "",
            "dataType": "forecast",
            "source": data.get("source") or data.get("provider") or "weather-api",
            "cropContext": data.get("crop") or "",
            "payload": json.dumps(data, ensure_ascii=False)[:4000],
            "at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        pass
    return data
