"""Event-page exchange notices. Public NoticeHub timeline, no login filters.

One cache family (event_notice). Not event_cal, not event_rank, not warmup.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import astock
import requests

URL = "https://noticehub.shinnytech.com/v1/public/notices"
SRC = "https://noticehub.shinnytech.com/"
LIMIT = 40
BJ = timezone(timedelta(hours=8))

Fetch = Callable[[], Any]


def _ymd(v: Any) -> str:
    s = str(v or "").strip()
    if not s:
        return ""
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.astimezone(BJ).date().isoformat()
    except ValueError:
        return s[:10] if len(s) >= 10 else ""


def parse_notices(payload: Any) -> list[dict[str, Any]]:
    """Slim public timeline. Skip filter fields that trip the login wall."""
    raw_items = payload.get("items") if isinstance(payload, dict) else payload
    if not isinstance(raw_items, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        title = str(raw.get("title") or "").strip()
        nid = str(raw.get("notice_id") or "").strip()
        if not title:
            continue
        key = nid or title
        if key in seen:
            continue
        seen.add(key)
        types = [str(t).strip() for t in (raw.get("notice_types") or []) if str(t).strip()]
        out.append({
            "id": nid,
            "exchange": str(raw.get("exchange") or "").strip().upper(),
            "title": title,
            "summary": (str(raw.get("summary") or "").strip() or None),
            "impact": str(raw.get("impact_level") or "").strip().upper(),
            "types": types,
            "published": _ymd(raw.get("published_at")),
            "url": str(raw.get("canonical_url") or "").strip(),
        })
    return out


def notices_ok(data: Any) -> bool:
    return isinstance(data, dict) and isinstance(data.get("items"), list)


def _get() -> Any:
    r = requests.get(
        URL,
        params={"limit": LIMIT},
        headers={"User-Agent": astock.UA, "Accept": "application/json"},
        timeout=12,
    )
    r.raise_for_status()
    return r.json()


def notices(fetch: Fetch | None = None) -> dict[str, Any]:
    raw = (fetch or _get)()
    items = parse_notices(raw)
    return {"items": items, "count": len(items), "src": SRC}
