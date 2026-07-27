"""
Agent Assistant Frontend — FastAPI 路由

提供以下 API 端点：
- POST /api/agent/chat          发送消息（非流式）
- POST /api/agent/chat/stream   发送消息（SSE 流式）
- GET  /api/agent/history       获取会话历史
- POST /api/agent/clear         清空会话历史
- GET  /api/agent/sessions      列出所有会话
- POST /api/agent/session       创建新会话
"""

import json
import os
import sys
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

# 将项目根目录加入路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from agent.chat_service import get_chat_service, ChatService, VISUALIZATION_POLICY
from agent.config import (
    activate_api_key,
    delete_saved_api_key,
    list_api_keys,
    remove_api_key,
    save_api_key,
)

router = APIRouter(prefix="/api/agent", tags=["agent-assistant"])

# ---------------------------------------------------------------------------
# 请求/响应模型
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    """对话请求"""
    message: str = Field(..., min_length=1, max_length=8000, description="用户消息")
    session_id: Optional[str] = Field(None, description="会话ID，不传则自动创建")
    mode: Literal["standard", "deep"] = Field("standard", description="省额度或深度分析模式")
    model: Optional[Literal["deepseek-v4-flash", "deepseek-v4-pro"]] = None
    thinking: Optional[Literal["enabled", "disabled"]] = None
    reasoning_effort: Literal["high", "max"] = "high"
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_output_tokens: Optional[int] = Field(default=None, ge=128, le=8000)


class ApiKeyRequest(BaseModel):
    api_key: str = Field(..., min_length=20, max_length=240, description="DeepSeek API Key")


class ChatResponse(BaseModel):
    """对话响应"""
    type: str
    content: str
    session_id: str


class SessionResponse(BaseModel):
    """会话信息"""
    session_id: str
    message_count: int
    created_at: str
    updated_at: str


# ---------------------------------------------------------------------------
# API 端点
# ---------------------------------------------------------------------------

@router.post("/chat")
def chat(req: ChatRequest):
    """
    发送消息并获取 AI 回复（非流式）

    示例请求：
    ```json
    {"message": "帮我查一下杭州数据交易所的医疗数据集", "session_id": null}
    ```
    """
    service = get_chat_service()

    # 确保会话存在
    session_id = req.session_id
    if not session_id or not service.get_session(session_id):
        session_id = service.create_session(session_id)

    try:
        results = list(service.chat(
            session_id, req.message, stream=False, mode=req.mode,
            model=req.model, thinking=req.thinking,
            reasoning_effort=req.reasoning_effort,
            temperature=req.temperature,
            max_output_tokens=req.max_output_tokens,
        ))
        if not results:
            raise HTTPException(status_code=500, detail="AI 返回为空")

        last = json.loads(results[-1])
        return {
            "type": last.get("type", "message"),
            "content": last.get("content", ""),
            "session_id": session_id,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.post("/chat/stream")
def chat_stream(req: ChatRequest):
    """
    发送消息并获取 AI 回复（SSE 流式输出）

    前端通过 EventSource 连接，接收 data: {...} 格式的 SSE 事件。
    最后会收到 data: [DONE] 表示流结束。
    """
    service = get_chat_service()

    session_id = req.session_id
    if not session_id or not service.get_session(session_id):
        session_id = service.create_session(session_id)

    def event_generator():
        try:
            for chunk in service.chat(
                session_id, req.message, stream=True, mode=req.mode,
                model=req.model, thinking=req.thinking,
                reasoning_effort=req.reasoning_effort,
                temperature=req.temperature,
                max_output_tokens=req.max_output_tokens,
            ):
                yield chunk
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Session-Id": session_id,
        },
    )


@router.get("/history")
def get_history(session_id: str):
    """获取指定会话的历史消息"""
    service = get_chat_service()
    history = service.get_history(session_id)
    if history is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"session_id": session_id, "messages": history}


@router.post("/clear")
def clear_history(session_id: str):
    """清空指定会话的历史（保留 system prompt）"""
    service = get_chat_service()
    success = service.clear_history(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"session_id": session_id, "cleared": True}


@router.get("/sessions")
def list_sessions():
    """列出所有活跃会话"""
    service = get_chat_service()
    return {"sessions": service.list_sessions()}


@router.post("/session")
def create_session():
    """创建新会话"""
    service = get_chat_service()
    session_id = service.create_session()
    return {"session_id": session_id, "created": True}


@router.get("/health")
def health():
    """健康检查"""
    service = get_chat_service()
    has_key = bool(service.api_key)
    return {
        "status": "ok",
        "api_key_configured": has_key,
        "model": service.model,
        "deep_model": service.deep_model,
        "base_url": service.base_url,
        "sessions_count": len(service.sessions),
        "budget": service.usage_store.summary(),
    }


@router.get("/model-options")
def model_options():
    """Browser-safe model catalog and controlled generation parameters."""
    service = get_chat_service()
    return {
        "models": [
            {
                "id": "deepseek-v4-flash",
                "name": "DeepSeek V4 Flash",
                "description": "日常检索、工具调用和快速整理；成本最低，推荐默认。",
                "relative_cost": "低",
                "supports_thinking": True,
            },
            {
                "id": "deepseek-v4-pro",
                "name": "DeepSeek V4 Pro",
                "description": "复杂比较、商务推演和正式报告复核；输出成本约为 Flash 的 3.1 倍。",
                "relative_cost": "较高",
                "supports_thinking": True,
            },
        ],
        "presets": [
            {
                "id": "economy", "name": "省额度",
                "model": "deepseek-v4-flash", "thinking": "disabled",
                "reasoning_effort": "high", "temperature": 0.2,
                "max_output_tokens": service.settings.max_output_tokens,
            },
            {
                "id": "balanced", "name": "业务分析",
                "model": "deepseek-v4-flash", "thinking": "enabled",
                "reasoning_effort": "high", "temperature": 0.2,
                "max_output_tokens": service.settings.report_max_output_tokens,
            },
            {
                "id": "deep", "name": "深度推演",
                "model": "deepseek-v4-pro", "thinking": "enabled",
                "reasoning_effort": "high", "temperature": 0.15,
                "max_output_tokens": service.settings.deep_max_output_tokens,
            },
        ],
        "limits": {
            "temperature": {"min": 0, "max": 2, "recommended": 0.2},
            "max_output_tokens": {"min": 128, "max": 8000},
            "reasoning_effort": ["high", "max"],
        },
        "defaults": {
            "model": service.model,
            "deep_model": service.deep_model,
        },
        "notes": [
            "只调整 temperature，不同时开放 top_p，避免两个采样参数互相干扰。",
            "frequency_penalty 和 presence_penalty 已被 DeepSeek 标记为不再支持。",
            "页面设置只保存于当前浏览器；API Key 始终留在后端。",
        ],
    }


@router.get("/visualization-policy")
def visualization_policy():
    """Expose the deterministic chart-selection baseline used by the Agent."""
    return VISUALIZATION_POLICY


def _require_loopback(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
        raise HTTPException(status_code=403, detail="密钥只能在本机页面配置")


@router.get("/usage")
def usage():
    """Return token/cost totals and configured hard limits; never returns the key."""
    return get_chat_service().usage_store.summary()


@router.get("/settings/api-keys")
def api_keys(request: Request):
    """List only masked local key metadata."""
    _require_loopback(request)
    return list_api_keys()


@router.get("/dashboard")
def dashboard(hours: int = 168):
    """Deterministic seven-day intelligence metrics for visual rendering."""
    if hours < 1 or hours > 720:
        raise HTTPException(status_code=422, detail="hours 必须在 1 到 720 之间")
    return get_chat_service().tool_executor.get_visual_dashboard(hours=hours)


@router.post("/settings/api-key")
def configure_api_key(payload: ApiKeyRequest, request: Request):
    """Persist a key from the loopback-only desktop UI without echoing it."""
    _require_loopback(request)
    try:
        saved_key = save_api_key(payload.api_key)
        get_chat_service().configure_api_key(payload.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "saved": True,
        "api_key_configured": True,
        "key": saved_key,
        **list_api_keys(),
    }


@router.put("/settings/api-keys/{key_id}/active")
def select_api_key(key_id: str, request: Request):
    _require_loopback(request)
    try:
        secret, selected = activate_api_key(key_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="未找到该密钥") from exc
    get_chat_service().configure_api_key(secret)
    return {"selected": selected, **list_api_keys()}


@router.delete("/settings/api-keys/{key_id}")
def delete_api_key_item(key_id: str, request: Request):
    _require_loopback(request)
    try:
        active_secret, result = delete_saved_api_key(key_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="未找到该密钥") from exc
    if active_secret:
        get_chat_service().configure_api_key(active_secret)
    else:
        get_chat_service().clear_api_key()
    return {"removed": True, "api_key_configured": bool(active_secret), **result}


@router.delete("/settings/api-key")
def delete_api_key(request: Request):
    _require_loopback(request)
    remove_api_key()
    get_chat_service().clear_api_key()
    return {"removed": True, "api_key_configured": False}
