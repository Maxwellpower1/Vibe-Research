"""Stock events and watch calendar mappers. No network."""
import stock_events as se


def test_missing_numbers_stay_none():
    rows = se.map_buyback([{
        "DIM_SCODE": "600519",
        "SECURITYSHORTNAME": "贵州茅台",
        "REPURPROGRESS": "004",
        "REPURAMOUNTLIMIT": "-",
        "REPURNUM": None,
    }])
    assert rows[0]["progress"] == "实施中"
    assert rows[0]["amount_upper"] is None
    assert rows[0]["done_shares"] is None


def test_pledge_keeps_ratio():
    rows = se.map_pledge([{
        "SECURITY_CODE": "000001",
        "TRADE_DATE": "2026-12-11 00:00:00",
        "PLEDGE_RATIO": "12.5",
        "REPURCHASE_BALANCE": "",
    }])
    assert rows[0]["date"] == "2026-12-11"
    assert rows[0]["pledge_ratio_pct"] == 12.5
    assert rows[0]["pledged_shares_10k"] is None


def test_appointments_drop_past_and_published():
    today = "2026-12-14"
    rows = se.map_appointments([
        {"SECURITY_CODE": "600519", "FIRST_APPOINT_DATE": "2026-12-20", "REPORT_TYPE_NAME": "三季报"},
        {"SECURITY_CODE": "600519", "FIRST_APPOINT_DATE": "2026-12-01", "ACTUAL_DATE": "2026-12-02"},
        {"SECURITY_CODE": "000001", "THIRD_CHANGE_DATE": "2026-11-01"},
    ], today)
    assert len(rows) == 1
    assert rows[0]["date"] == "2026-12-20"
    assert rows[0]["kind"] == "earnings"
    assert rows[0]["text"] == "三季报"


def test_bond_status():
    assert se.bond_status({"TRADE_MARKET": "CNSESH", "LISTING_DATE": "2020-01-01"}, "2026-12-14") == "listed"
    assert se.bond_status({"TRADE_MARKET": "STAS00"}, "2026-12-14") == "delisted"
    assert se.bond_status({"TRADE_MARKET": "CNSESZ", "LISTING_DATE": "2027-01-01"}, "2026-12-14") == "upcoming"


def test_bj_pledge_note(monkeypatch):
    monkeypatch.setattr(se.astock, "norm_ticker", lambda code, stock_only=False: "920001")
    monkeypatch.setattr(se.astock, "get_prefix", lambda code: "bj")
    out = se.equity_pledge("920001")
    assert out["rows"] == []
    assert "北交所" in out["note"]


def test_watch_calendar_sorts(monkeypatch):
    monkeypatch.setattr(se.astock, "norm_ticker", lambda code, stock_only=False: code)
    monkeypatch.setattr(se, "earnings_appointments", lambda code, today: [
        {"date": "2026-12-20", "code": code, "name": "甲", "kind": "earnings", "text": "年报"},
    ] if code == "600519" else [])
    monkeypatch.setattr(se, "_lockup_items", lambda code, today: [
        {"date": "2026-12-18", "code": code, "name": "", "kind": "lockup", "text": "首发"},
    ] if code == "000001" else [])
    monkeypatch.setattr(se, "_exdiv_items", lambda code, today: [])
    out = se.watch_calendar(["000001", "600519", "000001"], today="2026-12-14")
    assert [r["date"] for r in out["items"]] == ["2026-12-18", "2026-12-20"]
    assert out["codes"] == ["000001", "600519"]
