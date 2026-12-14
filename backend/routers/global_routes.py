from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

import gstock
import gstock_deep
from api_common import _dc

router = APIRouter(tags=["global"])

@router.get("/api/global/stock")
def global_stock(
    symbol: str = Query(..., min_length=1, max_length=16),
    with_metrics: bool = Query(
        True, description="是否拉关键财务；观察列表可传 false 加速"
    ),
):
    """美股 / 港股个股聚合：行情 + 关键财务指标（东财域内源）。symbol 如 AAPL / BABA / 00700。"""
    try:
        data = gstock.us_hk_stock(symbol.strip(), with_metrics=with_metrics)
        if not data:
            raise HTTPException(404, f"未找到美股/港股代码「{symbol}」")
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"美港股查询异常：{e}") from e


@router.get("/api/global/us/kline")
def global_us_kline(
    symbol: str = Query(..., min_length=1, max_length=16),
    num: int = Query(180, ge=20, le=1000),
):
    """美股日 K（新浪）。symbol 如 AAPL / TSLA。缓存 5 分钟。"""
    sym = symbol.strip().upper()
    try:
        data = _dc(
            f"us_kline:{num}", sym, 300, lambda: gstock.us_stock_kline(sym, num=num)
        )
        if not data:
            raise HTTPException(404, f"未找到美股「{symbol}」的 K 线（仅美股 ticker）")
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"美股 K 线异常：{e}") from e


@router.get("/api/global/hk/cashflow")
def global_hk_cashflow(symbol: str = Query(..., min_length=1, max_length=16)):
    """港股现金流量表（东财域内源 RPT_HKSK_FN_CASHFLOW）：经营/投资/筹资/净增加，多期。symbol 如 00700。"""
    try:
        data = gstock.hk_cashflow(symbol.strip())
        if not data:
            raise HTTPException(
                404, f"未找到港股「{symbol}」的现金流数据（仅港股支持）"
            )
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"港股现金流查询异常：{e}") from e


@router.get("/api/global/stock/fundamentals")
def global_stock_fundamentals(symbol: str = Query(..., min_length=1, max_length=16)):
    """美/港股估值+分析师+机构持仓（Yahoo）。韩股无此层。"""
    try:
        data = _dc(
            "g_fundamentals",
            symbol.strip().upper(),
            900,
            lambda: gstock_deep.stock_fundamentals(symbol.strip()),
        )
        if not data:
            raise HTTPException(404, f"未找到「{symbol}」的基本面数据")
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"美港股基本面异常：{e}") from e


@router.get("/api/global/stock/statements")
def global_stock_statements(
    symbol: str = Query(..., min_length=1, max_length=16),
    statement: str = Query("income", description="income|balance|cashflow"),
    periods: int = Query(5, ge=2, le=12),
):
    """美/港股三表关键科目（东财，按报告期透视）。"""
    st = statement.strip().lower()
    if st not in ("income", "balance", "cashflow"):
        raise HTTPException(400, "statement 须为 income / balance / cashflow")
    try:
        data = _dc(
            f"g_stmt:{st}:{periods}",
            symbol.strip().upper(),
            1800,
            lambda: gstock_deep.financial_statements(symbol.strip(), st, periods),
        )
        if not data:
            raise HTTPException(404, f"未找到「{symbol}」的{st}报表")
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"美港股报表异常：{e}") from e


@router.get("/api/global/stock/sec-filings")
def global_stock_sec_filings(
    symbol: str = Query(..., min_length=1, max_length=16),
    limit: int = Query(40, ge=5, le=100),
):
    """美股个股 SEC 申报列表。需设置 VR_SEC_CONTACT。"""
    try:
        data = _dc(
            f"g_sec:{limit}",
            symbol.strip().upper(),
            1800,
            lambda: gstock_deep.sec_filings(symbol.strip(), limit=limit),
        )
        if not data:
            raise HTTPException(404, f"未找到美股「{symbol}」的 SEC 申报")
        return {"data": data}
    except HTTPException:
        raise
    except RuntimeError as e:
        raise HTTPException(503, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"SEC 申报异常：{e}") from e


@router.get("/api/global/stock/news")
def global_stock_news(
    symbol: str = Query(..., min_length=1, max_length=32, description="AAPL / 00700 / Tesla"),
    count: int = Query(10, ge=1, le=30),
):
    """美/港个股新闻（Yahoo Finance search，合规 C 级）。缓存 5 分钟。"""
    try:
        data = _dc(
            f"g_news:{count}",
            symbol.strip().upper(),
            300,
            lambda: gstock_deep.stock_news(symbol.strip(), count),
        )
        if not data or not data.get("items"):
            raise HTTPException(404, f"未找到「{symbol}」相关新闻")
        return {"data": data}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(502, f"个股新闻异常：{e}") from e


@router.get("/api/global/stock/options")
def global_stock_options(
    symbol: str = Query(..., min_length=1, max_length=16),
    unusual_top: int = Query(15, ge=5, le=40),
):
    """美股 CBOE 延时期权概览：P/C、加权 IV、0DTE/近月异动、ATM 切片。

    合规 C 级：仅供个人研究；商用须先取得 Cboe 授权。不返回全链（体量过大）。
    """
    try:
        data = _dc(
            f"g_opt:{unusual_top}",
            symbol.strip().upper(),
            300,
            lambda: gstock_deep.options_overview(symbol.strip(), unusual_top),
        )
        if not data:
            raise HTTPException(404, f"未找到美股「{symbol}」的期权数据（仅美股）")
        return {"data": data}
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except Exception as e:
        raise HTTPException(502, f"期权数据异常：{e}") from e
