"""审计修复回归测（2026-07-05，全部离线）：
鉴权中间件 / 估值脏数据防护 / 涨停池脏数值 /
空结果不缓存 / akshare 缺失降级 / 无 index 工具调用归位 / CLI 流式超时。
"""
import pytest
from fastapi.testclient import TestClient

import app as app_module
import astock
import chat
import cli_runtime
import market

client = TestClient(app_module.app)


# ── VR_API_KEY 鉴权中间件 ───────────────────────────────────────────

def test_api_key_auth(monkeypatch):
    monkeypatch.setattr(app_module, "_API_KEY", "sekret")
    assert client.get("/api/health").status_code == 200  # health 豁免
    assert client.get("/api/quote?codes=abc").status_code == 401  # 缺头
    assert client.get("/api/quote?codes=abc", headers={"Authorization": "Bearer wrong"}).status_code == 401
    # 正确 key → 通过鉴权、走到参数校验层（400 而非 401，不联网）
    assert client.get("/api/quote?codes=abc", headers={"Authorization": "Bearer sekret"}).status_code == 400


# ── full_valuation：一致预期缺「均值」/ '-' 占位不再 502 ─────────────

_QUOTE = {"600519": {"name": "贵州茅台", "price": 100.0, "mcap_yi": 1000, "pe_ttm": 20.0, "pb": 5.0}}


def test_full_valuation_dirty_forecast(monkeypatch):
    monkeypatch.setattr(astock, "tencent_quote", lambda codes: _QUOTE)
    monkeypatch.setattr(astock, "profit_forecast", lambda code: [
        {"年度": "2026", "预测机构数": "-"},  # 缺「均值」+ 脏机构数
        {"年度": "2027", "均值": "-"},        # '-' 占位
    ])
    out = astock.full_valuation("600519")
    assert out["eps_26e"] is None
    assert out["eps_27e"] is None
    assert out["pe_26e"] is None


def test_full_valuation_string_numbers(monkeypatch):
    monkeypatch.setattr(astock, "tencent_quote", lambda codes: _QUOTE)
    monkeypatch.setattr(astock, "profit_forecast", lambda code: [
        {"年度": "2026年", "均值": "2.0", "预测机构数": "12"},
        {"年度": "2027年", "均值": 2.4},
    ])
    out = astock.full_valuation("600519")
    assert out["eps_26e"] == 2.0
    assert out["analyst_count"] == 12
    assert out["pe_26e"] == 50.0


# ── 短线情绪：涨停池脏数值（'-' 占位）不再让排序崩溃 ────────────────

def test_emotion_dirty_amount(monkeypatch):
    pools = {
        "getTopicZTPool": [
            {"c": "600001", "n": "甲", "lbc": 3, "p": 10000, "zdp": 10.0, "amount": "-", "ltsz": None, "hybk": "X"},
            {"c": "600002", "n": "乙", "lbc": 2, "p": "-", "zdp": None, "amount": 5e8, "ltsz": 1e9, "hybk": "Y"},
        ],
        "getTopicZBPool": [],
        "getTopicDTPool": [
            {"c": "600003", "n": "丙", "days": 2, "p": 8000, "zdp": -10.0, "amount": 1e8, "ltsz": 1e9, "hybk": "Z"},
        ],
        "getYesterdayZTPool": [{}],
    }
    monkeypatch.setattr(astock, "em_zt_topic_pool", lambda ep, d, sort="": pools.get(ep, []))
    monkeypatch.setattr(astock, "tencent_quote", lambda _codes: {})
    out = market._emotion()
    stocks = out["lianban_stocks"]
    assert [s["code"] for s in stocks] == ["600001", "600002"]  # 排序没崩、按连板数降序
    assert [s["code"] for s in out["zt_stocks"]] == ["600001", "600002"]
    assert [s["code"] for s in out["dt_stocks"]] == ["600003"]
    assert out["dt_stocks"][0]["boards"] == 2
    assert {t["boards"] for t in out["ladder"]} == {2, 3}
    assert {t["boards"] for t in out["dt_ladder"]} == {2}
    assert stocks[0]["amount"] is None    # '-' 归一为 None
    assert stocks[1]["price"] == 0.0      # p='-' 归一后按 0 展示
    assert stocks[1]["amount"] == 5e8
    assert "breadth" not in out


# ── akshare 未安装：market 降级返回空，不挡服务 ─────────────────────

def test_market_degrades_without_akshare(monkeypatch):
    def boom():
        raise astock.DependencyMissing("akshare 未安装")

    monkeypatch.setattr(astock, "_akshare", boom)
    assert market._sentiment() == {}
    assert market._sectors() == []


# ── 流式工具调用：非标网关不带 index 时按 id 归位、不串参数 ──────────

def test_stream_tool_calls_without_index(monkeypatch):
    deltas_rounds = [
        [  # 第一轮：增量全部不带 index —— 续块无 id、新调用带新 id
            {"tool_calls": [{"id": "call_a", "function": {"name": "query_quote", "arguments": '{"codes":'}}]},
            {"tool_calls": [{"function": {"arguments": '["600519"]}'}}]},
            {"tool_calls": [{"id": "call_b", "function": {"name": "query_news", "arguments": '{"code":"600519"}'}}]},
        ],
        [{"content": "答案"}],  # 第二轮：纯文本收尾
    ]
    state = {"round": 0}
    monkeypatch.setattr(chat, "_call_llm_stream", lambda cfg, messages, use_tools: None)

    def fake_iter(_resp):
        i = state["round"]
        state["round"] += 1
        yield from deltas_rounds[i]

    monkeypatch.setattr(chat, "_iter_sse_deltas", fake_iter)
    executed = []
    monkeypatch.setattr(chat, "_exec_tool", lambda name, args: (executed.append((name, args)), {"ok": 1})[1])

    events = list(chat.run_chat_stream(
        {"baseURL": "http://x", "apiKey": "k", "model": "m"},
        [{"role": "user", "content": "q"}],
    ))
    assert ("query_quote", {"codes": ["600519"]}) in executed  # 参数没被串坏
    assert ("query_news", {"code": "600519"}) in executed      # 两个调用各归各槽
    assert events[-1]["type"] == "done"


def test_redact_secrets_strips_key_and_bearer():
    raw = "model HTTP 401: Bearer sk-abcdefghijklmnop leaked"
    out = chat._redact_secrets(raw, "sk-abcdefghijklmnop")
    assert "sk-abcdefghijklmnop" not in out
    assert "Bearer" not in out or "***" in out


def test_parse_tool_args_rejects_bad_json():
    args, err = chat._parse_tool_args("{not json")
    assert args is None
    assert err["error"] == "invalid_arguments"
    args, err = chat._parse_tool_args("[1, 2]")
    assert args is None
    assert err["error"] == "invalid_arguments"
    args, err = chat._parse_tool_args('{"codes": ["600519"]}')
    assert args == {"codes": ["600519"]}
    assert err is None


def test_invoke_tool_bad_json_does_not_exec(monkeypatch):
    called = []
    monkeypatch.setattr(chat, "_exec_tool", lambda n, a: called.append((n, a)) or {"ok": 1})
    result, item = chat._invoke_tool("query_quote", "{not json")
    assert result["error"] == "invalid_arguments"
    assert item["error"] == "invalid_arguments"
    assert called == []


def test_tool_result_text_keeps_valid_json():
    import json

    big = {"rows": ["x" * 80] * 120}
    text = chat._tool_result_text(big)
    obj = json.loads(text)
    assert obj["truncated"] is True
    assert obj["total_chars"] > chat._TOOL_RESULT_CAP
    assert isinstance(obj["preview"], str)


def test_call_llm_strips_response_format_when_tools(monkeypatch):
    seen = {}

    class R:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "hi"}}]}

    def fake_post(url, headers=None, json=None, timeout=None, stream=False):
        seen["json"] = json
        return R()

    monkeypatch.setattr(chat.requests, "post", fake_post)
    chat._call_llm(
        {"baseURL": "https://api.example.com/v1", "apiKey": "sk-SECRETKEY99", "model": "m"},
        [{"role": "user", "content": "hi"}],
        use_tools=True,
        response_format={"type": "json_object"},
    )
    assert "tools" in seen["json"]
    assert "response_format" not in seen["json"]


def test_call_llm_redacts_http_error(monkeypatch):
    class R:
        status_code = 401
        text = "invalid api key sk-SECRETKEY99"

    monkeypatch.setattr(chat.requests, "post", lambda *a, **k: R())
    try:
        chat._call_llm(
            {"baseURL": "https://api.example.com/v1", "apiKey": "sk-SECRETKEY99", "model": "m"},
            [{"role": "user", "content": "hi"}],
            use_tools=False,
        )
    except RuntimeError as e:
        assert "sk-SECRETKEY99" not in str(e)
    else:
        raise AssertionError("expected HTTP error")


def test_run_probe_no_tools(monkeypatch):
    seen = {}

    class R:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "pong"}}]}

    def fake_post(url, headers=None, json=None, timeout=None, stream=False):
        seen["json"] = json
        return R()

    monkeypatch.setattr(chat.requests, "post", fake_post)
    out = chat.run_probe({"baseURL": "https://api.example.com/v1", "apiKey": "k", "model": "m"})
    assert out["ok"] is True
    assert out["reply"] == "pong"
    assert "tools" not in seen["json"]
    assert seen["json"]["messages"][0]["content"] == chat.PROBE_SYSTEM


# ── CLI 流式：子进程挂起时超时真正生效（不再无限期阻塞） ────────────

def test_chat_url_does_not_double_completions():
    full = "https://api.example.com/v1/chat/completions"
    assert chat._chat_completions_url({"baseURL": full}) == full
    assert chat._chat_completions_url({"baseURL": full + "/"}) == full
    mixed = "https://api.example.com/V1/Chat/Completions"
    assert chat._chat_completions_url({"baseURL": mixed}) == mixed
    assert chat._chat_completions_url({"baseURL": "https://api.example.com"}) == (
        "https://api.example.com/v1/chat/completions"
    )
    assert chat._chat_completions_url({"baseURL": "https://api.example.com/v1"}) == (
        "https://api.example.com/v1/chat/completions"
    )
    assert chat._chat_completions_url({"baseURL": "https://open.bigmodel.cn/api/paas/v4"}) == (
        "https://open.bigmodel.cn/api/paas/v4/chat/completions"
    )


def test_call_llm_posts_full_endpoint_once(monkeypatch):
    seen = {}

    class R:
        status_code = 200
        text = ""

        def json(self):
            return {"choices": [{"message": {"content": "hi"}}]}

    def fake_post(url, headers=None, json=None, timeout=None, stream=False):
        seen["url"] = url
        return R()

    monkeypatch.setattr(chat.requests, "post", fake_post)
    chat._call_llm(
        {"baseURL": "https://api.example.com/v1/chat/completions/", "apiKey": "k", "model": "m"},
        [{"role": "user", "content": "hi"}],
        use_tools=False,
    )
    assert seen["url"] == "https://api.example.com/v1/chat/completions"


def test_http_404_names_base_url_and_model():
    err = chat._http_error({"apiKey": "sk-SECRETKEY99", "model": "missing"}, 404, "model not found sk-SECRETKEY99")
    msg = str(err)
    assert "404" in msg
    assert "Base URL" in msg
    assert "模型名" in msg
    assert "sk-SECRETKEY99" not in msg


def test_cli_hides_console_on_windows(monkeypatch):
    import os

    seen = {}

    class Proc:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(*args, **kwargs):
        seen["kwargs"] = kwargs
        return Proc()

    monkeypatch.setattr(cli_runtime, "detect_cli", lambda kind: "claude")
    monkeypatch.setattr(cli_runtime.subprocess, "run", fake_run)
    assert cli_runtime.run_cli("claude", "sys", "user") == "ok"
    kw = seen["kwargs"]
    if os.name == "nt":
        assert kw["creationflags"] & cli_runtime.subprocess.CREATE_NO_WINDOW
        assert kw["startupinfo"].wShowWindow == cli_runtime.subprocess.SW_HIDE
    else:
        assert "creationflags" not in kw
        assert "startupinfo" not in kw


def test_run_cli_stream_timeout(monkeypatch):
    import sys

    monkeypatch.setattr(cli_runtime, "_CLI_TIMEOUT_S", 1)
    monkeypatch.setitem(cli_runtime._CLI_DEFS, "fake", {
        # Use current interpreter so Windows (no python3 on PATH) still runs.
        "bins": [sys.executable],
        "delivery": "stdin",
        "build_args": lambda _: ["-c", "import time\nprint('x', flush=True)\ntime.sleep(30)"],
        "env": {},
    })
    chunks = []
    with pytest.raises(RuntimeError, match="超时"):
        for line in cli_runtime.run_cli_stream("fake", "s", "u"):
            chunks.append(line)
    assert chunks and chunks[0].strip() == "x"  # 挂起前的输出已正常流出
