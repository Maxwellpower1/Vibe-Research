"""Baostock symbol map and A-share daily fallbacks. Research desk feeds are gone."""
from __future__ import annotations

import ext_feeds


def test_baostock_symbol():
    assert ext_feeds.baostock_symbol("600519") == "sh.600519"
    assert ext_feeds.baostock_symbol("600519.SH") == "sh.600519"
    assert ext_feeds.baostock_symbol("000001") == "sz.000001"
    assert ext_feeds.baostock_symbol("300750") == "sz.300750"
    assert ext_feeds.baostock_symbol("510300") == "sh.510300"
    assert ext_feeds.baostock_symbol("830001") is None


def test_us_kline_empty_when_sina_empty(monkeypatch):
    import gstock

    monkeypatch.setattr(gstock, "resolve_symbol", lambda q: {
        "code": "AAPL", "name": "Apple", "market": "NASDAQ",
    })
    monkeypatch.setattr(gstock, "_us_kline_sina", lambda *a, **k: [])
    assert gstock.us_stock_kline("AAPL") == {}


def test_daily_bars_shares_tencent_daily_with_light_kline(monkeypatch):
    import astock

    payload = {
        "data": {
            "sh600519": {
                "qfqday": [["2026-08-14", 1, 1.5, 2, 0.5, 8]],
                "day": [["2026-08-14", 10, 15, 20, 5, 8]],
                "qt": {"sh600519": ["", "贵州茅台"]},
            }
        }
    }
    monkeypatch.setattr(astock, "resolve_symbol", lambda _c: "sh600519")
    monkeypatch.setattr(astock, "_tencent_json", lambda _url: payload)
    qfq = astock.daily_bars("600519", 20, "qfq")
    raw = astock.daily_bars("600519", 20, "none")
    lk = astock.light_kline("600519", "1D", 20)
    assert qfq["bars"][0]["close"] == 1.5
    assert raw["bars"][0]["close"] == 15
    assert lk["bars"][0]["close"] == 1.5
    assert qfq["name"] == lk["name"] == "贵州茅台"


def test_light_kline_falls_back_to_baostock(monkeypatch):
    import astock

    monkeypatch.setattr(astock, "resolve_symbol", lambda c: "sh600519")
    monkeypatch.setattr(astock, "_tencent_json", lambda url: {"data": {}})
    monkeypatch.setattr(
        "ext_feeds.baostock_kline",
        lambda code, n: {
            "name": "贵州茅台",
            "adjust": "qfq",
            "bars": [{"date": "2026-08-14", "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 8}],
        },
    )
    out = astock.light_kline("600519", "1D", num=20)
    assert out["source"] == "baostock"
    assert out["bars"][0]["close"] == 1.5
