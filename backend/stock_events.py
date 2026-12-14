"""Per-stock events from Eastmoney datacenter, plus a watchlist calendar.

One cache family per route (stock_events / watch_cal). Not warmup, not quote hub.
Missing numbers stay None. Beijing date for "upcoming".
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any

import astock

BEIJING = timezone(timedelta(hours=8))

_BUYBACK_PROGRESS = {
    "001": "董事会预案",
    "002": "股东大会通过",
    "003": "股东大会否决",
    "004": "实施中",
    "005": "停止实施",
    "006": "完成实施",
}

_CB_QUOTES = (
    "f2~01~CONVERT_STOCK_CODE~CONVERT_STOCK_PRICE,"
    "f235~10~SECURITY_CODE~TRANSFER_PRICE,"
    "f236~10~SECURITY_CODE~TRANSFER_VALUE,"
    "f2~10~SECURITY_CODE~CURRENT_BOND_PRICE,"
    "f237~10~SECURITY_CODE~TRANSFER_PREMIUM_RATIO"
)


def em_day(value: object) -> str:
    text = str(value or "")
    return text[:10] if len(text) >= 10 and text[4:5] == "-" else ""


def em_num(value: object) -> float | None:
    if value is None or value == "" or value == "-":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    else:
        try:
            num = float(value)
        except (TypeError, ValueError):
            return None
    if not math.isfinite(num):
        return None
    return num


def today_beijing(now: datetime | None = None) -> str:
    clock = now or datetime.now(BEIJING)
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=BEIJING)
    else:
        clock = clock.astimezone(BEIJING)
    return clock.date().isoformat()


def map_buyback(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        code = str(r.get("DIM_SCODE") or r.get("SECURITY_CODE") or "")
        if not code:
            continue
        out.append({
            "code": code,
            "name": r.get("SECURITYSHORTNAME") or r.get("SECURITY_NAME_ABBR") or "",
            "progress": _BUYBACK_PROGRESS.get(str(r.get("REPURPROGRESS") or "")),
            "progress_code": r.get("REPURPROGRESS") or "",
            "plan_start": em_day(r.get("REPURSTARTDATE")),
            "plan_end": em_day(r.get("REPURENDDATE")),
            "price_cap": em_num(r.get("REPURPRICECAP")),
            "shares_lower": em_num(r.get("REPURNUMLOWER")),
            "shares_upper": em_num(r.get("REPURNUMCAP")),
            "amount_lower": em_num(r.get("REPURAMOUNTLOWER")),
            "amount_upper": em_num(r.get("REPURAMOUNTLIMIT")),
            "done_shares": em_num(r.get("REPURNUM")),
            "done_amount": em_num(r.get("REPURAMOUNT")),
            "latest_notice": em_day(r.get("UPDATEDATE")),
            "objective": r.get("REPUROBJECTIVE") or "",
        })
    return out


def map_pledge(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        code = str(r.get("SECURITY_CODE") or "")
        if not code:
            continue
        total = em_num(r.get("REPURCHASE_BALANCE"))
        free = em_num(r.get("REPURCHASE_UNLIMITED_BALANCE"))
        locked = em_num(r.get("REPURCHASE_LIMITED_BALANCE"))
        out.append({
            "date": em_day(r.get("TRADE_DATE")),
            "code": code,
            "name": r.get("SECURITY_NAME_ABBR") or "",
            "pledge_ratio_pct": em_num(r.get("PLEDGE_RATIO")),
            "pledged_shares_10k": total,
            "pledged_mktcap_10k": em_num(r.get("PLEDGE_MARKET_CAP")),
            "pledge_count": em_num(r.get("PLEDGE_DEAL_NUM")),
            "unrestricted_pledged_10k": free,
            "restricted_pledged_10k": locked,
        })
    return out


def map_survey(rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        code = str(r.get("SECURITY_CODE") or "")
        if not code:
            continue
        out.append({
            "code": code,
            "name": r.get("SECURITY_NAME_ABBR") or "",
            "notice_date": em_day(r.get("NOTICE_DATE")),
            "survey_date": em_day(r.get("RECEIVE_START_DATE")),
            "org_count": em_num(r.get("SUM")),
            "survey_way": r.get("RECEIVE_WAY_EXPLAIN") or "",
            "place": r.get("RECEIVE_PLACE") or "",
            "receptionist": r.get("RECEPTIONIST") or "",
        })
    return out


def bond_status(row: dict, today: str) -> str:
    listing = em_day(row.get("LISTING_DATE"))
    delist = em_day(row.get("DELIST_DATE"))
    market = str(row.get("TRADE_MARKET") or "")
    if (delist and delist <= today) or market == "STAS00":
        return "delisted"
    if market not in ("CNSESH", "CNSESZ"):
        return "unknown"
    if listing and listing <= today:
        return "listed"
    if listing or row.get("PUBLIC_START_DATE"):
        return "upcoming"
    return "unknown"


def map_bonds(rows: list[dict], today: str | None = None) -> list[dict]:
    day = today or today_beijing()
    out = []
    for r in rows:
        code = str(r.get("SECURITY_CODE") or "")
        if not code:
            continue
        out.append({
            "code": code,
            "name": r.get("SECURITY_NAME_ABBR") or "",
            "status": bond_status(r, day),
            "stock_code": r.get("CONVERT_STOCK_CODE") or "",
            "stock_name": r.get("SECURITY_SHORT_NAME") or "",
            "rating": r.get("RATING") or "",
            "listing_date": em_day(r.get("LISTING_DATE")),
            "expire_date": em_day(r.get("EXPIRE_DATE")),
            "convert_price": em_num(r.get("TRANSFER_PRICE")),
            "bond_price": em_num(r.get("CURRENT_BOND_PRICE")),
            "stock_price": em_num(r.get("CONVERT_STOCK_PRICE")),
            "convert_value": em_num(r.get("TRANSFER_VALUE")),
            "premium_pct": em_num(r.get("TRANSFER_PREMIUM_RATIO")),
        })
    return out


def _appoint_day(row: dict) -> str:
    for key in ("THIRD_CHANGE_DATE", "SECOND_CHANGE_DATE", "FIRST_CHANGE_DATE", "FIRST_APPOINT_DATE"):
        day = em_day(row.get(key))
        if day:
            return day
    return ""


def map_appointments(rows: list[dict], today: str) -> list[dict]:
    """Future disclosure appointments. Already published rows are dropped."""
    out = []
    for r in rows:
        code = str(r.get("SECURITY_CODE") or "")
        when = _appoint_day(r)
        actual = em_day(r.get("ACTUAL_DATE"))
        if not code or not when or when < today:
            continue
        if actual and actual <= today:
            continue
        out.append({
            "date": when,
            "code": code,
            "name": r.get("SECURITY_NAME_ABBR") or "",
            "kind": "earnings",
            "text": str(r.get("REPORT_TYPE_NAME") or r.get("REPORT_TYPE") or "财报预约"),
            "report_date": em_day(r.get("REPORT_DATE")),
        })
    return out


def share_buyback(code: str, limit: int = 12) -> list[dict]:
    digits = astock.norm_ticker(code, stock_only=True)
    rows = astock.eastmoney_datacenter(
        "RPTA_WEB_GETHGLIST_NEW",
        filter_str=f'(DIM_SCODE="{digits}")',
        page_size=limit,
        sort_columns="UPD",
        sort_types="-1",
    )
    return map_buyback(rows)


def equity_pledge(code: str, limit: int = 8) -> dict[str, Any]:
    digits = astock.norm_ticker(code, stock_only=True)
    if astock.get_prefix(digits) == "bj":
        return {"rows": [], "note": "北交所不在中国结算质押统计里"}
    rows = astock.eastmoney_datacenter(
        "RPT_CSDC_LIST",
        filter_str=f'(SECURITY_CODE="{digits}")',
        page_size=limit,
        sort_columns="TRADE_DATE",
        sort_types="-1",
    )
    return {"rows": map_pledge(rows), "note": ""}


def institution_survey(code: str, limit: int = 12) -> list[dict]:
    digits = astock.norm_ticker(code, stock_only=True)
    rows = astock.eastmoney_datacenter(
        "RPT_ORG_SURVEYNEW",
        filter_str=f'(SECURITY_CODE="{digits}")(IS_SOURCE="1")(NUMBERNEW="1")',
        page_size=limit,
        sort_columns="NOTICE_DATE",
        sort_types="-1",
    )
    return map_survey(rows)


def convertible_bonds(code: str) -> list[dict]:
    digits = astock.norm_ticker(code, stock_only=True)
    rows = astock.eastmoney_datacenter(
        "RPT_BOND_CB_LIST",
        filter_str=f'(CONVERT_STOCK_CODE="{digits}")',
        page_size=20,
        sort_columns="PUBLIC_START_DATE",
        sort_types="-1",
        extra={"quoteColumns": _CB_QUOTES, "quoteType": "0"},
    )
    return map_bonds(rows)


def earnings_appointments(code: str, today: str | None = None) -> list[dict]:
    digits = astock.norm_ticker(code, stock_only=True)
    day = today or today_beijing()
    rows = astock.eastmoney_datacenter(
        "RPT_PUBLIC_BS_APPOIN",
        filter_str=f'(SECURITY_CODE="{digits}")',
        page_size=8,
        sort_columns="FIRST_APPOINT_DATE",
        sort_types="-1",
    )
    return map_appointments(rows, day)


def stock_events(code: str) -> dict[str, Any]:
    """Four blocks for the stock page. One source failing leaves that block empty."""
    digits = astock.norm_ticker(code, stock_only=True)
    out: dict[str, Any] = {"code": digits, "buyback": [], "pledge": {"rows": [], "note": ""}, "survey": [], "bonds": []}
    for key, fn in (
        ("buyback", share_buyback),
        ("pledge", equity_pledge),
        ("survey", institution_survey),
        ("bonds", convertible_bonds),
    ):
        try:
            out[key] = fn(digits)
        except Exception as e:
            if key == "pledge":
                out[key] = {"rows": [], "note": str(e)[:160]}
            else:
                out[key] = []
                out[f"{key}_error"] = str(e)[:160]
    return out


def _lockup_items(code: str, today: str) -> list[dict]:
    data = astock.lockup_expiry(code)
    items = []
    for row in (data or {}).get("upcoming") or []:
        day = em_day(row.get("date"))
        if not day or day < today:
            continue
        ratio = em_num(row.get("ratio"))
        text = str(row.get("type") or "限售解禁")
        if ratio is not None:
            text = f"{text} {ratio:g}%"
        items.append({"date": day, "code": code, "name": "", "kind": "lockup", "text": text})
    return items


def _exdiv_items(code: str, today: str) -> list[dict]:
    items = []
    for row in astock.dividend_history(code, page_size=8):
        day = em_day(row.get("date"))
        if not day or day < today:
            continue
        bonus = em_num(row.get("bonus_rmb"))
        text = "除权"
        if bonus is not None and bonus != 0:
            text = f"除权 每股派息 {bonus:g}"
        plan = str(row.get("plan") or "")
        if plan:
            text = f"{text} {plan}"
        items.append({"date": day, "code": code, "name": "", "kind": "exdiv", "text": text})
    return items


def watch_calendar(codes: list[str], today: str | None = None) -> dict[str, Any]:
    """Upcoming earnings appointments, lockups, and ex-dividend dates for watchlist codes."""
    day = today or today_beijing()
    items: list[dict] = []
    errors: list[str] = []
    seen: set[str] = set()
    clean: list[str] = []
    for raw in codes:
        try:
            digits = astock.norm_ticker(str(raw), stock_only=True)
        except ValueError:
            continue
        if digits in seen:
            continue
        seen.add(digits)
        clean.append(digits)
        try:
            items.extend(earnings_appointments(digits, day))
        except Exception as e:
            errors.append(f"{digits} earnings: {e}"[:120])
        try:
            items.extend(_lockup_items(digits, day))
        except Exception as e:
            errors.append(f"{digits} lockup: {e}"[:120])
        try:
            items.extend(_exdiv_items(digits, day))
        except Exception as e:
            errors.append(f"{digits} exdiv: {e}"[:120])
    items.sort(key=lambda r: (r["date"], r["code"], r["kind"]))
    return {"items": items, "codes": clean, "today": day, "errors": errors[:8]}
