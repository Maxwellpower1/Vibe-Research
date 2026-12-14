from fastapi import APIRouter, HTTPException

import ai_watch
import gpu_rent
from api_common import _dc

router = APIRouter(tags=["ai-watch"])


@router.get("/api/ai-watch/openrouter-usage")
def openrouter_usage():
    try:
        data = _dc("aiw_or", "all", 3600, ai_watch.handle_openrouter_usage)
        return {"data": data}
    except Exception as e:
        raise HTTPException(502, f"OpenRouter 用量异常: {e}") from e


@router.get("/api/ai-watch/spend-index")
def spend_index():
    try:
        data = _dc("aiw_ttsi", "all", 3600, ai_watch.handle_spend_index)
        return {"data": data}
    except Exception as e:
        raise HTTPException(502, f"TTSI 支出指数异常: {e}") from e


@router.get("/api/ai-watch/aa-models")
def aa_models():
    try:
        data = _dc("aiw_aa", "all", 86400, ai_watch.handle_aa_models)
        return {"data": data}
    except Exception as e:
        raise HTTPException(502, f"大模型价格表异常: {e}") from e


@router.get("/api/ai-watch/gpu-rent")
def gpu_rent_view():
    """B200 / H100 SXM / A100 SXM4 近一年租金中位. Key gpu_rent, 1h. Not warmup."""
    try:
        data = _dc("gpu_rent", "all", 3600, gpu_rent.gpu_rent, lambda d: isinstance(d, dict) and bool(d.get("series")))
        return {"data": data}
    except Exception as e:
        raise HTTPException(502, f"GPU 租金异常: {e}") from e


@router.get("/api/ai-watch/ai-infra")
def ai_infra():
    try:
        data = _dc("aiw_infra", "all", 86400, ai_watch.handle_ai_infra)
        return {"data": data}
    except Exception as e:
        raise HTTPException(502, f"AI 基建 ROI 异常: {e}") from e
