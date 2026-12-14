"""Official Tonghuashun REST is a keyed fallback, not a second quote poll."""
from __future__ import annotations

from pathlib import Path

import pytest

import astock
import cockpit_live as cl
import hithink
from hithink import HithinkError


def test_thscode_uses_project_prefix():
    assert hithink.thscode("600519") == "600519.SH"
    assert hithink.thscode("000001") == "000001.SZ"
    assert hithink.thscode("000001.SH") == "000001.SH"
    assert hithink.thscode("920001") == "920001.BJ"
    assert hithink.thscode("usAAPL") is None
    assert hithink.thscode("hk00700") is None


def test_no_key_does_not_fetch(monkeypatch):
    monkeypatch.delenv("HITHINK_FINANCE_API_KEY", raising=False)

    def fetch(*_a, **_k):
        raise AssertionError("request without a key")

    assert hithink.quotes_for_hub(["600519"], fetch=fetch) == {}
    assert hithink.daily_bars("600519", fetch=fetch) == {}


def test_snapshot_keeps_missing_volume_and_drops_empty_price(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")

    def fetch(path, params, headers):
        assert path == "/api/a-share/prices/snapshot"
        assert params["thscodes"] == "600519.SH,000001.SZ"
        assert headers["X-api-key"] == "secret-key"
        return 200, {
            "code": 0,
            "message": "success",
            "data": {
                "timestamp": 1784275991000,
                "item": [
                    {"thscode": "600519.SH", "ticker": "600519", "last_price": None, "volume": 1},
                    {
                        "thscode": "000001.SZ",
                        "ticker": "000001",
                        "last_price": 11.2,
                        "prev_price": 11.0,
                        "price_change": 0.2,
                        "price_change_ratio_pct": 1.82,
                        "volume": None,
                        "turnover": None,
                    },
                ],
            },
        }

    out = hithink.quotes_for_hub(["sh600519", "sz000001"], fetch=fetch)
    assert "sh600519" not in out
    row = out["sz000001"]
    assert row["price"] == 11.2
    assert row["volume"] is None
    assert row["amount"] is None
    assert row["time"] == "2026-07-17 16:13"


def test_rate_limit_retries_then_succeeds(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")
    calls = {"n": 0}
    slept = []

    def fetch(_path, _params, _headers):
        calls["n"] += 1
        if calls["n"] < 3:
            return 200, {"code": 4001, "message": "rate", "request_id": "r1"}
        return 200, {"code": 0, "message": "ok", "data": {"timestamp": None, "item": []}}

    data = hithink.get("/api/a-share/prices/snapshot", {"thscodes": "600519.SH"}, fetch=fetch, sleep=slept.append)
    assert data == {"timestamp": None, "item": []}
    assert calls["n"] == 3
    assert slept == [0.4, 0.8]


def test_http_429_retries(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")
    calls = {"n": 0}

    def fetch(_path, _params, _headers):
        calls["n"] += 1
        if calls["n"] == 1:
            return 429, {}
        return 200, {"code": 0, "data": {"ok": True}}

    assert hithink.get("/api/a-share/prices/snapshot", fetch=fetch, sleep=lambda _s: None) == {"ok": True}
    assert calls["n"] == 2


def test_auth_error_does_not_retry_or_leak_key(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")
    calls = {"n": 0}

    def fetch(_path, _params, _headers):
        calls["n"] += 1
        return 200, {"code": 2003, "message": "bad secret-key", "request_id": "rid"}

    with pytest.raises(HithinkError) as caught:
        hithink.get("/api/a-share/prices/snapshot", fetch=fetch, sleep=lambda _s: (_ for _ in ()).throw(AssertionError("slept")))
    assert caught.value.code == 2003
    assert "secret-key" not in str(caught.value)
    assert calls["n"] == 1


def test_daily_bars_forward_adjusted(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")

    def fetch(path, params, headers):
        assert path == "/api/a-share/prices/historical"
        assert params["adjust"] == "forward"
        assert params["thscode"] == "600519.SH"
        assert headers["X-api-key"] == "secret-key"
        return 200, {
            "code": 0,
            "data": {
                "item": [
                    {"date_ms": 1716134400000, "open_price": 1, "high_price": 2, "low_price": 0.5, "close_price": 1.5, "volume": None, "turnover": 9},
                    {"date_ms": 1716220800000, "open_price": 1.5, "high_price": 2, "low_price": 1, "close_price": None, "volume": 3},
                ],
            },
        }

    out = hithink.daily_bars("600519", 30, fetch=fetch)
    assert out["source"] == "hithink"
    assert out["adjust"] == "qfq"
    assert out["symbol"] == "sh600519"
    assert len(out["bars"]) == 1
    assert out["bars"][0]["volume"] is None
    assert out["bars"][0]["close"] == 1.5


def test_quotes_map_fills_hithink_only_after_miss(monkeypatch):
    monkeypatch.setattr(cl, "_tencent_quotes", lambda _codes: {})
    monkeypatch.setattr(cl.tdx_quote, "quotes_for_hub", lambda _c: {})
    seen = []

    def fill(codes, **_k):
        seen.append(list(codes))
        return {
            "sh600519": {
                "symbol": "sh600519",
                "price": 1277.8,
                "prev": 1256.0,
                "change": 21.8,
                "pct": 1.74,
                "volume": 100,
                "amount": 3937375200.0,
                "time": "2026-12-14 15:00",
            },
        }

    monkeypatch.setattr(hithink, "quotes_for_hub", fill)
    out = cl.quotes_map(["600519", "usIXIC"])
    assert out["600519"]["price"] == 1277.8
    assert out["sh600519"]["price"] == 1277.8
    assert out["600519"]["amount"] == 3937375200.0
    assert "usIXIC" not in out
    assert seen == [["sh600519", "usIXIC"]]


def test_quotes_map_does_not_call_hithink_when_tencent_hits(monkeypatch):
    monkeypatch.setattr(cl, "_tencent_quotes", lambda _codes: {
        "sh600519": {
            "symbol": "sh600519", "name": "贵州茅台", "price": 1400.0,
            "pct": 1.0, "change": 14.0, "prev": 1386.0, "amount": 1.0, "turnover": 0.2,
        },
    })

    def fill(_codes, **_k):
        raise AssertionError("hithink called")

    monkeypatch.setattr(hithink, "quotes_for_hub", fill)
    out = cl.quotes_map(["600519"])
    assert out["600519"]["price"] == 1400.0


def test_light_kline_uses_hithink_after_tencent_and_baostock(monkeypatch):
    monkeypatch.setattr(astock, "_tencent_daily", lambda *_a, **_k: None)
    import ext_feeds
    monkeypatch.setattr(ext_feeds, "baostock_kline", lambda *_a, **_k: {"bars": []})
    monkeypatch.setattr(hithink, "daily_bars", lambda code, n, **_k: {
        "code": "600519",
        "symbol": "sh600519",
        "name": "600519",
        "resolution": "1D",
        "adjust": "qfq",
        "source": "hithink",
        "prev_close": 1.0,
        "bars": [{"datetime": "2026-12-12", "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 3}],
    })
    out = astock.light_kline("600519", "1D", 30)
    assert out["source"] == "hithink"
    assert out["bars"][0]["close"] == 1.5


def test_not_on_warmup_list():
    text = Path(__file__).resolve().parents[1].joinpath("review_jobs.py").read_text(encoding="utf-8")
    assert "hithink" not in text
    assert "ipo_cal" not in text


def test_ipo_calendar_keeps_nulls_and_skips_empty(monkeypatch):
    monkeypatch.setenv("HITHINK_FINANCE_API_KEY", "secret-key")
    calls = []

    def fetch(_path, params, _headers):
        calls.append((params["market"], params["status"]))
        if params == {"market": "sh_sz", "status": "upcoming"}:
            return 200, {"code": 0, "data": {"item": [{
                "thscode": "688815.SH",
                "ticker": "688815",
                "name": "羲禾科技",
                "subscription_code": "787815",
                "subscription_date": "2026-12-16",
                "listing_date": None,
                "issue_price": None,
            }]}}
        if params == {"market": "bj", "status": "awaiting_listing"}:
            return 200, {"code": 0, "data": {"item": [{
                "thscode": "920097.BJ",
                "ticker": "920097",
                "name": "泓毅股份",
                "subscription_code": "920097",
                "subscription_date": "2026-12-09",
                "listing_date": None,
                "issue_price": 13.49,
            }]}}
        return 200, {"code": 0, "data": {"item": []}}

    out = hithink.ipo_calendar(fetch=fetch)
    assert len(calls) == 6
    assert [row["name"] for row in out["items"]] == ["羲禾科技", "泓毅股份"]
    assert out["items"][0]["status"] == "待申购"
    assert out["items"][0]["issue_price"] is None
    assert out["items"][0]["listing_date"] is None
    assert out["items"][1]["market"] == "京"
    assert out["items"][1]["issue_price"] == 13.49


def test_ipo_calendar_without_key_does_not_fetch(monkeypatch):
    monkeypatch.delenv("HITHINK_FINANCE_API_KEY", raising=False)

    def fetch(*_a, **_k):
        raise AssertionError("fetched")

    with pytest.raises(HithinkError) as caught:
        hithink.ipo_calendar(fetch=fetch)
    assert caught.value.code == 2001
