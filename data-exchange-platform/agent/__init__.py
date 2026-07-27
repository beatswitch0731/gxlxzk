"""
agent-assistant-frontend
========================
智能助手前端模块 — 基于 Kimi API 的 AI 助手前端服务

功能：
- 提供 AI 对话界面（HTML + JS 单页应用）
- 支持多轮对话、流式输出、上下文记忆
- 集成平台数据查询能力（数据集、定价、爬虫状态等）
- 支持工具调用：查询数据集、定价估算、爬虫触发等

文件结构：
- __init__.py          包入口
- app.py               FastAPI 路由（/api/agent/*）
- chat_service.py      对话服务核心（Kimi API 调用、上下文管理、工具调用）
- static/              前端静态文件
  - index.html         AI 助手单页应用
  - style.css          样式
  - app.js             前端逻辑
"""

__version__ = "1.0.0"
__all__ = ["chat_service", "app"]
