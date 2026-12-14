"""A-share daily bars from Baostock when Tencent / mootdx are empty.

Lazy import: missing package returns an install hint, it does not crash the process.
Bars are always [{date, open, high, low, close, volume}].
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from cache import TTLCache

logger = logging.getLogger(__name__)

_BJ = timezone(timedelta(hours=8))
_CACHE = TTLCache(maxsize=256, default_ttl=3600, negative_ttl=60, name="ext_feeds")

_A_RE = re.compile(r"^(?:(?:sh|sz|bj)\.)?(\d{6})(?:\.(?:SH|SZ|BJ))?$", re.I)


def _has(mod: str) -> bool:
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def _bar(date: str, o: float, h: float, l: float, c: float, v: float) -> dict:
    return {
        "date": str(date)[:10],
        "open": float(o),
        "high": float(h),
        "low": float(l),
        "close": float(c),
        "volume": float(v),
    }


def _trim(bars: list[dict], num: int) -> list[dict]:
    bars = [b for b in bars if b.get("date") and b.get("close") is not None]
    bars.sort(key=lambda b: b["date"])
    n = max(5, min(int(num or 180), 2000))
    return bars[-n:]


def baostock_symbol(code: str) -> str | None:
    """600519 / 600519.SH / sh.600519 -> sh.600519. BJ codes are rejected."""
    raw = (code or "").strip()
    m = _A_RE.match(raw)
    if not m:
        return None
    digits = m.group(1)
    low = raw.lower()
    if digits.startswith(("8", "4")):
        return None
    if low.startswith("sz") or raw.upper().endswith(".SZ") or digits.startswith(("000", "001", "002", "003", "300", "301")):
        return f"sz.{digits}"
    return f"sh.{digits}"


def baostock_kline(symbol: str, num: int = 180) -> dict:
    """A-share daily OHLCV. Volume converted from shares to board lots."""
    bs_code = baostock_symbol(symbol)
    if not bs_code:
        return {}
    if not _has("baostock"):
        return {"error": "baostock 未安装: pip install baostock", "need": "baostock"}
    key = f"baostock:{bs_code}:{num}"
    return _CACHE.get_or_set(key, lambda: _baostock_fetch(bs_code, num), ttl=3600) or {}


def _baostock_fetch(bs_code: str, num: int) -> dict[str, Any]:
    import baostock as bs  # type: ignore

    end = datetime.now(_BJ).date()
    start = end - timedelta(days=max(int(num or 180) * 3, 500))
    lg = bs.login()
    if getattr(lg, "error_code", "0") != "0":
        logger.warning("baostock login failed: %s", getattr(lg, "error_msg", ""))
        return {}
    try:
        rs = bs.query_history_k_data_plus(
            bs_code,
            "date,open,high,low,close,volume",
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            frequency="d",
            adjustflag="2",  # forward-adjusted
        )
        rows: list[dict] = []
        while rs.error_code == "0" and rs.next():
            rows.append(dict(zip(rs.fields, rs.get_row_data())))
    finally:
        bs.logout()
    bars: list[dict] = []
    for row in rows:
        try:
            vol_shares = float(row.get("volume") or 0)
            bars.append(_bar(
                row["date"],
                float(row["open"]), float(row["high"]),
                float(row["low"]), float(row["close"]),
                vol_shares / 100.0,  # shares -> lots
            ))
        except (TypeError, ValueError, KeyError):
            continue
    bars = _trim(bars, num)
    if not bars:
        return {}
    digits = bs_code.split(".", 1)[-1]
    return {
        "code": digits, "name": digits, "market": "CN",
        "source": "baostock", "adjust": "qfq", "bars": bars,
    }
