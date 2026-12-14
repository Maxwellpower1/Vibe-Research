"""Tonghuashun official REST (fuyao.aicubes.cn). Optional keyed fallback.

Not the unauthenticated quota-h gateway in ths_quote.py. Used only after
Tencent / easy-tdx (quotes) or Tencent / baostock (daily bars) come back empty.
No key means no request. Does not page the full market.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone

import astock

log = logging.getLogger("hithink")

BASE = "https://fuyao.aicubes.cn"
_RETRY_CODES = {4001, 5001, 5002, 5003}
_SHANGHAI = timezone(timedelta(hours=8))
_BATCH = 20


class HithinkError(RuntimeError):
    def __init__(self, code: int, message: str, request_id: str = ""):
        self.code = int(code)
        self.request_id = request_id or ""
        text = f"hithink {self.code}: {message}"
        if self.request_id:
            text = f"{text} request_id={self.request_id}"
        super().__init__(text)


def api_key() -> str:
    return os.environ.get("HITHINK_FINANCE_API_KEY", "").strip()


def enabled() -> bool:
    return bool(api_key())


def thscode(code: str) -> str | None:
    """Project ticker spelling -> 600519.SH. Non A-share codes return None."""
    raw = (code or "").strip()
    try:
        digits = astock.norm_ticker(raw)
    except ValueError:
        return None
    suf = {"sh": "SH", "sz": "SZ", "bj": "BJ"}.get(astock.get_prefix(raw))
    if not suf:
        return None
    return f"{digits}.{suf}"


def _num(value):
    if value is None or value == "":
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if out != out:
        return None
    return out


def _clock(ms) -> str:
    if not isinstance(ms, (int, float)) or ms <= 0:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=_SHANGHAI).strftime("%Y-%m-%d %H:%M")


def _day(ms) -> str:
    if not isinstance(ms, (int, float)) or ms <= 0:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=_SHANGHAI).strftime("%Y-%m-%d")


def _proxy_forced() -> bool:
    return os.environ.get("VR_DATA_PROXY", "").strip().lower() in ("1", "true", "yes")


def _http_get(url: str, params: dict, headers: dict, direct: bool):
    import requests

    session = requests.Session()
    session.trust_env = not direct
    try:
        response = session.get(url, params=params, headers=headers, timeout=12)
    finally:
        session.close()
    try:
        body = response.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    return response.status_code, body


def _once(path: str, params: dict, headers: dict, fetch):
    if fetch is not None:
        return fetch(path, params, headers)
    url = BASE + path
    modes = [False] if _proxy_forced() else [True, False]
    last = None
    for direct in modes:
        try:
            return _http_get(url, params, headers, direct)
        except Exception as exc:  # noqa: BLE001 — connection failure tries the other route
            last = exc
    log.warning("hithink connect failed: %s", type(last).__name__ if last else "error")
    return 0, {}


def get(path: str, params: dict | None = None, *, fetch=None, sleep=time.sleep):
    """GET one endpoint. Success is HTTP 200 and body code == 0. Returns data."""
    key = api_key()
    if not key:
        raise HithinkError(2001, "missing HITHINK_FINANCE_API_KEY")
    headers = {"X-api-key": key, "User-Agent": "VibeResearch/hithink"}
    query = params or {}
    last: HithinkError | None = None
    for attempt in range(3):
        status, body = _once(path, query, headers, fetch)
        code = body.get("code") if isinstance(body, dict) else None
        message = str(body.get("message") or "") if isinstance(body, dict) else ""
        if key and key in message:
            message = message.replace(key, "***")
        request_id = str(body.get("request_id") or "") if isinstance(body, dict) else ""
        if status == 200 and code == 0:
            return body.get("data")
        try:
            numeric = int(code) if code is not None else status
        except (TypeError, ValueError):
            numeric = status or 5001
        err = HithinkError(numeric, message or f"HTTP {status}", request_id)
        retry = numeric in _RETRY_CODES or status in (0, 429) or status >= 500
        last = err
        if retry and attempt < 2:
            sleep(0.4 * (2 ** attempt))
            continue
        raise err
    raise last or HithinkError(5001, "no response")


def _snapshot_row(item: dict, when: str) -> dict | None:
    price = _num(item.get("last_price"))
    if price is None:
        return None
    ticker = str(item.get("ticker") or "")
    prefix = {"SH": "sh", "SZ": "sz", "BJ": "bj"}.get(str(item.get("thscode") or "").rsplit(".", 1)[-1])
    if not prefix or len(ticker) != 6:
        parsed = thscode(str(item.get("thscode") or ""))
        if not parsed:
            return None
        ticker, _, suf = parsed.partition(".")
        prefix = suf.lower()
    symbol = f"{prefix}{ticker}"
    return {
        "symbol": symbol,
        "price": price,
        "prev": _num(item.get("prev_price")),
        "change": _num(item.get("price_change")),
        "pct": _num(item.get("price_change_ratio_pct")),
        "volume": _num(item.get("volume")),
        "amount": _num(item.get("turnover")),
        "time": when,
    }


def quotes_for_hub(codes: list[str], *, fetch=None) -> dict[str, dict]:
    """A-share last prices keyed by the caller's code. Empty when the key is unset."""
    if not enabled():
        return {}
    wanted: list[tuple[str, str]] = []
    for code in codes:
        ts = thscode(code)
        if ts:
            wanted.append((code, ts))
    out: dict[str, dict] = {}
    for start in range(0, len(wanted), _BATCH):
        chunk = wanted[start:start + _BATCH]
        try:
            data = get(
                "/api/a-share/prices/snapshot",
                {"thscodes": ",".join(ts for _code, ts in chunk)},
                fetch=fetch,
            ) or {}
        except HithinkError as exc:
            log.warning("hithink snapshot skipped code=%s", exc.code)
            continue
        when = _clock((data or {}).get("timestamp"))
        by_ts = {}
        for item in (data or {}).get("item") or []:
            if not isinstance(item, dict):
                continue
            row = _snapshot_row(item, when)
            if row:
                by_ts[str(item.get("thscode") or "")] = row
        for code, ts in chunk:
            row = by_ts.get(ts)
            if row:
                out[code] = row
                out[row["symbol"]] = row
    return out


def daily_bars(code: str, n: int = 250, *, fetch=None) -> dict:
    """Forward-adjusted daily bars. Empty when the key is unset or the code is not A-share."""
    if not enabled():
        return {}
    ts = thscode(code)
    symbol = astock.resolve_symbol(code)
    if not ts or not symbol:
        return {}
    count = max(20, min(int(n or 250), 1000))
    end = int(time.time() * 1000)
    start = end - int(min(count * 2, 3650) * 86400 * 1000)
    try:
        data = get(
            "/api/a-share/prices/historical",
            {
                "thscode": ts,
                "interval": "1d",
                "start": start,
                "end": end,
                "adjust": "forward",
            },
            fetch=fetch,
        ) or {}
    except HithinkError as exc:
        log.warning("hithink daily skipped code=%s", exc.code)
        return {}
    bars = []
    for item in (data or {}).get("item") or []:
        if not isinstance(item, dict):
            continue
        close = _num(item.get("close_price"))
        day = _day(item.get("date_ms"))
        if close is None or not day:
            continue
        bars.append({
            "datetime": day,
            "open": _num(item.get("open_price")),
            "high": _num(item.get("high_price")),
            "low": _num(item.get("low_price")),
            "close": close,
            "volume": _num(item.get("volume")),
            "amount": _num(item.get("turnover")),
        })
    if not bars:
        return {}
    tail = bars[-count:]
    prev = tail[-2]["close"] if len(tail) > 1 else None
    return {
        "code": symbol[2:],
        "symbol": symbol,
        "name": symbol[2:],
        "resolution": "1D",
        "adjust": "qfq",
        "source": "hithink",
        "prev_close": prev,
        "bars": tail,
    }


_IPO_MARKETS = (("sh_sz", "沪深"), ("bj", "京"))
_IPO_STATUS = (
    ("subscribable", "可申购"),
    ("upcoming", "待申购"),
    ("awaiting_listing", "待上市"),
)


def ipo_calendar(*, fetch=None) -> dict:
    """沪深京打新日历. Missing price and dates stay null. No key raises, no request."""
    if not enabled():
        raise HithinkError(2001, "missing HITHINK_FINANCE_API_KEY")
    items: list[dict] = []
    errors: list[Exception] = []
    for market, market_label in _IPO_MARKETS:
        for status, status_label in _IPO_STATUS:
            try:
                data = get(
                    "/api/a-share/ipo/calendar-list",
                    {"market": market, "status": status},
                    fetch=fetch,
                ) or {}
            except Exception as exc:
                errors.append(exc)
                continue
            for row in data.get("item") or []:
                if not isinstance(row, dict) or not row.get("name"):
                    continue
                items.append({
                    "market": market_label,
                    "status": status_label,
                    "thscode": row.get("thscode") or None,
                    "ticker": str(row.get("ticker") or ""),
                    "name": str(row.get("name")),
                    "subscription_code": row.get("subscription_code") or None,
                    "subscription_date": row.get("subscription_date") or None,
                    "listing_date": row.get("listing_date") or None,
                    "issue_price": _num(row.get("issue_price")),
                })
    if not items and errors:
        raise errors[0]
    return {"count": len(items), "items": items}
