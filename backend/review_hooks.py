"""Closing-summary webhooks: Feishu, WeCom, DingTalk. HTTPS and known hosts only."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import requests

_HOSTS = {
    "feishu": {"open.feishu.cn", "open.larksuite.com"},
    "wecom": {"qyapi.weixin.qq.com"},
    "dingtalk": {"oapi.dingtalk.com"},
}
_PATH = {
    "feishu": "/bot/v2/hook/",
    "wecom": "/cgi-bin/webhook/send",
    "dingtalk": "/robot/send",
}
_MAX_CHARS = 1800


def check_hook(kind: str, url: str) -> str:
    text = (url or "").strip()
    if not text:
        return ""
    if kind not in _HOSTS:
        raise ValueError("未知的推送渠道")
    parsed = urlparse(text)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host not in _HOSTS[kind] or _PATH[kind] not in (parsed.path or ""):
        raise ValueError(f"{kind} webhook 必须是官方机器人地址")
    if parsed.username or parsed.password:
        raise ValueError("webhook 不能带账号密码")
    return text


def clip(text: str) -> str:
    body = (text or "").strip() or "(空)"
    if len(body) <= _MAX_CHARS:
        return body
    return body[:_MAX_CHARS] + "\n...(已截断)"


def payload(kind: str, text: str) -> dict[str, Any]:
    body = clip(text)
    if kind == "feishu":
        return {"msg_type": "text", "content": {"text": body}}
    if kind in ("wecom", "dingtalk"):
        return {"msgtype": "text", "text": {"content": body}}
    raise ValueError("未知的推送渠道")


def _ok(kind: str, data: Any) -> None:
    if not isinstance(data, dict):
        return
    if kind == "feishu":
        code = data.get("StatusCode", data.get("code", 0))
        if code not in (0, "0", None):
            raise RuntimeError(f"feishu {data.get('msg') or data.get('message') or code}")
        return
    code = data.get("errcode", 0)
    if code not in (0, "0", None):
        raise RuntimeError(f"{kind} {data.get('errmsg') or code}")


def post_text(kind: str, url: str, text: str, post=None) -> None:
    checked = check_hook(kind, url)
    send = post or requests.post
    resp = send(checked, json=payload(kind, text), timeout=15)
    status = getattr(resp, "status_code", 0)
    if status >= 300:
        raise RuntimeError(f"{kind} HTTP {status}")
    try:
        data = resp.json()
    except Exception:
        return
    _ok(kind, data)


def configured(pref: dict) -> list[tuple[str, str]]:
    out = []
    for kind in ("feishu", "wecom", "dingtalk"):
        url = str(pref.get(kind) or "").strip()
        if url:
            out.append((kind, url))
    return out
