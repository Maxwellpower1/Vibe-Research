"""GPU rental median from 500.farm (Vast.ai on-demand quotes).

One cache family gpu_rent. Not warmup, not quote hub.
Points are [unix seconds, USD per GPU-hour]. The median is across machine slices,
not a per-card exact median.
"""
from __future__ import annotations

import math
import time
import urllib.parse
from typing import Any, Callable

import requests

FARM_BASE = "https://500.farm/vastai/grafana.v2/api/datasources/proxy/uid/EdgV2xcnz/api/v1"
FARM_QUERY = 'quantile(0.5, vastai_v2_ondemand_price_median_dollars{gpu_name="%s", rented="no"})'
FARM_DAYS = 365
GPUS = ("B200", "H100 SXM", "A100 SXM4")
NOTE = "500.farm 对 Vast.ai 可租挂单按机型档位分组后的中位，美元/卡时，含平台费。不是逐张挂单的精确中位。"


def parse_range(gpu: str, body: Any) -> dict[str, Any]:
    result = ((body or {}).get("data") or {}).get("result") or []
    if not result:
        return {"gpu": gpu, "points": [], "latest": None, "unavailable": True}
    points: list[list[float | int]] = []
    for pair in result[0].get("values") or []:
        try:
            ts = int(pair[0])
            price = float(pair[1])
        except (IndexError, TypeError, ValueError):
            continue
        if not math.isfinite(price):
            continue
        points.append([ts, round(price, 2)])
    if not points:
        return {"gpu": gpu, "points": [], "latest": None, "error": "序列里没有可解析的价格"}
    return {"gpu": gpu, "points": points, "latest": points[-1][1], "n_points": len(points)}


def _fetch_gpu(gpu: str, now: int | None = None) -> Any:
    end = int(now or time.time())
    url = FARM_BASE + "/query_range?" + urllib.parse.urlencode({
        "query": FARM_QUERY % gpu,
        "start": end - FARM_DAYS * 86400,
        "end": end,
        "step": 86400,
    })
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
    r.raise_for_status()
    return r.json()


def gpu_rent(fetch: Callable[[str], Any] | None = None) -> dict[str, Any]:
    getter = fetch or _fetch_gpu
    series = []
    for gpu in GPUS:
        try:
            series.append(parse_range(gpu, getter(gpu)))
        except Exception as e:
            series.append({"gpu": gpu, "points": [], "latest": None, "error": f"{type(e).__name__}: {e}"[:160]})
    if not any(row.get("points") for row in series):
        detail = "; ".join(str(row.get("error") or row.get("gpu")) for row in series)
        raise RuntimeError(f"GPU 租金没有取到曲线: {detail}"[:300])
    return {"series": series, "unit": "USD/GPU-hour", "days": FARM_DAYS, "source": "500.farm", "note": NOTE}
