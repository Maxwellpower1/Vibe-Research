"""event_notice: public timeline only, one cache family, not review warmup."""
from __future__ import annotations

import inspect

import event_notice
import review_jobs
from routers import event_routes

SAMPLE = {
    "items": [
        {
            "notice_id": "a1",
            "exchange": "DCE",
            "title": "关于调整铁矿石期货合约涨跌停板幅度和交易保证金水平的通知",
            "summary": "涨跌停 9% 调 6%, 保证金 11% 调 8%",
            "impact_level": "HIGH",
            "notice_types": ["MARGIN_CHANGE", "PRICE_LIMIT_CHANGE"],
            "published_at": "2026-09-08T16:00:00Z",
            "canonical_url": "http://www.dce.com.cn/example",
        },
        {
            "notice_id": "a1",
            "exchange": "DCE",
            "title": "dup",
            "canonical_url": "http://www.dce.com.cn/dup",
        },
        {
            "notice_id": "b2",
            "exchange": "shfe",
            "title": "关于交易系统测试的通知",
            "impact_level": "low",
            "notice_types": ["GENERAL"],
            "published_at": "2026-09-08T16:00:00Z",
            "canonical_url": "https://www.shfe.com.cn/example",
        },
        {"notice_id": "x", "title": ""},
    ],
    "next_cursor": "c",
    "limit": 20,
}


def test_parse_notices_keeps_public_fields():
    rows = event_notice.parse_notices(SAMPLE)
    assert [r["id"] for r in rows] == ["a1", "b2"]
    assert rows[0]["exchange"] == "DCE"
    assert rows[0]["impact"] == "HIGH"
    assert rows[0]["published"] == "2026-09-09"
    assert rows[0]["types"] == ["MARGIN_CHANGE", "PRICE_LIMIT_CHANGE"]
    assert rows[1]["exchange"] == "SHFE"
    assert rows[1]["impact"] == "LOW"


def test_notices_inject_fetch():
    out = event_notice.notices(fetch=lambda: SAMPLE)
    assert event_notice.notices_ok(out)
    assert out["count"] == 2
    assert out["src"] == event_notice.SRC
    assert out["items"][0]["title"].startswith("关于调整铁矿石")


def test_http_key_not_in_review_jobs():
    route = inspect.getsource(event_routes.event_notices)
    assert '"event_notice"' in route and '"list"' in route and '"ths"' in route and "300" in route
    assert "event_notice.notices" in route
    assert "lives_feed.ths_notices" in route
    assert "product=" not in route and "exchange=" not in route
    warm = inspect.getsource(review_jobs.warm_dc_jobs)
    live = inspect.getsource(review_jobs.live_jobs)
    assert "event_notice" not in warm
    assert "event_notice" not in live
    getter = inspect.getsource(event_notice._get)
    assert "limit" in getter
    assert "product" not in getter
    assert "exchange" not in getter
