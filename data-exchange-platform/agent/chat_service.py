"""
对话服务核心 — DeepSeek V4 商务 Agent、上下文管理、工具调用

设计要点：
- 使用 OpenAI 兼容接口调用 DeepSeek V4 API
- 支持 function calling（工具调用），让 AI 能操作平台数据
- 所有工具只读；商务状态变更必须回到工作台由用户确认
- 硬预算、token 台账和基于数据版本的本地回答缓存
- 流式输出：SSE 推送到前端
- 会话隔离：每个用户有独立 session，互不干扰
"""

import json
import math
import os
import re
import sqlite3
import sys
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Generator, List, Optional

# 将项目根目录加入路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(PROJECT_ROOT, "storage", "data_exchange.db"),
)

from agent.config import AgentSettings, load_settings
from agent.usage_store import AgentUsageStore, BudgetExceeded

# 上下文管理配置
MAX_USER_CHARS = 8000
MAX_ASSISTANT_CHARS = 12000
MAX_TOOL_RESULT_CHARS = 12000

VISUALIZATION_POLICY = {
    "version": 1,
    "max_charts_per_answer": 2,
    "max_points_per_chart": 12,
    "table": {
        "minimum_comparable_rows": 3,
        "maximum_columns": 4,
        "rule": "三个以上具有相同字段的记录优先使用表格。",
    },
    "category_bar": {
        "minimum_categories": 3,
        "minimum_total": 10,
        "minimum_sample_size": 20,
        "rule": "分类不少于3个、合计不少于10且样本不少于20时使用横向柱状图。",
    },
    "time_line": {
        "minimum_periods": 5,
        "minimum_total": 10,
        "rule": "连续时间点不少于5个且合计不少于10时使用折线图。",
    },
    "price_range": {
        "minimum_evidence": 3,
        "minimum_distinct_sources": 2,
        "rule": "至少3个可比价格观察且来自至少2个独立来源时展示价格区间图。",
    },
    "fallback": "任一门槛不满足时降级为表格、短列表或文字，并明确数据缺口。",
}

# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

@dataclass
class ChatMessage:
    """单条消息"""
    role: str           # system / user / assistant / tool
    content: str
    tool_calls: Optional[List[dict]] = None
    tool_call_id: Optional[str] = None
    name: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        d = {"role": self.role, "content": self.content}
        if self.tool_calls:
            d["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            d["tool_call_id"] = self.tool_call_id
        if self.name:
            d["name"] = self.name
        return d


@dataclass
class ChatSession:
    """对话会话"""
    session_id: str
    messages: List[ChatMessage] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 工具定义（Function Calling）
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_datasets",
            "description": (
                "查询当前结构化交易所目录中的医疗数据产品，返回可打开详情页、"
                "本地命中总数和覆盖口径；不得用返回条数代替官网总量"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "搜索关键词，如疾病名、医院名"},
                    "exchange": {"type": "string", "description": "交易所ID，如 hzdex, bjidex"},
                    "price_type": {"type": "string", "enum": ["fixed", "negotiable", "free", "unknown"], "description": "价格类型"},
                    "limit": {"type": "integer", "default": 5, "description": "返回数量"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_national_exchange_datasets",
            "description": (
                "在中国已登记的数据交易所来源中检索挂牌数据集，并按需触发限页定向采集。"
                "当用户问全国交易所、有没有上架/挂牌、某疾病或主题的数据集时必须优先使用；"
                "返回匹配结果、来源链接、抓取时间、实际覆盖率和失败/不可检索来源。"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "完整检索需求，例如：全国交易所有没有前列腺相关高质量医疗数据集",
                    },
                    "high_quality": {
                        "type": "boolean",
                        "description": "是否要求高质量数据集；省略时从 query 自动识别",
                    },
                    "refresh": {
                        "type": "boolean",
                        "default": True,
                        "description": "缓存过期时是否定向刷新可检索交易所",
                    },
                    "force_refresh": {
                        "type": "boolean",
                        "default": False,
                        "description": "忽略6小时查询缓存，立即重新检索",
                    },
                    "max_pages": {
                        "type": "integer",
                        "default": 3,
                        "description": "每个来源最多检索页数，1到5",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 10,
                        "description": "返回结果数量，最多20条",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_dataset_detail",
            "description": "获取单个数据集的详细信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "dataset_id": {"type": "string", "description": "数据集ID"},
                },
                "required": ["dataset_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_platform_stats",
            "description": (
                "按关键词和交易所统计当前结构化目录。返回本地索引数、官方接口声明总数、"
                "覆盖是否完整和更新时间；用户问某交易所有多少产品时必须传 keyword 与 exchange"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "统计主题，如医疗、口腔、前列腺；默认医疗",
                    },
                    "exchange": {
                        "type": "string",
                        "description": "交易所ID或名称，如 shdexc、上海数据交易所；空值表示全部",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "estimate_price",
            "description": "六维模型估算，不代表外部市场价；输入数据集规格，输出模型价格区间和合规建议",
            "parameters": {
                "type": "object",
                "properties": {
                    "dataset_name": {"type": "string"},
                    "modality": {"type": "string", "enum": ["文本EMR", "影像DICOM", "病理WSI", "超声视频", "多模态融合"]},
                    "patient_count": {"type": "integer"},
                    "record_count": {"type": "integer"},
                    "target_scenario": {"type": "string", "enum": ["药企研发", "AI大模型训练", "保险精算", "科研"]},
                    "desensitization": {"type": "string", "enum": ["去标识", "匿名化(保留UID)", "未脱敏"]},
                },
                "required": ["dataset_name", "modality"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "benchmark_dataset_price",
            "description": "查询可追溯价格证据，计算数据集单位价格的P25/P50/P75和置信度；回答市场价问题时优先使用",
            "parameters": {
                "type": "object",
                "properties": {
                    "unit": {"type": "string", "enum": ["case", "patient", "record", "image", "study", "slide", "dataset", "specialty"]},
                    "quantity": {"type": "number", "description": "本次交易数量"},
                    "modality": {"type": "string", "description": "如文本EMR、影像DICOM、多模态融合"},
                    "specialty": {"type": "string", "description": "疾病或专科"},
                    "license_scope": {"type": "string", "description": "授权范围"},
                },
                "required": ["unit"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "review_dataset_quote",
            "description": "用确定性价格算法只读审查数据交易报价，区分买方、卖方和中间商，返回差额、总风险和谈判区间",
            "parameters": {
                "type": "object",
                "properties": {
                    "role": {"type": "string", "enum": ["seller", "buyer", "intermediary"]},
                    "quote_unit_price": {"type": "number"},
                    "quantity": {"type": "number"},
                    "unit": {"type": "string", "enum": ["case", "patient", "record", "image", "study", "slide", "dataset", "specialty"]},
                    "modality": {"type": "string"},
                    "specialty": {"type": "string"},
                    "license_scope": {"type": "string"},
                    "acquisition_unit_price": {"type": "number", "description": "中间商进货单价"},
                },
                "required": ["role", "quote_unit_price", "quantity", "unit"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_crawl_status",
            "description": "获取爬虫任务状态",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "description": "任务ID"},
                },
                "required": ["job_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_exchanges",
            "description": "列出所有已接入的数据交易所",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_isde_decisions",
            "description": "获取智能调度决策引擎(ISDE)的爬取决策建议",
            "parameters": {
                "type": "object",
                "properties": {
                    "exchange_id": {"type": "string", "description": "交易所ID，不传则返回全部"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_business_opportunities",
            "description": "查询医疗商务机会榜单。适用于采购需求、买方信号、政策窗口、对标产品和产业信号分析",
            "parameters": {
                "type": "object",
                "properties": {
                    "opportunity_type": {
                        "type": "string",
                        "enum": ["buyer_signal", "policy_window", "benchmark_product", "industry_signal"],
                        "description": "机会类型；不传则查询全部",
                    },
                    "min_score": {"type": "number", "default": 40, "description": "最低机会分"},
                    "limit": {"type": "integer", "default": 10, "description": "返回数量，最多20条"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_business_opportunity",
            "description": "按机会ID获取单个商务机会、来源证据、评分和建议动作",
            "parameters": {
                "type": "object",
                "properties": {"opportunity_id": {"type": "string", "description": "商务机会ID"}},
                "required": ["opportunity_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_customer_leads",
            "description": "只读查询客户跟进工作台中的线索，可按状态、负责人和关键词过滤",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["new", "qualified", "contacted", "proposal", "won", "lost", "paused"]},
                    "owner": {"type": "string"},
                    "keyword": {"type": "string"},
                    "limit": {"type": "integer", "default": 10, "description": "返回数量，最多20条"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_lead_context",
            "description": "按线索ID读取客户资料和最近跟进记录，用于总结关注点与下一步行动",
            "parameters": {
                "type": "object",
                "properties": {"lead_id": {"type": "string", "description": "客户线索ID"}},
                "required": ["lead_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_industry_briefing",
            "description": "读取国内外医疗数据、政策、可信计算、市场交易和AI数据集产业简报",
            "parameters": {
                "type": "object",
                "properties": {"hours": {"type": "integer", "default": 72, "description": "回看小时数，1到720"}},
                "required": [],
            },
        },
    },
]

ALLOWED_TOOL_NAMES = {item["function"]["name"] for item in TOOLS}


# ---------------------------------------------------------------------------
# 工具执行器
# ---------------------------------------------------------------------------

class ToolExecutor:
    """执行 AI 调用的工具函数"""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path

    @contextmanager
    def _get_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def _resolve_catalog_source_id(self, conn, exchange: str) -> str:
        value = str(exchange or "").strip()
        if not value:
            return ""
        aliases = {
            "shanghai": "shdexc",
            "chinadep": "shdexc",
            "上海": "shdexc",
            "上海数交所": "shdexc",
            "上海数据交易所": "shdexc",
        }
        normalized = aliases.get(value.casefold(), aliases.get(value, value))
        if normalized.startswith("exchange_"):
            source_id = normalized
        else:
            source_id = f"exchange_{normalized}"
        row = conn.execute(
            "SELECT source_id FROM intel_sources WHERE source_id=? OR name=? "
            "OR name LIKE ? LIMIT 1",
            (source_id, value, f"%{value}%"),
        ).fetchone()
        return str(row["source_id"]) if row else source_id

    def query_datasets(self, keyword: str = "", exchange: str = "", price_type: str = "", limit: int = 5) -> dict:
        """Query the canonical catalog, not the deprecated legacy datasets table."""
        limit = min(max(int(limit or 5), 1), 20)
        with self._get_db() as conn:
            source_id = self._resolve_catalog_source_id(conn, exchange)
        from intelligence import get_intelligence_service

        result = get_intelligence_service(self.db_path).query_catalog(
            keyword=str(keyword or "医疗").strip(),
            source_id=source_id or None,
            page=1,
            page_size=limit,
        )
        datasets = [{
            "id": item.get("id"),
            "title": item.get("title"),
            "provider": item.get("provider"),
            "exchange_id": str(item.get("source_id") or "").removeprefix("exchange_"),
            "exchange_name": item.get("source_name"),
            "product_type": item.get("category"),
            "source_url": item.get("url"),
            "published_at": item.get("published_at"),
            "source_updated_at": item.get("source_updated_at"),
            "captured_at": item.get("captured_at"),
            "quality_status": item.get("catalog_quality_status"),
        } for item in result["data"]]
        return {
            "count": len(datasets),
            "matched_total": result["total"],
            "returned_count": len(datasets),
            "keyword": str(keyword or "医疗").strip(),
            "exchange": exchange or "全部结构化来源",
            "count_scope": "当前平台可用结构化索引命中数；returned_count 只是本次展示数量",
            "price_filter_note": (
                "当前结构化目录尚未按统一价格类型过滤；价格问题应调用价格证据工具。"
                if price_type else ""
            ),
            "datasets": datasets,
        }

    def search_national_exchange_datasets(
        self, query: str, high_quality: bool | None = None, refresh: bool = True,
        force_refresh: bool = False, max_pages: int = 3, limit: int = 10,
    ) -> dict:
        """Run deterministic exchange discovery and return an Agent-sized evidence bundle."""
        from intelligence import get_intelligence_service

        report = get_intelligence_service(self.db_path).search_exchange_datasets(
            query=query,
            high_quality=high_quality,
            refresh=bool(refresh),
            force_refresh=bool(force_refresh),
            max_pages=max(1, min(int(max_pages or 3), 5)),
            limit=max(1, min(int(limit or 10), 20)),
        )
        coverage = report["coverage"]
        outcomes = report["refresh"]["source_results"]
        return {
            "query": report["query"],
            "query_audit": {
                "understood_subject": report["query"].get("subject"),
                "matched_input": report["query"].get("matched_input"),
                "method": report["query"].get("understanding_method"),
                "confidence": report["query"].get("understanding_confidence"),
                "warnings": report["query"].get("understanding_warnings") or [],
                "focus_terms": report["query"].get("focus_terms") or [],
                "local_terms": report["query"].get("expanded_terms") or [],
                "remote_terms": report["query"].get("remote_terms") or [],
            },
            "conclusion": report["conclusion"],
            "counts": report["counts"],
            "results": report["results"][: max(1, min(int(limit or 10), 20))],
            "status_candidates": report.get("status_candidates", [])[
                : max(1, min(int(limit or 10), 10))
            ],
            "coverage": {
                key: coverage[key] for key in (
                    "registered_exchanges", "searchable_exchanges", "portal_only_exchanges",
                    "target_refresh_exchanges", "indexed_only_exchanges",
                    "keyword_search_exchanges", "catalog_index_exchanges",
                    "fresh_catalog_skipped",
                    "fresh_searchable_exchanges", "searched_now", "successful_now",
                    "empty_now", "failed_now", "operational_coverage_percent",
                )
            },
            "portal_only": coverage["portal_only"],
            "indexed_only": coverage["indexed_only"],
            "refresh": {
                "executed": report["refresh"]["executed"],
                "cache_hit": report["refresh"]["cache_hit"],
                "source_outcomes": [
                    {
                        key: item.get(key) for key in (
                            "source_id", "source_name", "status", "items_seen",
                            "snapshot_id", "error", "search_terms", "term_outcomes",
                        ) if item.get(key) not in (None, "")
                    }
                    for item in outcomes
                ],
            },
            "price_evidence_sync": report.get("price_evidence_sync"),
            "finished_at": report["finished_at"],
            "limitations": report["limitations"],
        }

    def get_dataset_detail(self, dataset_id: str) -> dict:
        """获取数据集详情"""
        with self._get_db() as conn:
            catalog = conn.execute(
                """SELECT c.*,s.name AS source_name,s.authority
                   FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id
                   WHERE c.id=?""",
                (dataset_id,),
            ).fetchone()
            if catalog:
                item = dict(catalog)
                item["tags"] = json.loads(item.pop("tags") or "[]")
                item["metadata"] = json.loads(item.pop("metadata_json") or "{}")
                return {
                    "dataset": item,
                    "record_store": "catalog_items",
                    "count_scope": "单条结构化目录记录",
                }
            row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
            if not row:
                return {"error": "数据集不存在"}
            item = dict(row)
            # Raw HTML and oversized descriptions do not belong in model context.
            item.pop("raw_html", None)
            if item.get("description"):
                item["description"] = str(item["description"])[:2000]
            return {"dataset": item, "record_store": "legacy_datasets"}

    def get_platform_stats(self, keyword: str = "医疗", exchange: str = "") -> dict:
        """Return auditable catalog statistics with explicit coverage semantics."""
        from intelligence.service import CATALOG_USABLE_SQL

        keyword = str(keyword or "医疗").strip()
        with self._get_db() as conn:
            source_id = self._resolve_catalog_source_id(conn, exchange)
            where = [
                f"({CATALOG_USABLE_SQL})",
                """COALESCE(
                     json_extract(c.metadata_json,'$.collection_scope'),
                     'canonical'
                   )='canonical'""",
            ]
            params: list[Any] = []
            if keyword:
                where.append(
                    "(c.title LIKE ? OR c.provider LIKE ? OR c.description LIKE ? "
                    "OR c.tags LIKE ? OR c.category LIKE ?)"
                )
                params.extend([f"%{keyword}%"] * 5)
            if source_id:
                where.append("c.source_id=?")
                params.append(source_id)
            rows = conn.execute(
                f"""SELECT c.source_id,s.name AS exchange_name,COUNT(*) AS indexed_count,
                    s.last_status,s.last_count,s.last_success_at,s.last_error,s.config_json
                    FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id
                    WHERE {' AND '.join(where)}
                    GROUP BY c.source_id,s.name,s.last_status,s.last_count,
                      s.last_success_at,s.last_error,s.config_json
                    ORDER BY indexed_count DESC""",
                params,
            ).fetchall()
            latest_full_runs = {
                row["source_id"]: dict(row)
                for row in conn.execute(
                    """SELECT r.source_id,r.status,r.items_seen,r.advertised_total,
                              r.raw_items_seen,r.normalized_total,
                              r.started_at,r.finished_at,r.run_id
                       FROM intel_source_runs r
                       WHERE r.crawl_mode='full'
                         AND r.started_at=(
                           SELECT MAX(r2.started_at) FROM intel_source_runs r2
                           WHERE r2.source_id=r.source_id AND r2.crawl_mode='full'
                         )"""
                ).fetchall()
            }
        by_exchange = []
        for row in rows:
            item = dict(row)
            config = json.loads(item.pop("config_json") or "{}")
            full_run = latest_full_runs.get(item["source_id"]) or {}
            advertised = full_run.get("advertised_total")
            raw_items_seen = full_run.get("raw_items_seen")
            normalized_total = full_run.get("normalized_total")
            expected_unique = (
                int(normalized_total)
                if normalized_total is not None
                else int(advertised)
                if advertised is not None
                else None
            )
            indexed = int(item.get("indexed_count") or 0)
            configured_keyword = str(config.get("keyword") or "").strip()
            comparable_scope = keyword.casefold() == configured_keyword.casefold()
            full_verified = bool(
                full_run
                and full_run.get("status") == "success"
                and expected_unique is not None
                and int(full_run.get("items_seen") or 0) == expected_unique
                and (
                    advertised is None
                    or raw_items_seen is None
                    or int(raw_items_seen) == int(advertised)
                )
            )
            item["official_advertised_total"] = advertised
            item["official_listing_rows"] = advertised
            item["deduplicated_product_total"] = expected_unique
            item["duplicate_listing_rows"] = (
                max(0, int(advertised) - expected_unique)
                if advertised is not None and expected_unique is not None
                else None
            )
            item["exchange_id"] = str(item.pop("source_id")).removeprefix("exchange_")
            item["official_count_scope"] = config.get("official_count_scope")
            item["coverage_complete"] = bool(
                comparable_scope
                and full_verified
                and indexed == expected_unique
            )
            item["coverage_reason"] = (
                "verified_exact_full_sync"
                if item["coverage_complete"]
                else "query_scope_differs"
                if not comparable_scope
                else "no_verified_exact_full_sync"
                if not full_verified
                else "canonical_index_count_mismatch"
            )
            item["verified_full_sync_at"] = full_run.get("finished_at")
            by_exchange.append(item)
        total = sum(item["indexed_count"] for item in by_exchange)
        incomplete = [
            item["exchange_name"] for item in by_exchange
            if not item["coverage_complete"]
        ]
        return {
            "keyword": keyword,
            "exchange_filter": exchange or "全部结构化来源",
            "indexed_match_total": total,
            "total_medical_datasets": total,
            "by_exchange": by_exchange,
            "coverage_complete": bool(by_exchange) and not incomplete,
            "incomplete_sources": incomplete,
            "count_scope": (
                "indexed_match_total 是当前结构化索引命中数。只有单一来源且 "
                "coverage_complete=true 时，才可表述为该官方查询口径的总数；"
                "否则必须称为“当前索引命中”，不得称为官网或市场共有。"
            ),
            "legacy_datasets_table_used": False,
        }

    def estimate_price(self, dataset_name: str, modality: str, patient_count: int = 0,
                       record_count: int = 0, target_scenario: str = "", desensitization: str = "") -> dict:
        """定价估算"""
        try:
            from pricing import PricingCalculator, PricingInput
            calc = PricingCalculator()
            inp = PricingInput(
                dataset_name=dataset_name,
                modality=modality,
                patient_count=patient_count,
                record_count=record_count,
                target_scenario=target_scenario,
                desensitization=desensitization,
            )
            result = calc.calculate(inp)
            return {
                "tier": result.tier,
                "tier_label": result.tier_label,
                "estimated_price": result.estimated_price,
                "price_low": result.price_low,
                "price_high": result.price_high,
                "compliance_passed": result.compliance_passed,
                "compliance_flags": result.compliance_flags,
                "summary": result.summary,
                "inquiry_needed": result.inquiry_needed,
            }
        except Exception as e:
            return {"error": str(e)}

    def benchmark_dataset_price(
        self, unit: str, quantity: float = 0, modality: str = "",
        specialty: str = "", license_scope: str = "",
    ) -> dict:
        """Read-only evidence benchmark; no LLM arithmetic or database mutation."""
        from pricing import get_price_intelligence_service
        return get_price_intelligence_service(self.db_path).benchmark({
            "unit": unit,
            "quantity": quantity,
            "modality": modality,
            "specialty": specialty,
            "annotation": "",
            "license_scope": license_scope,
            "region": "",
        })

    def review_dataset_quote(
        self, role: str, quote_unit_price: float, quantity: float, unit: str,
        modality: str = "", specialty: str = "", license_scope: str = "",
        acquisition_unit_price: float | None = None,
    ) -> dict:
        """Run deterministic deal review without persisting an Agent-side review."""
        from pricing import get_price_intelligence_service
        return get_price_intelligence_service(self.db_path).review_quote({
            "role": role,
            "quote_unit_price": quote_unit_price,
            "quantity": quantity,
            "unit": unit,
            "modality": modality,
            "specialty": specialty,
            "annotation": "",
            "license_scope": license_scope,
            "region": "",
            "currency": "CNY",
            "acquisition_unit_price": acquisition_unit_price,
        }, persist=False)

    def get_crawl_status(self, job_id: str) -> dict:
        """获取爬虫任务状态"""
        with self._get_db() as conn:
            rows = conn.execute("SELECT * FROM crawl_jobs WHERE id = ?", (job_id,)).fetchall()
            if not rows:
                return {"error": "任务不存在"}
            r = dict(rows[0])
            result_json = r.get("result_json", "")
            try:
                result = json.loads(result_json) if result_json else {}
            except json.JSONDecodeError:
                result = {}
            return {
                "job_id": job_id,
                "status": r.get("status"),
                "exchange_id": r.get("exchange_id"),
                "job_type": r.get("job_type"),
                "total_items": r.get("total_items"),
                "processed_items": r.get("processed_items"),
                "failed_items": r.get("failed_items"),
                "created_at": r.get("created_at"),
                "finished_at": r.get("finished_at"),
                "result": result,
                "error_msg": r.get("error_msg"),
            }

    def list_exchanges(self) -> dict:
        """列出交易所"""
        with self._get_db() as conn:
            rows = conn.execute("SELECT * FROM exchanges ORDER BY province, city").fetchall()
            return {"exchanges": [dict(r) for r in rows]}

    def get_isde_decisions(self, exchange_id: str = "") -> dict:
        """获取 ISDE 决策"""
        try:
            from scheduler.intelligent_decision_engine import IntelligentDecisionEngine
            engine = IntelligentDecisionEngine(self.db_path)
            if exchange_id:
                d = engine.make_decision(exchange_id)
                return {
                    "exchange_id": d.exchange_id,
                    "decision": d.decision.value,
                    "confidence": round(d.confidence, 4),
                    "reason": d.reason,
                    "risk_level": d.risk_level,
                    "suggested_action": d.suggested_action,
                }
            else:
                decisions = engine.generate_decisions_for_all()
                return {
                    "decisions": [
                        {
                            "exchange_id": d.exchange_id,
                            "decision": d.decision.value,
                            "confidence": round(d.confidence, 4),
                            "reason": d.reason,
                            "risk_level": d.risk_level,
                        }
                        for d in decisions
                    ]
                }
        except Exception as e:
            return {"error": str(e)}

    def query_business_opportunities(self, opportunity_type: str = "", min_score: float = 40,
                                     limit: int = 10) -> dict:
        """返回压缩后的商务机会，避免把整张榜单送入模型。"""
        from intelligence.service import IntelligenceService

        service = IntelligenceService(self.db_path)
        result = service.query_opportunities(
            opportunity_type=opportunity_type or None,
            min_score=min(max(float(min_score or 0), 0), 100),
            limit=min(max(int(limit or 10), 1), 20),
        )
        fields = (
            "id", "opportunity_type", "title", "summary", "source_url", "source_name",
            "authority", "provider", "buyer", "budget_amount", "budget_currency", "deadline",
            "region", "score", "confidence_score", "evidence_completeness", "freshness_score",
            "rationale", "recommended_action", "matched_keywords", "published_at", "generated_at",
        )
        data = []
        for row in result["data"]:
            item = {key: row.get(key) for key in fields if row.get(key) not in (None, "", [])}
            if item.get("summary"):
                item["summary"] = str(item["summary"])[:800]
            data.append(item)
        return {"total": result["total"], "returned": len(data), "data": data, "generated_at": result["generated_at"]}

    def get_business_opportunity(self, opportunity_id: str) -> dict:
        with self._get_db() as conn:
            row = conn.execute(
                """SELECT o.*, s.name AS source_name, s.authority, s.scope
                   FROM business_opportunities o
                   LEFT JOIN intel_sources s ON s.source_id=o.source_id
                   WHERE o.id=?""",
                (opportunity_id,),
            ).fetchone()
        if not row:
            return {"error": "商务机会不存在"}
        item = dict(row)
        try:
            item["matched_keywords"] = json.loads(item.get("matched_keywords") or "[]")
        except json.JSONDecodeError:
            item["matched_keywords"] = []
        item["summary"] = str(item.get("summary") or "")[:2000]
        return {"opportunity": item}

    def list_customer_leads(self, status: str = "", owner: str = "", keyword: str = "",
                            limit: int = 10) -> dict:
        from intelligence.service import IntelligenceService

        service = IntelligenceService(self.db_path)
        result = service.list_leads(status=status or None, owner=owner or None, keyword=keyword or None)
        max_rows = min(max(int(limit or 10), 1), 20)
        fields = (
            "lead_id", "opportunity_id", "title", "buyer", "provider", "source_url", "status",
            "priority", "owner", "budget_amount", "budget_currency", "deadline", "region",
            "next_action", "next_action_at", "tags", "updated_at",
        )
        rows = [{key: row.get(key) for key in fields if row.get(key) not in (None, "", [])}
                for row in result["data"][:max_rows]]
        return {"total": result["total"], "returned": len(rows), "stats": result["stats"], "data": rows}

    def get_customer_lead_context(self, lead_id: str) -> dict:
        from intelligence.service import IntelligenceService

        service = IntelligenceService(self.db_path)
        try:
            lead = service.get_lead(lead_id)
            activities = service.list_lead_activities(lead_id)[:20]
        except KeyError:
            return {"error": "客户线索不存在"}
        lead["notes"] = str(lead.get("notes") or "")[:3000]
        for activity in activities:
            activity["content"] = str(activity.get("content") or "")[:1000]
        return {"lead": lead, "recent_activities": activities}

    def get_industry_briefing(self, hours: int = 72) -> dict:
        from intelligence.service import IntelligenceService

        service = IntelligenceService(self.db_path)
        briefing = service.briefing(hours=min(max(int(hours or 72), 1), 720))

        def compact_news(item: dict) -> dict:
            return {
                key: value for key, value in {
                    "id": item.get("id"), "title": item.get("title"),
                    "summary": str(item.get("summary") or "")[:320],
                    "url": item.get("url"), "publisher": item.get("publisher"),
                    "source_name": item.get("source_name"), "scope": item.get("scope"),
                    "authority": item.get("authority"), "region": item.get("region"),
                    "topic": item.get("topic"), "published_at": item.get("published_at"),
                    "source_updated_at": item.get("source_updated_at"),
                    "captured_at": item.get("captured_at"),
                    "date_confidence": item.get("date_confidence"),
                    "evidence_score": item.get("evidence_score"),
                }.items() if value not in (None, "", [])
            }

        briefing["latest"] = [compact_news(item) for item in briefing.get("latest", [])[:10]]
        for signal in briefing.get("signals", []):
            signal["examples"] = [compact_news(item) for item in signal.get("examples", [])[:2]]
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=min(max(int(hours or 72), 1), 720))).isoformat()
        with self._get_db() as conn:
            daily_rows = conn.execute(
                """SELECT substr(COALESCE(NULLIF(published_at,''),captured_at),1,10) AS day, COUNT(*)
                   FROM news_articles
                   WHERE COALESCE(NULLIF(published_at,''),captured_at)>=?
                   GROUP BY day ORDER BY day""",
                (cutoff,),
            ).fetchall()
        briefing["daily_counts"] = [
            {"date": str(day), "count": int(count)}
            for day, count in daily_rows
            if day
        ][-VISUALIZATION_POLICY["max_points_per_chart"]:]
        alerts = briefing.get("open_alerts", [])
        briefing["open_alerts"] = {
            "count": len(alerts),
            "critical_count": sum(1 for item in alerts if item.get("severity") == "critical"),
            "examples": [
                {key: item.get(key) for key in ("severity", "title", "message", "created_at") if item.get(key)}
                for item in alerts[:3]
            ],
        }
        return briefing

    def get_visual_dashboard(self, hours: int = 168) -> dict:
        """Deterministic metrics for the Agent's visual intelligence dashboard."""
        from intelligence.service import IntelligenceService

        hours = min(max(int(hours or 168), 1), 720)
        service = IntelligenceService(self.db_path)
        overview = service.overview()
        briefing = service.briefing(hours=hours)
        latest = service.query_news(hours=hours, page_size=10)["data"]
        top_opportunities = service.query_opportunities(min_score=60, limit=5)["data"]
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        with self._get_db() as conn:
            scope_counts = dict(conn.execute(
                """SELECT COALESCE(s.scope,'unknown'), COUNT(*)
                   FROM news_articles n JOIN intel_sources s ON s.source_id=n.source_id
                   WHERE COALESCE(n.published_at,n.captured_at)>=? GROUP BY COALESCE(s.scope,'unknown')""",
                (cutoff,),
            ).fetchall())
            authority_counts = dict(conn.execute(
                """SELECT COALESCE(s.authority,'unknown'), COUNT(*)
                   FROM news_articles n JOIN intel_sources s ON s.source_id=n.source_id
                   WHERE COALESCE(n.published_at,n.captured_at)>=? GROUP BY COALESCE(s.authority,'unknown')""",
                (cutoff,),
            ).fetchall())
            opportunity_counts = dict(conn.execute(
                """SELECT opportunity_type, COUNT(*) FROM business_opportunities
                   WHERE score>=40 GROUP BY opportunity_type"""
            ).fetchall())

        def news_card(item: dict) -> dict:
            return {
                key: value for key, value in {
                    "title": item.get("title"), "url": item.get("url"),
                    "source_name": item.get("source_name"), "scope": item.get("scope"),
                    "authority": item.get("authority"), "published_at": item.get("published_at"),
                    "captured_at": item.get("captured_at"), "date_confidence": item.get("date_confidence"),
                    "evidence_score": item.get("evidence_score"),
                }.items() if value not in (None, "", [])
            }

        return {
            "period_hours": hours,
            "generated_at": overview["generated_at"],
            "summary": {
                "news": briefing["news_count"],
                "opportunities": overview["business_opportunities"],
                "catalog_items": overview["catalog_items"],
                "open_alerts": overview["open_alerts"],
            },
            "signal_sample_size": briefing.get("analyzed_news_count", briefing["news_count"]),
            "signals": [{"name": item["name"], "count": item["count"]} for item in briefing["signals"]],
            "news_scope": scope_counts,
            "authority": authority_counts,
            "opportunity_types": opportunity_counts,
            "source_health": {
                "fresh": overview["fresh_sources"], "stale": overview["stale_sources"],
                "never": overview["never_run_sources"], "successful_runs": overview["successful_runs"],
                "failed_runs": overview["failed_runs"],
            },
            "latest": [news_card(item) for item in latest],
            "top_opportunities": [
                {key: item.get(key) for key in (
                    "id", "title", "opportunity_type", "score", "source_url", "source_name",
                    "buyer", "provider", "published_at", "recommended_action",
                ) if item.get(key) not in (None, "")}
                for item in top_opportunities
            ],
        }

    def execute(self, tool_name: str, arguments: dict) -> dict:
        """根据工具名执行对应函数"""
        if tool_name not in ALLOWED_TOOL_NAMES:
            return {"error": f"工具不在只读白名单中: {tool_name}"}
        method = getattr(self, tool_name, None)
        if not method:
            return {"error": f"未知工具: {tool_name}"}
        try:
            return method(**arguments)
        except Exception as e:
            return {"error": f"工具执行失败: {str(e)}"}


# ---------------------------------------------------------------------------
# 对话服务
# ---------------------------------------------------------------------------

class ChatService:
    """
    AI 对话服务核心

    职责：
    - 管理多会话上下文
    - 调用 DeepSeek V4 API（流式/非流式）
    - 处理工具调用（function calling）
    - 维护对话历史
    """

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None,
                 model: Optional[str] = None, db_path: str = DB_PATH):
        self.settings: AgentSettings = load_settings()
        self.api_key = api_key or self.settings.api_key
        self.base_url = (base_url or self.settings.base_url).rstrip("/")
        self.model = model or self.settings.standard_model
        self.deep_model = self.settings.deep_model
        self.db_path = db_path
        self._client = None
        self.sessions: Dict[str, ChatSession] = {}
        self.tool_executor = ToolExecutor(db_path)
        self.usage_store = AgentUsageStore(db_path, self.settings)

    def configure_api_key(self, api_key: str) -> None:
        """Apply a newly saved key without exposing it or requiring a restart."""
        self.api_key = api_key.strip()
        self._client = None

    def clear_api_key(self) -> None:
        self.api_key = ""
        self._client = None

    def _get_client(self):
        """延迟初始化 OpenAI 客户端"""
        if not self.api_key:
            raise RuntimeError("DeepSeek API Key 尚未配置，请点击右上角“设置”添加新密钥。")
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            except ImportError:
                raise ImportError("openai package is required. Install: pip install openai")
        return self._client

    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        return (
            "你是医疗数据产业与商务机会助手。你的任务是利用平台已有的可追溯数据，"
            "帮助用户发现项目、准备咨询和推进客户合作，而不是泛泛聊天。\n"
            "优先查询工具后作答，绝不虚构采购方、预算、时间、联系人或来源。"
            "明确区分来源事实、模型判断和待核验事项。涉及时效必须展示来源发布时间或抓取时间。\n"
            "重点能力：全国数据产品查询、真实采购需求与商务机会排序、客户跟进总结、"
            "国内外产业简报、价格证据基准、报价防亏审查、模型估值和采集可信度检查。\n"
            "当用户问“全国交易所”“有没有上架/挂牌”或某疾病/主题的数据集时，必须调用 "
            "search_national_exchange_datasets，不得凭模型记忆回答。先列精确匹配，再列宽泛候选；"
            "必须报告实际可检索交易所数、不可检索来源、抓取/缓存时间和来源链接。"
            "必须先读取 query_audit，明确说明系统实际理解的主题和扩展检索词；"
            "若 query_audit.warnings 非空或置信度低于0.7，不得给出确定性的零结果。"
            "results 是当前满足官方详情与可交易证据规则的结果；status_candidates 必须另列为"
            "“状态候选”，明确区分暂失效、预挂牌、可交易状态未确认和详情待验证，不能混入在售结果。"
            "refresh.executed=false 且 cache_hit=true 时必须称为复用缓存，禁止称为实时刷新。"
            "“未检出”只能表述为当前索引和本次可检索来源未发现，不能声称全国不存在。"
            "只有来源明确写出“高质量数据集”才能称为来源质量声明，其余只可称质量信号。\n"
            "用户询问某交易所某类产品“有多少”时，必须调用 get_platform_stats 并传入 keyword 和 exchange。"
            "先读取 count_scope、official_advertised_total 与 coverage_complete：只有 coverage_complete=true "
            "才能把官方接口声明数称为该查询口径总数；否则只能说“当前索引命中”，并明确覆盖缺口。"
            "returned_count、列表展示条数、旧 datasets 表数量都不得冒充官网总量。\n"
            "用户询问市场价、报价是否吃亏时，必须优先调用 benchmark_dataset_price 或 "
            "review_dataset_quote；不得把 estimate_price 的模型估值冒充市场成交价。"
            "必须展示证据数量、独立来源数和置信度；证据不足时明确说不能认定损失。\n"
            "回答要求：中文、简洁、行动导向；先给结论，再列证据与下一步。"
            "引用记录时附来源链接。未经用户确认不得声称已联系客户、已修改CRM或已发送材料。"
            "排版要求：使用二级标题划分主要栏目，单段不超过5行；具有相同字段的3项以上比较才使用表格，"
            "表格最多4列，其余内容使用短列表。数字必须带统计口径，来源使用可点击的 Markdown 链接。"
            "结尾明确列出建议行动和待核验缺口，不用装饰性标题、重复结论或空泛套话。"
            "不得自行输出 agent-chart 代码块或编造图表数据；图表由平台依据工具结果和固定门槛自动附加。"
            "产业简报必须采用固定紧凑格式并完整收尾：①执行摘要（最多4点）；"
            "②国内/全球信号合并为一张表（最多8条，含日期、来源链接、商务影响）；"
            "③值得跟进的机会（最多3条）；④未来7天行动（最多3条）；⑤待核验与数据缺口。"
            "避免逐条复述同一政策，正文目标为1800至2400个中文字符，宁可减少条目也不能留下半句话。"
        )

    def create_session(self, session_id: Optional[str] = None) -> str:
        """创建新会话"""
        sid = session_id or str(uuid.uuid4())
        session = ChatSession(session_id=sid)
        # 添加系统提示
        session.messages.append(ChatMessage(role="system", content=self._build_system_prompt()))
        self.sessions[sid] = session
        return sid

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        """获取会话"""
        return self.sessions.get(session_id)

    def _trim_context(self, messages: List[ChatMessage]) -> List[ChatMessage]:
        """
        截断上下文，同时保证 DeepSeek 的 tool/tool_calls 协议配对完整。

        已完成的历史工具轨迹不再重复发送，只保留最终业务回答；当前等待
        综合的工具调用则把 assistant.tool_calls 和所有 tool 结果整组保留。
        """
        system_msgs = [m for m in messages if m.role == "system"]
        other_msgs = [m for m in messages if m.role != "system"]

        keep_count = self.settings.context_messages
        pending_start: int | None = None
        if other_msgs and other_msgs[-1].role == "tool":
            for index in range(len(other_msgs) - 1, -1, -1):
                if other_msgs[index].role == "assistant" and other_msgs[index].tool_calls:
                    pending_start = index
                    break

        if pending_start is not None:
            history = [
                message for message in other_msgs[:pending_start]
                if message.role != "tool" and not message.tool_calls
            ]
            keep_history = history[-keep_count:]
            keep = keep_history + other_msgs[pending_start:]
        else:
            compact_history = [
                message for message in other_msgs
                if message.role != "tool" and not message.tool_calls
            ]
            keep = compact_history[-keep_count:]
        return system_msgs + keep

    @staticmethod
    def _compact_tool_traces(session: ChatSession) -> None:
        """Drop completed raw tool payloads after the final answer is stored."""
        session.messages = [
            message for message in session.messages
            if message.role != "tool" and not message.tool_calls
        ]

    @staticmethod
    def _message_to_api(message: ChatMessage) -> dict:
        data = message.to_dict()
        content = str(data.get("content") or "")
        limit = MAX_TOOL_RESULT_CHARS if message.role == "tool" else (
            MAX_USER_CHARS if message.role == "user" else MAX_ASSISTANT_CHARS
        )
        if len(content) > limit:
            data["content"] = content[:limit] + "\n[内容已截断以控制额度]"
        return data

    def _api_messages(self, messages: List[ChatMessage]) -> List[dict]:
        return [self._message_to_api(message) for message in self._trim_context(messages)]

    def _runtime_options(
        self, user_message: str, mode: str, model: Optional[str],
        thinking: Optional[str], reasoning_effort: str,
        temperature: float, max_output_tokens: Optional[int],
    ) -> dict:
        allowed_models = {"deepseek-v4-flash", "deepseek-v4-pro"}
        selected_model = model or (self.deep_model if mode == "deep" else self.model)
        if selected_model not in allowed_models:
            raise ValueError("不支持的 DeepSeek 模型")
        thinking_mode = thinking or ("enabled" if mode == "deep" else "disabled")
        if thinking_mode not in {"enabled", "disabled"}:
            raise ValueError("thinking 必须为 enabled 或 disabled")
        if reasoning_effort not in {"high", "max"}:
            raise ValueError("reasoning_effort 必须为 high 或 max")
        safe_temperature = min(max(float(temperature), 0.0), 2.0)
        default_limit = self._output_limit(user_message, mode)
        safe_output_limit = min(max(int(max_output_tokens or default_limit), 128), 8000)
        return {
            "model": selected_model,
            "thinking": thinking_mode,
            "reasoning_effort": reasoning_effort,
            "temperature": safe_temperature,
            "max_output_tokens": safe_output_limit,
        }

    def _call_deepseek(self, messages: List[dict], *, session_id: str, request_id: str,
                       purpose: str, mode: str, stream: bool = False,
                       tools: Optional[List[dict]] = None,
                       max_output_tokens: Optional[int] = None,
                       json_mode: bool = False,
                       runtime_options: Optional[dict] = None) -> tuple[Any, str]:
        """Call DeepSeek after a hard budget preflight."""
        self.usage_store.check_budget()
        client = self._get_client()
        deep = mode == "deep"
        runtime = runtime_options or {}
        model = runtime.get("model") or (self.deep_model if deep else self.model)
        thinking_mode = runtime.get("thinking") or ("enabled" if deep else "disabled")
        token_cap = int(runtime.get("max_output_tokens") or (
            self.settings.deep_max_output_tokens if deep else self.settings.max_output_tokens
        ))
        requested_tokens = int(max_output_tokens or token_cap)
        kwargs = {
            "model": model,
            "messages": messages,
            "stream": stream,
            "temperature": float(runtime.get("temperature", 0.2)),
            "max_tokens": min(requested_tokens, token_cap, 8000),
            "extra_body": {
                "thinking": {"type": thinking_mode},
                "user_id": f"desktop-{session_id.replace('-', '')[:32]}",
            },
        }
        if thinking_mode == "enabled":
            kwargs["extra_body"]["reasoning_effort"] = runtime.get(
                "reasoning_effort", "high"
            )
        if stream:
            kwargs["stream_options"] = {"include_usage": True}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        return client.chat.completions.create(**kwargs), model

    def _record_usage(self, *, request_id: str, session_id: str, purpose: str,
                      mode: str, model: str, usage: Any = None,
                      status: str = "success", error: str = "") -> None:
        self.usage_store.record(
            request_id=request_id, session_id=session_id, purpose=purpose, mode=mode,
            model=model, usage=usage, status=status, error=error,
        )

    def summarize_news_items(self, items: List[dict]) -> tuple[Dict[str, str], str]:
        """Summarize a small news batch once, for the cached industry feed.

        This intentionally uses the standard low-cost model, has no tools, and
        caps output so opening the dashboard cannot consume report-sized quota.
        """
        batch = [
            {
                "id": str(item.get("id") or ""),
                "title": str(item.get("title") or "")[:300],
                "summary": str(item.get("summary") or "")[:500],
                "source": str(item.get("source_name") or item.get("publisher") or "")[:120],
                "published_at": item.get("published_at"),
            }
            for item in items[:12]
            if item.get("id") and item.get("title")
        ]
        if not batch:
            return {}, self.model
        request_id = uuid.uuid4().hex
        session_id = "industry-news-feed"
        messages = [
            {
                "role": "system",
                "content": (
                    "你是数据交易行业情报编辑。仅依据输入内容，为每条信息写一句中文要点，"
                    "不超过45个汉字。说明发生了什么及其对数据交易、数据资产、数据流通、"
                    "可信技术或AI数据供给的意义。不得补充输入中不存在的数字、机构或结论。"
                    "输出JSON对象，格式为{\"items\":[{\"id\":\"...\",\"takeaway\":\"...\"}]}。"
                ),
            },
            {
                "role": "user",
                "content": json.dumps({"items": batch}, ensure_ascii=False),
            },
        ]
        try:
            response, model = self._call_deepseek(
                messages,
                session_id=session_id,
                request_id=request_id,
                purpose="industry_news_takeaways",
                mode="standard",
                stream=False,
                tools=None,
                max_output_tokens=900,
                json_mode=True,
            )
            raw = (response.choices[0].message.content or "{}").strip()
            payload = json.loads(raw)
            result = {
                str(item.get("id")): str(item.get("takeaway") or "").strip()[:120]
                for item in payload.get("items", [])
                if isinstance(item, dict) and item.get("id") and item.get("takeaway")
            }
            self._record_usage(
                request_id=request_id,
                session_id=session_id,
                purpose="industry_news_takeaways",
                mode="standard",
                model=model,
                usage=getattr(response, "usage", None),
            )
            return result, model
        except Exception as exc:
            self._record_usage(
                request_id=request_id,
                session_id=session_id,
                purpose="industry_news_takeaways",
                mode="standard",
                model=self.model,
                status="failed",
                error=str(exc)[:500],
            )
            raise

    def interpret_opportunity_search(self, query: str) -> tuple[dict, str]:
        """Turn one natural-language business search into bounded local filters.

        Only the query is sent to DeepSeek. Candidate records stay in SQLite and
        are ranked locally, so a search costs one small call instead of sending
        the full opportunity pool to the model.
        """
        text = str(query or "").strip()[:500]
        if not text:
            return {}, self.model
        request_id = uuid.uuid4().hex
        session_id = "opportunity-semantic-search"
        messages = [
            {
                "role": "system",
                "content": (
                    "你是医疗数据交易商务检索解析器。把用户自然语言需求转换为本地检索条件，"
                    "不得回答问题，不得虚构机构、预算或日期。输出JSON对象："
                    "{\"subject\":\"一句话理解\",\"keywords\":[\"3-10个核心词或同义词\"],"
                    "\"exclude_keywords\":[\"明确排除词\"],"
                    "\"opportunity_types\":[\"buyer_signal|benchmark_product|policy_window|industry_signal\"],"
                    "\"regions\":[\"省市名\"],\"min_budget\":数字或null,"
                    "\"deadline_days\":数字或null,\"recommended_dimension\":"
                    "\"overall|buyer|urgent|budget|medical_fit|data_trade|evidence|freshness\"}。"
                    "关键词应覆盖疾病、数据模态、采购对象、应用场景和同义表达；数组最多10项。"
                ),
            },
            {"role": "user", "content": text},
        ]
        try:
            response, model = self._call_deepseek(
                messages,
                session_id=session_id,
                request_id=request_id,
                purpose="opportunity_search_intent",
                mode="standard",
                stream=False,
                tools=None,
                max_output_tokens=500,
                json_mode=True,
                runtime_options={
                    "model": self.model,
                    "thinking": "disabled",
                    "temperature": 0.0,
                    "max_output_tokens": 500,
                },
            )
            payload = json.loads((response.choices[0].message.content or "{}").strip())
            if not isinstance(payload, dict):
                payload = {}
            for key in ("keywords", "exclude_keywords", "opportunity_types", "regions"):
                values = payload.get(key)
                payload[key] = [
                    str(value).strip()[:40]
                    for value in values[:10]
                    if str(value).strip()
                ] if isinstance(values, list) else []
            self._record_usage(
                request_id=request_id,
                session_id=session_id,
                purpose="opportunity_search_intent",
                mode="standard",
                model=model,
                usage=getattr(response, "usage", None),
            )
            return payload, model
        except Exception as exc:
            self._record_usage(
                request_id=request_id,
                session_id=session_id,
                purpose="opportunity_search_intent",
                mode="standard",
                model=self.model,
                status="failed",
                error=str(exc)[:500],
            )
            raise

    def _output_limit(self, user_message: str, mode: str) -> int:
        if mode == "deep":
            return self.settings.deep_max_output_tokens
        report_keywords = ("产业简报", "行业简报", "周报", "报告", "近7天", "近七天")
        if any(keyword in user_message for keyword in report_keywords):
            return self.settings.report_max_output_tokens
        return self.settings.max_output_tokens

    @staticmethod
    def _append_length_notice(content: str, finish_reason: str) -> tuple[str, str]:
        if finish_reason != "length":
            return content, ""
        notice = "\n\n> ⚠️ 本次回答达到输出上限，内容可能不完整。请点击“继续完成”，不要据此生成正式报告。"
        return content + notice, notice

    @staticmethod
    def _is_industry_report_request(user_message: str) -> bool:
        has_report = any(word in user_message for word in ("简报", "周报", "产业报告", "行业报告"))
        has_industry = any(word in user_message for word in ("产业", "行业", "医疗数据", "可信计算", "数据交易", "AI数据集"))
        return has_report and has_industry

    @staticmethod
    def _is_exchange_search_request(user_message: str) -> bool:
        text = str(user_message or "")
        has_dataset = any(word in text for word in ("数据集", "数据产品", "医疗数据"))
        has_discovery = any(word in text for word in (
            "交易所", "挂牌", "上架", "有没有", "帮我找", "查一下", "搜一下",
        ))
        return has_dataset and has_discovery

    def _catalog_count_args(self, user_message: str) -> Optional[dict]:
        """Route exact, supported catalog counts without spending an LLM call."""
        text = re.sub(r"\s+", "", str(user_message or ""))
        has_count_intent = any(word in text for word in (
            "多少", "几条", "几个", "数量", "总数", "共有", "共收录",
        ))
        has_catalog_intent = any(word in text for word in (
            "数据", "产品", "数据集", "挂牌",
        ))
        if not (has_count_intent and has_catalog_intent):
            return None
        exchange = ""
        aliases = {
            "niDts": "上海数据交易所",
            "chinadep": "上海数据交易所",
            "上海数交所": "上海数据交易所",
        }
        for alias, canonical in aliases.items():
            if alias.casefold() in text.casefold():
                exchange = canonical
                break
        if not exchange:
            with self.tool_executor._get_db() as conn:
                rows = conn.execute(
                    """SELECT name FROM intel_sources
                       WHERE enabled=1 AND source_id LIKE 'exchange_%'"""
                ).fetchall()
            candidates: list[tuple[str, str]] = []
            for row in rows:
                name = str(row["name"] or "")
                variants = {name}
                prefix = re.split(r"(?:大?数据交易所|大?数据交易中心|数据流通交易平台)", name)[0]
                prefix = prefix.rstrip("省市")
                if len(prefix) >= 2:
                    variants.update({
                        f"{prefix}数交所",
                        f"{prefix}交易所",
                        f"{prefix}交易中心",
                    })
                for variant in variants:
                    if len(variant) >= 3:
                        candidates.append((variant, name))
            for variant, canonical in sorted(candidates, key=lambda item: len(item[0]), reverse=True):
                if variant in text:
                    exchange = canonical
                    break
        if not exchange:
            return None
        keyword = "医疗" if any(word in text for word in (
            "医疗", "医药", "健康", "医院", "临床",
        )) else ""
        if not keyword:
            return None
        return {"keyword": keyword, "exchange": exchange}

    def _render_catalog_count(self, args: dict) -> str:
        stats = self.tool_executor.get_platform_stats(**args)
        sample = self.tool_executor.query_datasets(**args, limit=5)
        rows = stats.get("by_exchange") or []
        row = rows[0] if rows else {}
        indexed = int(stats.get("indexed_match_total") or 0)
        advertised = row.get("official_advertised_total")
        deduplicated_total = row.get("deduplicated_product_total")
        complete = bool(stats.get("coverage_complete"))
        if complete and deduplicated_total is not None:
            conclusion = (
                f"**{args['exchange']}在“{args['keyword']}”官方查询口径下共有 "
                f"{int(deduplicated_total)} 条产品（按商品 ID 去重）。**"
            )
        else:
            conclusion = (
                f"**当前结构化索引命中 {indexed} 条，但覆盖尚未完整，"
                "不能把它表述成官网总量。**"
            )
        lines = [
            "## 结论",
            "",
            conclusion,
            "",
            "## 核验口径",
            "",
            "| 项目 | 结果 |",
            "|---|---:|",
            f"| 本地有效明细 | {indexed} |",
            f"| 官网挂牌列表行 | {advertised if advertised is not None else '未取得'} |",
            f"| 按商品 ID 去重 | {deduplicated_total if deduplicated_total is not None else '未取得'} |",
            f"| 完整性 | {'完整，数量一致' if complete else '不完整，禁止称为总数'} |",
            f"| 最近成功同步 | {row.get('last_success_at') or '—'} |",
            f"| 统计范围 | {row.get('official_count_scope') or stats.get('count_scope') or '—'} |",
            "",
            "## 可核验样例",
            "",
            "| 产品 | 供应方 | 官方详情 |",
            "|---|---|---|",
        ]
        for item in sample.get("datasets") or []:
            title = str(item.get("title") or "未命名").replace("|", "｜")
            provider = str(item.get("provider") or "未公开").replace("|", "｜")
            url = str(item.get("source_url") or "")
            detail = f"[打开详情]({url})" if url else "无合格详情页"
            lines.append(f"| {title} | {provider} | {detail} |")
        lines.extend([
            "",
            f"> 本次列表仅展示 {sample.get('returned_count', 0)} 条样例；"
            f"完整命中数为 {sample.get('matched_total', indexed)}，展示条数不参与总数判断。",
        ])
        return "\n".join(lines)

    @staticmethod
    def _needs_exchange_synthesis(user_message: str) -> bool:
        """Use DeepSeek only for judgment beyond a direct evidence lookup."""
        text = str(user_message or "")
        return any(word in text for word in (
            "分析", "比较", "对比", "优先", "建议", "咨询", "商务", "市场",
            "价格", "报价", "怎么做", "如何合作", "机会", "风险", "方案",
        ))

    @staticmethod
    def _render_exchange_search_result(result: dict) -> str:
        """Render evidence deterministically so a lookup cannot be hallucinated."""
        audit = result.get("query_audit") or {}
        coverage = result.get("coverage") or {}
        refresh = result.get("refresh") or {}
        active = result.get("results") or []
        candidates = result.get("status_candidates") or []

        def clean(value: Any, limit: int = 80) -> str:
            return str(value or "—").replace("|", "｜").replace("\n", " ")[:limit]

        def link(item: dict) -> str:
            title = clean(item.get("title"), 70)
            url = str(item.get("source_url") or "").strip()
            return f"[{title}]({url})" if url else title

        if refresh.get("cache_hit"):
            refresh_label = "复用6小时内同主题缓存，未重复联网抓取"
        elif refresh.get("executed"):
            refresh_label = "已按本次语义检索词联网刷新"
        else:
            refresh_label = "本次仅查询现有索引"
        confidence = audit.get("confidence")
        confidence_text = f"{float(confidence):.0%}" if isinstance(confidence, (int, float)) else "—"
        local_terms = "、".join(clean(term, 20) for term in audit.get("local_terms", [])[:12])
        remote_terms = "、".join(clean(term, 20) for term in audit.get("remote_terms", []))
        lines = [
            "## 检索结论",
            "",
            f"系统将问题理解为 **{clean(audit.get('understood_subject'))}**，"
            f"理解置信度 **{confidence_text}**。当前检出 **{len(active)} 条可展示结果**、"
            f"**{len(candidates)} 条状态候选**。{refresh_label}。",
            "",
            f"- 联网检索词：{remote_terms or '—'}",
            f"- 本地扩展词：{local_terms or '—'}",
        ]
        warnings = audit.get("warnings") or []
        if warnings:
            lines.append(f"- 理解提醒：{'；'.join(clean(item, 100) for item in warnings)}")

        lines.extend(["", "## 当前满足挂牌证据规则的结果", ""])
        if active:
            lines.extend([
                "| 产品 | 交易所 / 供应方 | 匹配 | 公开联系 |",
                "|---|---|---|---|",
            ])
            match_labels = {
                "exact": "直接匹配", "strong": "强匹配",
                "alias": "同义词匹配", "broad": "描述候选",
            }
            for item in active[:10]:
                contact = item.get("contact") or {}
                contact_text = clean(contact.get("phone") or contact.get("email") or "未公开", 40)
                exchange_provider = " / ".join(
                    value for value in (
                        clean(item.get("exchange_name"), 28),
                        clean(item.get("provider"), 32),
                    ) if value != "—"
                ) or "—"
                lines.append(
                    f"| {link(item)} | {exchange_provider} | "
                    f"{match_labels.get(item.get('match_level'), clean(item.get('match_level')))} | "
                    f"{contact_text} |"
                )
        else:
            lines.append("当前没有同时满足“官方单商品详情页”和“可交易状态证据”的结果。")

        if candidates:
            lines.extend([
                "",
                "## 状态候选（不作为当前在售结果）",
                "",
                "| 产品 | 供应方 | 当前状态 | 信息源 |",
                "|---|---|---|---|",
            ])
            for item in candidates[:8]:
                lines.append(
                    f"| {clean(item.get('title'), 60)} | {clean(item.get('provider'), 32)} | "
                    f"{clean(item.get('candidate_status_label'), 42)} | {link(item)} |"
                )

        lines.extend([
            "",
            "## 覆盖与可信度",
            "",
            f"- 已登记来源：{coverage.get('registered_exchanges', 0)} 家；"
            f"可结构化检索：{coverage.get('searchable_exchanges', 0)} 家；"
            f"本次实际刷新：{coverage.get('searched_now', 0)} 家。",
            f"- 本次有响应：{coverage.get('successful_now', 0)} 家；"
            f"返回为空：{coverage.get('empty_now', 0)} 家；"
            f"失败：{coverage.get('failed_now', 0)} 家。",
            "- “未检出”只代表当前公开索引和本次可检索范围，不能证明全国不存在。",
        ])
        return "\n".join(lines)

    def _prepare_exchange_search(
        self, session: ChatSession, user_message: str, request_id: str,
    ) -> dict:
        """Execute the deterministic search before synthesis to save one routing call."""
        force_refresh = any(word in user_message for word in ("强制刷新", "立即刷新", "重新抓取"))
        result = self.tool_executor.search_national_exchange_datasets(
            query=user_message,
            high_quality=None,
            refresh=True,
            force_refresh=force_refresh,
            max_pages=3,
            limit=10,
        )
        tool_call_id = f"exchange-search-{request_id[:12]}"
        session.messages.append(ChatMessage(
            role="assistant",
            content="",
            tool_calls=[{
                "id": tool_call_id,
                "type": "function",
                "function": {
                    "name": "search_national_exchange_datasets",
                    "arguments": json.dumps({
                        "query": user_message,
                        "refresh": True,
                        "force_refresh": force_refresh,
                        "max_pages": 3,
                        "limit": 10,
                    }, ensure_ascii=False),
                },
            }],
        ))
        session.messages.append(ChatMessage(
            role="tool",
            name="search_national_exchange_datasets",
            tool_call_id=tool_call_id,
            content=json.dumps(result, ensure_ascii=False),
        ))
        return result

    @staticmethod
    def _report_json_instruction() -> str:
        return (
            "你必须仅输出一个有效 JSON 对象，禁止 Markdown 和额外文字。JSON 必须完整闭合。"
            "结构：{\"executive_summary\":[最多4条短句],\"signals\":[最多8项，每项含 scope、topic、"
            "title、date、source、url、impact],\"opportunities\":[最多3项，每项含 title、reason、action、"
            "source_url],\"actions\":[最多3条],\"data_gaps\":[最多3条]}。"
            "只使用工具结果中的事实和URL；国内与全球均至少保留一项（数据确实为空时说明为空）。"
            "每个字段用短句，宁可减少条目也必须保证所有五个栏目存在并完整结束。"
        )

    @staticmethod
    def _finite_number(value: Any) -> float | None:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if math.isfinite(number) else None

    @staticmethod
    def _industry_visualizations(briefing: dict) -> list[dict]:
        charts: list[dict] = []
        category_policy = VISUALIZATION_POLICY["category_bar"]
        signal_rows = []
        for item in briefing.get("signals") or []:
            count = ChatService._finite_number(item.get("count"))
            name = str(item.get("name") or "").strip()
            if name and count is not None and count > 0:
                signal_rows.append((name[:24], int(count)))
        sample_size = int(briefing.get("analyzed_news_count") or 0)
        alert_count = int((briefing.get("open_alerts") or {}).get("count") or 0)
        if (
            len(signal_rows) >= category_policy["minimum_categories"]
            and sum(value for _, value in signal_rows) >= category_policy["minimum_total"]
            and sample_size >= category_policy["minimum_sample_size"]
        ):
            signal_rows = signal_rows[:VISUALIZATION_POLICY["max_points_per_chart"]]
            charts.append({
                "version": 1,
                "type": "bar",
                "title": "产业信号强度",
                "subtitle": f"最新 {sample_size} 条样本，主题之间可能重叠",
                "unit": "条",
                "labels": [name for name, _ in signal_rows],
                "values": [value for _, value in signal_rows],
                "sample_size": sample_size,
                "status": "warning" if alert_count else "verified",
                "footnote": (
                    f"当前仍有 {alert_count} 个开放采集告警，图表用于发现方向，不替代来源核验。"
                    if alert_count else "数据来自平台近7日产业简报样本。"
                ),
                "basis": (
                    f"自动触发：{len(signal_rows)}个分类，合计{sum(value for _, value in signal_rows)}条，"
                    f"样本{sample_size}条。"
                ),
            })

        line_policy = VISUALIZATION_POLICY["time_line"]
        daily_rows = []
        for item in briefing.get("daily_counts") or []:
            value = ChatService._finite_number(item.get("count"))
            date = str(item.get("date") or "").strip()
            if date and value is not None and value >= 0:
                daily_rows.append((date[:10], int(value)))
        daily_rows = daily_rows[-VISUALIZATION_POLICY["max_points_per_chart"]:]
        if (
            len(daily_rows) >= line_policy["minimum_periods"]
            and sum(value for _, value in daily_rows) >= line_policy["minimum_total"]
        ):
            charts.append({
                "version": 1,
                "type": "line",
                "title": "资讯收录趋势",
                "subtitle": f"近 {len(daily_rows)} 个自然日",
                "unit": "条",
                "labels": [date[5:] for date, _ in daily_rows],
                "values": [value for _, value in daily_rows],
                "status": "warning" if alert_count else "verified",
                "footnote": "优先按来源发布时间归日，缺失时使用抓取时间；采集波动可能影响单日数量。",
                "basis": (
                    f"自动触发：{len(daily_rows)}个时间点，合计"
                    f"{sum(value for _, value in daily_rows)}条。"
                ),
            })
        return charts[:VISUALIZATION_POLICY["max_charts_per_answer"]]

    @staticmethod
    def _price_visualizations(tool_results: list[ChatMessage]) -> list[dict]:
        candidates: list[tuple[int, dict, str]] = []
        for message in tool_results:
            if message.name not in {"review_dataset_quote", "benchmark_dataset_price"}:
                continue
            try:
                payload = json.loads(message.content or "{}")
            except json.JSONDecodeError:
                continue
            priority = 0 if message.name == "review_dataset_quote" else 1
            candidates.append((priority, payload, message.name))

        for _, payload, tool_name in sorted(candidates, key=lambda item: item[0]):
            benchmark = payload.get("benchmark") if tool_name == "review_dataset_quote" else payload
            benchmark = benchmark if isinstance(benchmark, dict) else {}
            reference = benchmark.get("reference") or {}
            low = ChatService._finite_number(reference.get("low_p25"))
            median = ChatService._finite_number(reference.get("median_p50"))
            high = ChatService._finite_number(reference.get("high_p75"))
            evidence_count = int(benchmark.get("eligible_count") or 0)
            source_count = int(benchmark.get("distinct_sources") or 0)
            price_policy = VISUALIZATION_POLICY["price_range"]
            if (
                benchmark.get("status") != "usable"
                or None in (low, median, high)
                or not (0 <= low <= median <= high)
                or evidence_count < price_policy["minimum_evidence"]
                or source_count < price_policy["minimum_distinct_sources"]
            ):
                continue
            quote = (
                ChatService._finite_number(payload.get("quote_unit_price"))
                if tool_name == "review_dataset_quote" else None
            )
            confidence = str(benchmark.get("confidence") or "unknown")
            confidence_labels = {"high": "高", "medium": "中", "low": "低"}
            unit_label = str(reference.get("unit_label") or reference.get("unit") or "单位")
            currency = str(reference.get("currency") or "CNY")
            return [{
                "version": 1,
                "type": "price_range",
                "title": "报价与市场参考区间" if quote is not None else "市场单位价格参考区间",
                "subtitle": (
                    f"{evidence_count}个可比观察 · {source_count}个独立来源 · "
                    f"{confidence_labels.get(confidence, '待核验')}置信度"
                ),
                "unit": f"{currency}/{unit_label}",
                "status": "verified" if confidence == "high" else "warning",
                "data": {
                    "low": low,
                    "median": median,
                    "high": high,
                    "quote": quote,
                    "quote_label": str(payload.get("role_label") or "当前报价"),
                },
                "evidence_count": evidence_count,
                "source_count": source_count,
                "footnote": "区间为可比证据的P25/P50/P75，不等同于全国统一市场价。",
                "basis": (
                    f"自动触发：{evidence_count}个可比观察、{source_count}个独立来源；"
                    f"最低门槛为{price_policy['minimum_evidence']}个观察和"
                    f"{price_policy['minimum_distinct_sources']}个来源。"
                ),
            }]
        return []

    @staticmethod
    def _visualization_markdown(charts: list[dict], include_heading: bool = True) -> str:
        if not charts:
            return ""
        lines = ["", "## 自动可视化", ""] if include_heading else [""]
        for chart in charts[:VISUALIZATION_POLICY["max_charts_per_answer"]]:
            lines.extend([
                "```agent-chart",
                json.dumps(chart, ensure_ascii=False, separators=(",", ":")),
                "```",
                "",
            ])
        return "\n".join(lines).rstrip()

    @staticmethod
    def _report_fallback(payload: dict) -> dict:
        briefing = payload.get("briefing") or {}
        opportunities = (payload.get("top_opportunities") or {}).get("data") or []
        signals = briefing.get("signals") or []
        signal_rows = []
        for signal in signals:
            examples = signal.get("examples") or []
            if examples:
                for example in examples[:2]:
                    signal_rows.append({
                        "scope": "全球" if example.get("scope") == "global" else "国内",
                        "topic": signal.get("name") or example.get("topic") or "产业动态",
                        "title": example.get("title") or "未命名信号",
                        "date": example.get("published_at") or example.get("source_updated_at") or example.get("captured_at") or "待核验",
                        "source": example.get("source_name") or example.get("publisher") or "待核验",
                        "url": example.get("url") or "",
                        "impact": f"该主题在分析样本中出现 {signal.get('count', 0)} 条，建议结合原文评估商务相关性。",
                    })
            elif len(signal_rows) < 8:
                signal_rows.append({
                    "scope": "国内/全球", "topic": signal.get("name") or "产业动态",
                    "title": f"近7日识别 {signal.get('count', 0)} 条相关信号",
                    "date": "统计周期内", "source": "平台聚合统计", "url": "",
                    "impact": "暂无可展示的代表性原文，需继续补充来源。",
                })
            if len(signal_rows) >= 8:
                break

        alert_info = briefing.get("open_alerts") or {}
        gaps = [item.get("title") or item.get("message") for item in alert_info.get("examples", []) if item]
        if not gaps:
            gaps = ["缺少明确发布时间或原文证据的条目不得进入正式咨询报告。"]
        ranked_topics = [
            f"{item.get('name')}（{item.get('count', 0)}条）"
            for item in signals[:3]
            if item.get("name")
        ]
        topic_summary = (
            f"样本中主要主题为{'、'.join(ranked_topics)}，应优先核验其中带原文和发布时间的商务信号。"
            if ranked_topics else
            "当前样本尚未形成稳定主题分布，应先恢复来源覆盖与发布时间可信度。"
        )
        return {
            "executive_summary": [
                f"近7日共收录 {briefing.get('news_count', 0)} 条资讯，分析最新 {briefing.get('analyzed_news_count', 0)} 条样本。",
                topic_summary,
                f"当前存在 {alert_info.get('count', 0)} 个开放采集告警，正式商务判断前应先核验来源。",
            ],
            "signals": signal_rows[:8],
            "opportunities": [
                {
                    "title": item.get("title") or "未命名机会",
                    "reason": item.get("rationale") or f"平台机会评分 {item.get('score', 0)}。",
                    "action": item.get("recommended_action") or "核验原文并分配负责人。",
                    "source_url": item.get("source_url") or "",
                }
                for item in opportunities[:3]
            ] or [{"title": "暂无已核验高分机会", "reason": "当前筛选结果为空。", "action": "扩大来源并复查采集状态。", "source_url": ""}],
            "actions": (briefing.get("recommendations") or ["核验来源链接、发布时间和原始快照。"])[0:3],
            "data_gaps": gaps[:3],
        }

    @staticmethod
    def _render_industry_report(data: dict, fallback: dict, payload: dict) -> str:
        def section(name: str, maximum: int) -> list:
            value = data.get(name)
            return value[:maximum] if isinstance(value, list) and value else fallback[name][:maximum]

        def clean(value: Any, limit: int = 240) -> str:
            return " ".join(str(value or "").replace("|", "｜").split())[:limit]

        allowed_urls: set[str] = set()
        briefing = payload.get("briefing") or {}
        for signal in briefing.get("signals") or []:
            for example in signal.get("examples") or []:
                if str(example.get("url") or "").startswith(("http://", "https://")):
                    allowed_urls.add(str(example["url"]))
        for item in (payload.get("top_opportunities") or {}).get("data") or []:
            if str(item.get("source_url") or "").startswith(("http://", "https://")):
                allowed_urls.add(str(item["source_url"]))

        summary = [clean(item, 180) for item in section("executive_summary", 4)]
        signals = [item for item in section("signals", 8) if isinstance(item, dict)]
        opportunities = [item for item in section("opportunities", 3) if isinstance(item, dict)]
        actions = [clean(item, 180) for item in section("actions", 3)]
        gaps = [clean(item, 180) for item in section("data_gaps", 3)]

        news_count = int(briefing.get("news_count") or 0)
        sample_count = int(briefing.get("analyzed_news_count") or 0)
        alert_count = int((briefing.get("open_alerts") or {}).get("count") or 0)
        lines = [
            "## 执行摘要",
            f"> 数据窗口：近7日 · 收录资讯：**{news_count}条** · 分析样本：**{sample_count}条** · 开放告警：**{alert_count}个**",
            "",
            *[f"- {item}" for item in summary],
            "",
            "## 国内 / 全球关键信号",
            "| 区域 / 主题 | 关键信号 | 发布时间 / 来源 | 商务判断 |",
            "|---|---|---|---|",
        ]
        for item in signals:
            url = str(item.get("url") or "")
            source = clean(item.get("source") or "待核验", 80)
            source_text = f"[{source}]({url})" if url in allowed_urls else source
            lines.append(
                f"| **{clean(item.get('scope') or '待分类', 20)}** · {clean(item.get('topic') or '产业动态', 30)} | "
                f"{clean(item.get('title') or '未命名信号', 100)} | "
                f"{clean(item.get('date') or '待核验', 40)} · {source_text} | "
                f"{clean(item.get('impact') or '需结合原文评估', 140)} |"
            )

        lines.extend([
            "",
            "## 值得跟进的机会",
            "| 优先级 | 机会与依据 | 建议动作 |",
            "|---|---|---|",
        ])
        for index, item in enumerate(opportunities, 1):
            url = str(item.get("source_url") or "")
            title = clean(item.get("title") or "未命名机会", 120)
            title_text = f"[{title}]({url})" if url in allowed_urls else title
            lines.append(
                f"| P{index} | **{title_text}**：{clean(item.get('reason') or '需进一步判断', 180)} | "
                f"{clean(item.get('action') or '核验原文并分配负责人', 180)} |"
            )

        lines.extend([
            "",
            "## 未来7天行动",
            *[f"{index}. {item}" for index, item in enumerate(actions, 1)],
            "",
            "## 待核验与数据缺口",
            *[f"- {item}" for item in gaps],
        ])
        chart_markdown = ChatService._visualization_markdown(
            ChatService._industry_visualizations(briefing),
        )
        if chart_markdown:
            lines.extend(["", chart_markdown])
        lines.extend([
            "",
            f"*数据更新时间：{clean(briefing.get('generated_at') or datetime.now(timezone.utc).isoformat(), 50)}。AI 摘要用于初筛，正式判断请打开来源原文。*",
        ])
        return "\n".join(lines)

    def _generate_industry_report(
        self, session: ChatSession, session_id: str, request_id: str,
        mode: str, output_limit: int, runtime_options: Optional[dict] = None,
    ) -> tuple[str, str, Any, str]:
        briefing = self.tool_executor.get_industry_briefing(hours=168)
        opportunities = self.tool_executor.query_business_opportunities(min_score=60, limit=3)
        briefing_for_model = dict(briefing)
        # Signal examples already contain the representative evidence; sending the
        # separate latest list would duplicate context and waste input tokens.
        briefing_for_model.pop("latest", None)
        briefing_for_model.pop("daily_counts", None)
        model_payload = {"briefing": briefing_for_model, "top_opportunities": opportunities}
        render_payload = {"briefing": briefing, "top_opportunities": opportunities}
        tool_call_id = f"briefing-{request_id[:12]}"
        session.messages.append(ChatMessage(
            role="assistant", content="",
            tool_calls=[{
                "id": tool_call_id, "type": "function",
                "function": {"name": "get_industry_briefing", "arguments": '{"hours":168}'},
            }],
        ))
        session.messages.append(ChatMessage(
            role="tool", name="get_industry_briefing", tool_call_id=tool_call_id,
            content=json.dumps(model_payload, ensure_ascii=False),
        ))
        messages = self._api_messages(session.messages)
        messages.insert(1, {"role": "system", "content": self._report_json_instruction()})
        response, model = self._call_deepseek(
            messages, session_id=session_id, request_id=request_id,
            purpose="industry_briefing_json", mode=mode, stream=False, tools=None,
            max_output_tokens=output_limit, json_mode=True,
            runtime_options=runtime_options,
        )
        raw = response.choices[0].message.content or "{}"
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.startswith("json"):
                raw = raw[4:].lstrip()
        fallback = self._report_fallback(render_payload)
        try:
            structured = json.loads(raw)
            if not isinstance(structured, dict):
                structured = fallback
        except json.JSONDecodeError:
            structured = fallback
        markdown = self._render_industry_report(structured, fallback, render_payload)
        return markdown, model, getattr(response, "usage", None), response.choices[0].finish_reason or ""

    def _handle_tool_calls(self, tool_calls: List[dict]) -> List[ChatMessage]:
        """处理工具调用，返回工具结果消息"""
        results = []
        for tc in tool_calls:
            func = tc.get("function", {})
            name = func.get("name", "")
            try:
                args = json.loads(func.get("arguments", "{}"))
            except json.JSONDecodeError:
                args = {}

            # 执行工具
            result = self.tool_executor.execute(name, args)
            results.append(ChatMessage(
                role="tool",
                content=json.dumps(result, ensure_ascii=False),
                tool_call_id=tc.get("id"),
                name=name,
            ))
        return results

    def _consume_stream(self, response) -> Generator[str, None, tuple[str, list[dict], str, Any]]:
        """Yield content SSE chunks and return accumulated metadata."""
        content = ""
        finish_reason = ""
        usage = None
        tool_calls_buffer: Dict[str, dict] = {}
        for chunk in response:
            if getattr(chunk, "usage", None) is not None:
                usage = chunk.usage
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            choice = choices[0]
            delta = choice.delta
            if getattr(delta, "tool_calls", None):
                for tc in delta.tool_calls:
                    # The id is commonly present only in the first SSE chunk;
                    # index is the stable key across all argument fragments.
                    tc_index = getattr(tc, "index", None)
                    tc_key = str(tc_index if tc_index is not None else tc.id)
                    if tc_key not in tool_calls_buffer:
                        tool_calls_buffer[tc_key] = {"id": tc.id or tc_key, "function": {"name": "", "arguments": ""}}
                    elif tc.id:
                        tool_calls_buffer[tc_key]["id"] = tc.id
                    if tc.function:
                        if tc.function.name:
                            tool_calls_buffer[tc_key]["function"]["name"] = tc.function.name
                        if tc.function.arguments:
                            tool_calls_buffer[tc_key]["function"]["arguments"] += tc.function.arguments
            if getattr(delta, "content", None):
                content += delta.content
                yield f"data: {json.dumps({'type': 'content', 'content': delta.content}, ensure_ascii=False)}\n\n"
            if choice.finish_reason:
                finish_reason = choice.finish_reason
        return content, list(tool_calls_buffer.values()), finish_reason, usage

    @staticmethod
    def _sdk_tool_calls(tool_calls: Any) -> list[dict]:
        return [
            {
                "id": tc.id,
                "function": {"name": tc.function.name, "arguments": tc.function.arguments},
            }
            for tc in (tool_calls or [])
        ]

    def chat(
        self, session_id: str, user_message: str, stream: bool = False,
        mode: str = "standard", model: Optional[str] = None,
        thinking: Optional[str] = None, reasoning_effort: str = "high",
        temperature: float = 0.2, max_output_tokens: Optional[int] = None,
    ) -> Generator[str, None, None]:
        """
        发送消息并获取回复

        Args:
            session_id: 会话ID
            user_message: 用户消息
            stream: 是否流式输出
            mode: standard（省额度）或 deep（深度分析）

        Yields:
            流式输出时：SSE 格式的字符串片段
            非流式时：完整的 JSON 字符串
        """
        mode = "deep" if mode == "deep" else "standard"
        runtime_options = self._runtime_options(
            user_message, mode, model, thinking, reasoning_effort,
            temperature, max_output_tokens,
        )
        session = self.get_session(session_id)
        if not session:
            # 自动创建会话
            self.create_session(session_id)
            session = self.get_session(session_id)

        prior_user_count = sum(1 for message in session.messages if message.role == "user")
        session.messages.append(ChatMessage(role="user", content=user_message))
        session.updated_at = datetime.now().isoformat()

        data_version = self.usage_store.data_version()
        runtime_key = ":".join([
            mode, runtime_options["model"], runtime_options["thinking"],
            runtime_options["reasoning_effort"],
            str(runtime_options["temperature"]),
            str(runtime_options["max_output_tokens"]),
        ])
        cache_key = self.usage_store.make_cache_key(
            user_message, runtime_key, data_version,
        )
        if prior_user_count == 0:
            cached = self.usage_store.get_cache(cache_key, data_version)
            if cached:
                session.messages.append(ChatMessage(role="assistant", content=cached))
                if stream:
                    yield f"data: {json.dumps({'type': 'content', 'content': cached, 'cached': True}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    yield json.dumps({"type": "message", "content": cached, "session_id": session_id, "cached": True}, ensure_ascii=False)
                return

        request_id = uuid.uuid4().hex
        attempted_model = runtime_options["model"]
        output_limit = runtime_options["max_output_tokens"]
        try:
            count_args = self._catalog_count_args(user_message)
            if count_args:
                final_content = self._render_catalog_count(count_args)
                session.messages.append(ChatMessage(role="assistant", content=final_content))
                if prior_user_count == 0:
                    self.usage_store.put_cache(
                        cache_key, data_version, final_content, "deterministic-catalog-count",
                    )
                if stream:
                    yield f"data: {json.dumps({'type': 'content', 'content': final_content, 'deterministic': True}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    yield json.dumps({
                        "type": "message", "content": final_content,
                        "session_id": session_id,
                        "model": "deterministic-catalog-count",
                        "deterministic": True,
                    }, ensure_ascii=False)
                return

            if self._is_industry_report_request(user_message):
                report, report_model, report_usage, report_finish = self._generate_industry_report(
                    session, session_id, request_id, mode, output_limit,
                    runtime_options=runtime_options,
                )
                self._record_usage(
                    request_id=request_id, session_id=session_id, purpose="industry_briefing_json",
                    mode=mode, model=report_model, usage=report_usage,
                )
                # Even if the JSON generation hits its limit, rendering falls back to a
                # complete deterministic five-section report instead of partial prose.
                session.messages.append(ChatMessage(role="assistant", content=report))
                self._compact_tool_traces(session)
                if prior_user_count == 0:
                    self.usage_store.put_cache(cache_key, data_version, report, report_model)
                if stream:
                    yield f"data: {json.dumps({'type': 'content', 'content': report, 'structured_report': True}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    yield json.dumps({
                        "type": "message", "content": report, "session_id": session_id,
                        "structured_report": True, "model_finish_reason": report_finish,
                    }, ensure_ascii=False)
                return

            if self._is_exchange_search_request(user_message):
                search_result = self._prepare_exchange_search(
                    session, user_message, request_id,
                )
                if not self._needs_exchange_synthesis(user_message):
                    final_content = self._render_exchange_search_result(search_result)
                    session.messages.append(ChatMessage(role="assistant", content=final_content))
                    self._compact_tool_traces(session)
                    if prior_user_count == 0:
                        self.usage_store.put_cache(
                            cache_key, data_version, final_content, "deterministic-evidence",
                        )
                    if stream:
                        yield f"data: {json.dumps({'type': 'tool_calls', 'tools': ['search_national_exchange_datasets']}, ensure_ascii=False)}\n\n"
                        yield f"data: {json.dumps({'type': 'content', 'content': final_content, 'deterministic': True}, ensure_ascii=False)}\n\n"
                        yield "data: [DONE]\n\n"
                    else:
                        yield json.dumps({
                            "type": "message",
                            "content": final_content,
                            "session_id": session_id,
                            "tool": "search_national_exchange_datasets",
                            "model": "deterministic-evidence",
                            "deterministic": True,
                        }, ensure_ascii=False)
                    return
                response, model = self._call_deepseek(
                    self._api_messages(session.messages),
                    session_id=session_id,
                    request_id=request_id,
                    purpose="synthesize_exchange_search",
                    mode=mode,
                    stream=stream,
                    tools=None,
                    max_output_tokens=output_limit,
                    runtime_options=runtime_options,
                )
                if stream:
                    yield f"data: {json.dumps({'type': 'tool_calls', 'tools': ['search_national_exchange_datasets']}, ensure_ascii=False)}\n\n"
                    final_content, _, final_finish, usage = yield from self._consume_stream(response)
                else:
                    final_content = response.choices[0].message.content or ""
                    final_finish = response.choices[0].finish_reason or ""
                    usage = getattr(response, "usage", None)
                self._record_usage(
                    request_id=request_id,
                    session_id=session_id,
                    purpose="synthesize_exchange_search",
                    mode=mode,
                    model=model,
                    usage=usage,
                )
                final_content, notice = self._append_length_notice(final_content, final_finish)
                session.messages.append(ChatMessage(role="assistant", content=final_content))
                self._compact_tool_traces(session)
                if prior_user_count == 0:
                    self.usage_store.put_cache(cache_key, data_version, final_content, model)
                if stream:
                    if notice:
                        yield f"data: {json.dumps({'type': 'content', 'content': notice, 'truncated': True}, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    yield json.dumps({
                        "type": "message",
                        "content": final_content,
                        "session_id": session_id,
                        "tool": "search_national_exchange_datasets",
                        "model": model,
                    }, ensure_ascii=False)
                return

            response, model = self._call_deepseek(
                self._api_messages(session.messages), session_id=session_id, request_id=request_id,
                purpose="route_and_answer", mode=mode, stream=stream, tools=TOOLS,
                max_output_tokens=output_limit,
                runtime_options=runtime_options,
            )

            if stream:
                assistant_content, tool_calls, finish, usage = yield from self._consume_stream(response)
                self._record_usage(request_id=request_id, session_id=session_id, purpose="route_and_answer",
                                   mode=mode, model=model, usage=usage)
                final_content = assistant_content
                final_finish = finish
                visualizations: list[dict] = []
                if finish == "tool_calls" and tool_calls:
                    yield f"data: {json.dumps({'type': 'tool_calls', 'tools': [tc['function']['name'] for tc in tool_calls]}, ensure_ascii=False)}\n\n"
                    tool_results = self._handle_tool_calls(tool_calls)
                    visualizations = self._price_visualizations(tool_results)
                    session.messages.append(ChatMessage(
                        role="assistant", content=assistant_content,
                        tool_calls=[{"id": tc.get("id", ""), "type": "function", "function": tc["function"]}
                                    for tc in tool_calls],
                    ))
                    session.messages.extend(tool_results)
                    response_2, model_2 = self._call_deepseek(
                        self._api_messages(session.messages), session_id=session_id, request_id=request_id,
                        purpose="synthesize_tool_results", mode=mode, stream=True, tools=None,
                        max_output_tokens=output_limit,
                        runtime_options=runtime_options,
                    )
                    final_content, _, final_finish, usage_2 = yield from self._consume_stream(response_2)
                    self._record_usage(request_id=request_id, session_id=session_id, purpose="synthesize_tool_results",
                                       mode=mode, model=model_2, usage=usage_2)
                chart_markdown = self._visualization_markdown(visualizations)
                if chart_markdown:
                    chart_chunk = "\n" + chart_markdown
                    final_content = final_content.rstrip() + chart_chunk
                    yield f"data: {json.dumps({'type': 'content', 'content': chart_chunk, 'visualization': True}, ensure_ascii=False)}\n\n"
                final_content, notice = self._append_length_notice(final_content, final_finish)
                if notice:
                    yield f"data: {json.dumps({'type': 'content', 'content': notice, 'truncated': True}, ensure_ascii=False)}\n\n"
                if final_content:
                    session.messages.append(ChatMessage(role="assistant", content=final_content))
                    if prior_user_count == 0:
                        self.usage_store.put_cache(cache_key, data_version, final_content, model)
                self._compact_tool_traces(session)
                yield "data: [DONE]\n\n"
                return

            msg = response.choices[0].message
            final_finish = response.choices[0].finish_reason or ""
            self._record_usage(request_id=request_id, session_id=session_id, purpose="route_and_answer",
                               mode=mode, model=model, usage=getattr(response, "usage", None))
            final_content = msg.content or ""
            sdk_tool_calls = self._sdk_tool_calls(msg.tool_calls)
            visualizations: list[dict] = []
            if sdk_tool_calls:
                tool_results = self._handle_tool_calls(sdk_tool_calls)
                visualizations = self._price_visualizations(tool_results)
                session.messages.append(ChatMessage(
                    role="assistant", content=final_content,
                    tool_calls=[{"id": tc["id"], "type": "function", "function": tc["function"]}
                                for tc in sdk_tool_calls],
                ))
                session.messages.extend(tool_results)
                response_2, model_2 = self._call_deepseek(
                    self._api_messages(session.messages), session_id=session_id, request_id=request_id,
                    purpose="synthesize_tool_results", mode=mode, stream=False, tools=None,
                    max_output_tokens=output_limit,
                    runtime_options=runtime_options,
                )
                self._record_usage(request_id=request_id, session_id=session_id, purpose="synthesize_tool_results",
                                   mode=mode, model=model_2, usage=getattr(response_2, "usage", None))
                final_content = response_2.choices[0].message.content or ""
                final_finish = response_2.choices[0].finish_reason or ""
            chart_markdown = self._visualization_markdown(visualizations)
            if chart_markdown:
                final_content = final_content.rstrip() + "\n" + chart_markdown
            final_content, _ = self._append_length_notice(final_content, final_finish)
            session.messages.append(ChatMessage(role="assistant", content=final_content))
            self._compact_tool_traces(session)
            if prior_user_count == 0 and final_content:
                self.usage_store.put_cache(cache_key, data_version, final_content, model)
            yield json.dumps({"type": "message", "content": final_content, "session_id": session_id}, ensure_ascii=False)
            return

        except BudgetExceeded as exc:
            error_msg = str(exc)
            self._compact_tool_traces(session)
            self._record_usage(request_id=request_id, session_id=session_id, purpose="budget_guard",
                               mode=mode, model=attempted_model, status="blocked", error=error_msg)
        except Exception as exc:
            raw_error = str(exc)
            self._compact_tool_traces(session)
            lowered = raw_error.lower()
            if "尚未配置" in raw_error:
                error_msg = "DeepSeek API Key 尚未配置，请点击右上角“设置”添加新密钥。"
            elif "authentication" in lowered or "api key" in lowered or "401" in lowered:
                error_msg = "DeepSeek API Key 无效或已失效，请点击右上角“设置”更换密钥。"
            else:
                error_msg = f"调用 DeepSeek 服务失败：{raw_error}"
            self._record_usage(request_id=request_id, session_id=session_id, purpose="api_error",
                               mode=mode, model=attempted_model, status="error", error=raw_error)

        if stream:
            yield f"data: {json.dumps({'type': 'error', 'content': error_msg}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        else:
            yield json.dumps({"type": "error", "content": error_msg}, ensure_ascii=False)

    def get_history(self, session_id: str) -> List[dict]:
        """获取会话历史（排除 system prompt）"""
        session = self.get_session(session_id)
        if not session:
            return []
        return [
            {"role": m.role, "content": m.content, "timestamp": m.timestamp}
            for m in session.messages
            if m.role in ("user", "assistant")
        ]

    def clear_history(self, session_id: str) -> bool:
        """清空会话历史（保留 system prompt）"""
        session = self.get_session(session_id)
        if not session:
            return False
        system_msgs = [m for m in session.messages if m.role == "system"]
        session.messages = system_msgs
        session.updated_at = datetime.now().isoformat()
        return True

    def list_sessions(self) -> List[dict]:
        """列出所有会话"""
        return [
            {
                "session_id": sid,
                "message_count": len([m for m in s.messages if m.role in ("user", "assistant")]),
                "created_at": s.created_at,
                "updated_at": s.updated_at,
            }
            for sid, s in self.sessions.items()
        ]


# 全局单例
_chat_service: Optional[ChatService] = None


def get_chat_service() -> ChatService:
    """获取全局对话服务实例"""
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service
