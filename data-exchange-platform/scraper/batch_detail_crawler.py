"""
智能批量详情抓取引擎 (Intelligent Batch Detail Crawler)

核心能力：
1. 智能调度 — 集成 ISDE 决策引擎，批量抓取前获取决策建议
2. 并发控制 — 自适应限流、指数退避重试、反爬检测
3. LLM 辅助解析 — 当页面结构复杂时，用 Kimi API 提取结构化数据
4. 进度追踪 — 与 crawl_jobs 表深度集成，实时更新任务状态
5. 策略学习 — 记录成功/失败模式，自动优化抓取策略

用法：
    from scraper.batch_detail_crawler import BatchDetailCrawler
    crawler = BatchDetailCrawler(db_path)
    job_id = await crawler.start_batch_job([
        {"exchange_id": "bjidex", "product_ids": ["5549", "4167"]},
        {"exchange_id": "gde_guangzhou", "product_ids": ["xxx"]},
    ])
    # 查询进度
    status = crawler.get_job_status(job_id)
"""

import asyncio
import json
import os
import random
import sqlite3
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

# 将项目根目录加入路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scraper import get_scraper, SCRAPER_REGISTRY
from scraper.base import BaseScraper, DatasetItem, parse_price, parse_data_count, normalize_medical_subcategory
from scraper.stealth import StealthClient, detect_framework


# ---------------------------------------------------------------------------
# 配置常量
# ---------------------------------------------------------------------------
KIMI_API_KEY = os.environ.get("KIMI_API_KEY", "")
KIMI_BASE_URL = os.environ.get("KIMI_BASE_URL", "https://api.moonshot.cn/v1")
KIMI_MODEL = os.environ.get("KIMI_MODEL", "moonshot-v1-8k")

DEFAULT_MAX_WORKERS = 4
DEFAULT_DELAY_BASE = 1.0          # 基础延迟(秒)
DEFAULT_DELAY_JITTER = 0.5        # 随机抖动(秒)
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BACKOFF_BASE = 2.0  # 指数退避基数

# 反爬检测关键词
ANTI_CRAWL_KEYWORDS = ["403", "captcha", "blocked", "timeout", "验证", "验证码",
                       "访问受限", "请求过于频繁", "IP被封", "Forbidden",
                       "Access Denied", "502", "503", "空页面"]


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

@dataclass
class CrawlTask:
    """单个抓取任务"""
    exchange_id: str
    product_id: str
    status: str = "pending"   # pending / running / success / failed / retrying
    result: Optional[DatasetItem] = None
    error: str = ""
    retry_count: int = 0
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    used_llm: bool = False
    strategy: str = "default"

    def to_dict(self) -> dict:
        return {
            "exchange_id": self.exchange_id,
            "product_id": self.product_id,
            "status": self.status,
            "error": self.error,
            "retry_count": self.retry_count,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "used_llm": self.used_llm,
            "strategy": self.strategy,
            "title": self.result.title if self.result else "",
        }


@dataclass
class BatchJobConfig:
    """批量任务配置"""
    max_workers: int = DEFAULT_MAX_WORKERS
    delay_base: float = DEFAULT_DELAY_BASE
    delay_jitter: float = DEFAULT_DELAY_JITTER
    max_retries: int = DEFAULT_MAX_RETRIES
    retry_backoff_base: float = DEFAULT_RETRY_BACKOFF_BASE
    use_llm_fallback: bool = True       # 当常规抓取失败时是否尝试 LLM
    use_isde_decision: bool = True      # 是否使用 ISDE 决策引擎
    adaptive_rate_limit: bool = True    # 是否启用自适应限流
    save_history: bool = True           # 是否保存到 datasets_history
    priority_exchanges: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# LLM 解析器 (Kimi API)
# ---------------------------------------------------------------------------

class LLMDetailParser:
    """使用 Kimi API 从复杂 HTML 中提取结构化数据集信息"""

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or KIMI_API_KEY
        self.base_url = base_url or KIMI_BASE_URL
        self.model = model or KIMI_MODEL
        self._client = None

    def _get_client(self):
        """延迟初始化 OpenAI 客户端"""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            except ImportError:
                raise ImportError("openai package is required for LLM parsing. Install: pip install openai")
        return self._client

    def parse_html(self, html: str, exchange_name: str = "", product_id: str = "", url: str = "") -> Optional[DatasetItem]:
        """
        将 HTML 内容发送给 Kimi API，提取结构化数据。
        适用于页面结构复杂、常规解析失败的情况。
        """
        if not self.api_key:
            return None

        # 截断 HTML 避免超出 token 限制
        max_html_len = 8000
        html_truncated = html[:max_html_len] if len(html) > max_html_len else html

        system_prompt = (
            "你是一个专业的数据提取助手。你的任务是从数据交易所的产品详情页 HTML 中"
            "提取结构化信息，并以 JSON 格式返回。只返回 JSON，不要任何解释。"
        )

        user_prompt = f"""
请从以下 {exchange_name} 数据产品详情页 HTML 中提取信息，返回严格 JSON：

产品ID: {product_id}
URL: {url}

HTML 内容（已截断）：
```html
{html_truncated}
```

请提取以下字段，返回 JSON：
{{
    "title": "产品标题",
    "provider": "数据提供方/服务商",
    "category": "产品类型，如数据集/数据服务/数据API/算法模型/数据报告/数据工具",
    "price_raw": "原始价格字符串，如 30000元、面议、免费",
    "data_count": "数据量描述，如 10万条、1000张",
    "storage_size": "存储大小",
    "update_frequency": "更新频率，如每日/每周/每月",
    "release_date": "发布日期，YYYY-MM-DD 格式",
    "description": "产品描述，最多500字",
    "application": "应用场景",
    "fields": "数据字段说明，JSON 字符串或普通文本",
    "blockchain_hash": "区块链存证编号",
    "contact_phone": "联系电话",
    "contact_email": "联系邮箱",
    "is_medical": 1 或 0  // 是否与医疗相关
}}

如果某个字段无法找到，使用空字符串 "" 或 null。只返回 JSON，不要 markdown 代码块标记。
"""

        try:
            client = self._get_client()
            resp = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=2000,
            )
            content = resp.choices[0].message.content.strip()
            # 去除可能的 markdown 代码块
            content = content.removeprefix("```json").removeprefix("```")
            content = content.removesuffix("```").strip()
            data = json.loads(content)
            return self._build_item(data, product_id, url)
        except Exception as e:
            print(f"[LLMParser] Error parsing {product_id}: {e}")
            return None

    def _build_item(self, data: dict, product_id: str, url: str) -> DatasetItem:
        """从 LLM 返回的 JSON 构建 DatasetItem"""
        price_raw = data.get("price_raw", "面议")
        price_type, price_value, price_unit, price_raw_norm = parse_price(price_raw)
        data_count = data.get("data_count", "")
        count_text, count_min, count_max = parse_data_count(data_count)
        title = data.get("title", "")
        description = data.get("description", "")
        subcategory = normalize_medical_subcategory(title + " " + description)

        return DatasetItem(
            product_id=product_id,
            title=title,
            provider=data.get("provider", ""),
            category=data.get("category", ""),
            subcategory=subcategory,
            price_type=price_type,
            price_value=price_value,
            price_unit=price_unit,
            price_raw=price_raw_norm or price_raw,
            data_count=count_text,
            data_count_min=count_min,
            data_count_max=count_max,
            storage_size=data.get("storage_size", ""),
            update_frequency=data.get("update_frequency", ""),
            release_date=data.get("release_date", ""),
            description=description,
            application=data.get("application", ""),
            fields=json.dumps(data.get("fields", ""), ensure_ascii=False) if isinstance(data.get("fields"), dict) else str(data.get("fields", "")),
            blockchain_hash=data.get("blockchain_hash", ""),
            contact_phone=data.get("contact_phone", ""),
            contact_email=data.get("contact_email", ""),
            source_url=url,
            raw_json=json.dumps(data, ensure_ascii=False),
            confidence="medium",  # LLM 解析的置信度为 medium
            is_medical=data.get("is_medical", 1),
        )


# ---------------------------------------------------------------------------
# 并发控制器
# ---------------------------------------------------------------------------

class AdaptiveRateLimiter:
    """自适应限流器：根据成功/失败率动态调整并发和延迟"""

    def __init__(self, config: BatchJobConfig):
        self.config = config
        self.success_count = 0
        self.failure_count = 0
        self.anti_crawl_count = 0
        self.current_delay = config.delay_base
        self.current_workers = config.max_workers
        self._lock = asyncio.Lock()

    async def record_result(self, success: bool, anti_crawl: bool = False):
        async with self._lock:
            if success:
                self.success_count += 1
            else:
                self.failure_count += 1
            if anti_crawl:
                self.anti_crawl_count += 1

            if not self.config.adaptive_rate_limit:
                return

            total = self.success_count + self.failure_count
            if total < 5:
                return  # 样本太少，不做调整

            failure_rate = self.failure_count / total
            anti_rate = self.anti_crawl_count / total

            # 根据失败率调整延迟
            if anti_rate > 0.2:
                # 大量反爬，大幅增加延迟，减少并发
                self.current_delay = min(self.current_delay * 2, 10.0)
                self.current_workers = max(1, self.current_workers - 1)
            elif failure_rate > 0.3:
                self.current_delay = min(self.current_delay * 1.5, 8.0)
                self.current_workers = max(1, self.current_workers - 1)
            elif failure_rate < 0.1 and self.success_count > 20:
                # 成功率很高，可以稍微加快
                self.current_delay = max(self.config.delay_base * 0.8, 0.3)
                self.current_workers = min(self.config.max_workers, self.current_workers + 1)

    def get_delay(self) -> float:
        jitter = random.uniform(0, self.config.delay_jitter)
        return self.current_delay + jitter

    def get_max_workers(self) -> int:
        return self.current_workers

    def get_stats(self) -> dict:
        total = self.success_count + self.failure_count
        return {
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "anti_crawl_count": self.anti_crawl_count,
            "current_delay": round(self.current_delay, 2),
            "current_workers": self.current_workers,
            "failure_rate": round(self.failure_count / total, 4) if total > 0 else 0,
        }


# ---------------------------------------------------------------------------
# 智能重试策略
# ---------------------------------------------------------------------------

class RetryPolicy:
    """智能重试策略：指数退避 + 策略切换"""

    def __init__(self, config: BatchJobConfig):
        self.config = config

    def should_retry(self, task: CrawlTask, error_msg: str) -> bool:
        if task.retry_count >= self.config.max_retries:
            return False
        # 某些错误不需要重试
        if any(k in error_msg for k in ["未安装", "not installed", "Unknown exchange"]):
            return False
        return True

    def get_retry_delay(self, task: CrawlTask) -> float:
        """指数退避 + 随机抖动"""
        base = self.config.retry_backoff_base ** task.retry_count
        jitter = random.uniform(0, 2)
        return base + jitter

    def get_next_strategy(self, task: CrawlTask) -> str:
        """根据重试次数切换策略"""
        strategies = ["default", "stealth", "playwright", "llm"]
        idx = min(task.retry_count, len(strategies) - 1)
        return strategies[idx]


# ---------------------------------------------------------------------------
# 主类：智能批量详情抓取器
# ---------------------------------------------------------------------------

class BatchDetailCrawler:
    """
    智能批量详情抓取引擎

    特性：
    - 集成 ISDE 智能决策引擎
    - 自适应限流与并发控制
    - 多策略重试（默认 -> Stealth -> Playwright -> LLM）
    - 实时进度追踪（crawl_jobs 表）
    - 策略学习记录
    """

    def __init__(self, db_path: str, config: Optional[BatchJobConfig] = None):
        self.db_path = db_path
        self.config = config or BatchJobConfig()
        self.llm_parser = LLMDetailParser() if self.config.use_llm_fallback else None
        self.rate_limiter = AdaptiveRateLimiter(self.config)
        self.retry_policy = RetryPolicy(self.config)

    # --- 数据库工具 ---

    def _get_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _create_job_record(self, job_id: str, total: int, params: dict) -> None:
        """在 crawl_jobs 表中创建任务记录"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO crawl_jobs (id, job_type, status, total_items, params, created_at, started_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (job_id, "batch_detail_v2", "pending", total,
                 json.dumps(params, ensure_ascii=False),
                 datetime.now().isoformat(), datetime.now().isoformat()),
            )
            conn.commit()

    def _update_job_status(self, job_id: str, status: str, processed: int = 0, failed: int = 0,
                           result_json: Optional[str] = None, error_msg: str = "") -> None:
        with self._get_db() as conn:
            updates = ["status = ?", "processed_items = ?", "failed_items = ?"]
            vals = [status, processed, failed]
            if result_json is not None:
                updates.append("result_json = ?")
                vals.append(result_json)
            if error_msg:
                updates.append("error_msg = ?")
                vals.append(error_msg)
            if status in ("completed", "failed"):
                updates.append("finished_at = ?")
                vals.append(datetime.now().isoformat())
            vals.append(job_id)
            sql = f"UPDATE crawl_jobs SET {', '.join(updates)} WHERE id = ?"
            conn.execute(sql, vals)
            conn.commit()

    def _save_history(self, item: DatasetItem, exchange_id: str) -> None:
        """保存到 datasets_history 表"""
        if not self.config.save_history:
            return
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO datasets_history
                   (dataset_id, exchange_id, product_id, title, price_type, price_value, price_raw, data_count, captured_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (f"{exchange_id}:{item.product_id}", exchange_id, item.product_id,
                 item.title, item.price_type, item.price_value, item.price_raw,
                 item.data_count, datetime.now().isoformat()),
            )
            conn.commit()

    def _record_pattern(self, exchange_id: str, strategy: str, success: bool,
                        error_type: Optional[str] = None) -> None:
        """记录爬取模式到策略学习引擎"""
        try:
            from scheduler.learning_engine import StrategyLearningEngine, CrawlPattern
            engine = StrategyLearningEngine(self.db_path)
            engine.record_pattern(CrawlPattern(
                exchange_id=exchange_id,
                strategy=strategy,
                success=success,
                items_count=1 if success else 0,
                duration=0.0,
                error_type=error_type,
                features={"batch": True, "source": "batch_detail_crawler"},
            ))
        except Exception:
            pass  # 策略学习失败不影响主流程

    # --- ISDE 集成 ---

    def get_isde_decision(self, exchange_id: str) -> Optional[dict]:
        """获取 ISDE 对某个交易所的爬取决策建议"""
        if not self.config.use_isde_decision:
            return None
        try:
            from scheduler.intelligent_decision_engine import IntelligentDecisionEngine
            engine = IntelligentDecisionEngine(self.db_path)
            decision = engine.make_decision(exchange_id)
            return {
                "exchange_id": decision.exchange_id,
                "decision": decision.decision.value,
                "confidence": decision.confidence,
                "reason": decision.reason,
                "risk_level": decision.risk_level,
                "suggested_action": decision.suggested_action,
            }
        except Exception as e:
            return {"error": str(e)}

    def get_isde_decisions_for_batch(self, exchange_ids: List[str]) -> List[dict]:
        """批量获取 ISDE 决策"""
        results = []
        for eid in exchange_ids:
            d = self.get_isde_decision(eid)
            if d:
                results.append(d)
        return results

    # --- 核心抓取逻辑 ---

    def _fetch_with_strategy(self, task: CrawlTask) -> Tuple[bool, Optional[DatasetItem], str]:
        """
        使用指定策略抓取单个产品详情。
        返回: (success, item, error_msg)
        """
        exchange_id = task.exchange_id
        product_id = task.product_id
        strategy = task.strategy

        try:
            scraper = get_scraper(exchange_id, self.db_path)
        except ValueError as e:
            return False, None, str(e)

        # 策略 1: 默认（直接使用 scraper.get_product_detail）
        if strategy == "default":
            try:
                item = scraper.get_product_detail(product_id)
                if item:
                    return True, item, ""
                return False, None, "fetch returned None"
            except Exception as e:
                err = str(e)
                if any(k in err for k in ANTI_CRAWL_KEYWORDS):
                    return False, None, f"anti_crawl: {err}"
                return False, None, err

        # 策略 2: StealthClient（curl_cffi）
        if strategy == "stealth":
            try:
                url = self._guess_detail_url(scraper, product_id)
                stealth = StealthClient(impersonate="chrome124")
                html = stealth.get(url, timeout=30, retries=2)
                if not html:
                    return False, None, "StealthClient returned empty"
                framework = detect_framework(html)
                if framework == "next":
                    from scraper.stealth import extract_next_data
                    nd = extract_next_data(html)
                    if nd and isinstance(nd, dict):
                        item = self._parse_from_next_data(nd, product_id, url)
                        if item:
                            return True, item, ""
                if self.llm_parser:
                    item = self.llm_parser.parse_html(html, scraper.name, product_id, url)
                    if item:
                        return True, item, ""
                return False, None, "StealthClient parse failed"
            except Exception as e:
                return False, None, f"stealth_error: {e}"

        # 策略 3: LLM 直接解析
        if strategy == "llm" and self.llm_parser:
            try:
                url = self._guess_detail_url(scraper, product_id)
                import urllib.request
                req = urllib.request.Request(url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                })
                with urllib.request.urlopen(req, timeout=15) as resp:
                    html = resp.read().decode("utf-8", errors="replace")
                item = self.llm_parser.parse_html(html, scraper.name, product_id, url)
                if item:
                    return True, item, ""
                return False, None, "LLM parse returned None"
            except Exception as e:
                return False, None, f"llm_error: {e}"

        return False, None, f"Unknown strategy: {strategy}"

    def _guess_detail_url(self, scraper: BaseScraper, product_id: str) -> str:
        """猜测详情页 URL（基于常见模式）"""
        if hasattr(scraper, "_make_detail_url"):
            return scraper._make_detail_url(product_id)
        if hasattr(scraper, "base_url"):
            base = scraper.base_url
            return f"{base}/detail?id={product_id}"
        return f"https://example.com/detail?id={product_id}"

    def _parse_from_next_data(self, nd: dict, product_id: str, url: str) -> Optional[DatasetItem]:
        """从 __NEXT_DATA__ 解析 DatasetItem（简化版）"""
        try:
            props = nd.get("props", {}).get("pageProps", {})
            product = props.get("product", props.get("detail", {}))
            if not product:
                return None
            title = product.get("productName", product.get("name", product.get("title", "")))
            provider = product.get("supplier", product.get("provider", ""))
            price_raw = product.get("price", product.get("priceDescription", "面议"))
            price_type, price_value, price_unit, price_raw2 = parse_price(price_raw)
            data_count = str(product.get("dataSize", product.get("dataCount", "")))
            count_text, count_min, count_max = parse_data_count(data_count)
            description = str(product.get("description", product.get("remark", "")))[:2000]
            subcategory = normalize_medical_subcategory(title + " " + description)

            return DatasetItem(
                product_id=product_id,
                title=title,
                provider=provider,
                subcategory=subcategory,
                price_type=price_type,
                price_value=price_value,
                price_unit=price_unit,
                price_raw=price_raw2 or price_raw,
                data_count=count_text,
                data_count_min=count_min,
                data_count_max=count_max,
                description=description,
                source_url=url,
                raw_json=json.dumps(product, ensure_ascii=False),
                confidence="high",
                is_medical=1,
            )
        except Exception:
            return None

    async def _execute_task(self, task: CrawlTask, job_id: str) -> CrawlTask:
        """执行单个抓取任务（含重试逻辑）"""
        task.started_at = datetime.now().isoformat()
        task.status = "running"

        success = False
        item = None
        error_msg = ""
        anti_crawl = False

        while True:
            success, item, error_msg = await asyncio.get_event_loop().run_in_executor(
                None, self._fetch_with_strategy, task
            )

            anti_crawl = any(k in error_msg for k in ANTI_CRAWL_KEYWORDS)
            await self.rate_limiter.record_result(success, anti_crawl)

            if success:
                task.status = "success"
                task.result = item
                break

            if self.retry_policy.should_retry(task, error_msg):
                task.retry_count += 1
                task.strategy = self.retry_policy.get_next_strategy(task)
                task.status = "retrying"
                delay = self.retry_policy.get_retry_delay(task)
                await asyncio.sleep(delay)
            else:
                task.status = "failed"
                task.error = error_msg
                break

        task.finished_at = datetime.now().isoformat()

        if success and item:
            try:
                scraper = get_scraper(task.exchange_id, self.db_path)
                scraper.save([item])
                self._save_history(item, task.exchange_id)
            except Exception as e:
                task.error = f"save_error: {e}"

        self._record_pattern(
            task.exchange_id, task.strategy, success,
            error_type="anti_crawl" if anti_crawl else (error_msg[:50] if error_msg else None)
        )

        return task

    # --- 批量任务入口 ---

    async def start_batch_job(self, items: List[dict],
                              config_override: Optional[dict] = None) -> str:
        """
        启动批量详情抓取任务

        Args:
            items: [{"exchange_id": str, "product_ids": [str, ...]}, ...]
            config_override: 可覆盖部分配置，如 {"max_workers": 2, "use_llm_fallback": false}

        Returns:
            job_id: 任务 UUID
        """
        job_id = str(uuid.uuid4())

        cfg = self.config
        if config_override:
            for k, v in config_override.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)

        tasks: List[CrawlTask] = []
        for group in items:
            eid = group.get("exchange_id", "")
            for pid in group.get("product_ids", []):
                tasks.append(CrawlTask(exchange_id=eid, product_id=pid))

        total = len(tasks)
        if total == 0:
            raise ValueError("No tasks to crawl")

        self._create_job_record(job_id, total, {
            "total_tasks": total,
            "exchanges": list({t.exchange_id for t in tasks}),
            "config": {k: v for k, v in vars(cfg).items() if not k.startswith("_")},
        })

        self._update_job_status(job_id, "running")

        async def run():
            processed = 0
            failed = 0
            results: List[dict] = []

            sem = asyncio.Semaphore(cfg.max_workers)

            async def bounded_task(task: CrawlTask) -> CrawlTask:
                async with sem:
                    await asyncio.sleep(self.rate_limiter.get_delay())
                    return await self._execute_task(task, job_id)

            futures = [bounded_task(t) for t in tasks]
            for completed_task in asyncio.as_completed(futures):
                t = await completed_task
                results.append(t.to_dict())
                if t.status == "success":
                    processed += 1
                else:
                    failed += 1

                if (processed + failed) % 5 == 0:
                    self._update_job_status(
                        job_id, "running", processed, failed,
                        result_json=json.dumps({
                            "results": results,
                            "rate_limiter": self.rate_limiter.get_stats(),
                        }, ensure_ascii=False),
                    )

            final_status = "completed" if failed == 0 else ("partial" if processed > 0 else "failed")
            self._update_job_status(
                job_id, final_status, processed, failed,
                result_json=json.dumps({
                    "results": results,
                    "summary": {
                        "total": total,
                        "success": processed,
                        "failed": failed,
                        "success_rate": round(processed / total, 4) if total > 0 else 0,
                    },
                    "rate_limiter": self.rate_limiter.get_stats(),
                }, ensure_ascii=False),
            )

        asyncio.create_task(run())
        return job_id

    # --- 查询接口 ---

    def get_job_status(self, job_id: str) -> Optional[dict]:
        """获取任务状态"""
        with self._get_db() as conn:
            row = conn.execute("SELECT * FROM crawl_jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return None
            return dict(row)

    def list_recent_jobs(self, limit: int = 20) -> List[dict]:
        """列出最近的批量任务"""
        with self._get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM crawl_jobs WHERE job_type = 'batch_detail_v2' ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def cancel_job(self, job_id: str) -> bool:
        """取消任务（标记为 cancelled，实际运行中的任务会继续）"""
        with self._get_db() as conn:
            cursor = conn.execute(
                "UPDATE crawl_jobs SET status = 'cancelled', finished_at = ? WHERE id = ? AND status IN ('pending', 'running')",
                (datetime.now().isoformat(), job_id),
            )
            conn.commit()
            return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# 兼容旧接口的同步包装
# ---------------------------------------------------------------------------

def run_batch_detail_sync(items: List[dict], db_path: str,
                          max_workers: int = DEFAULT_MAX_WORKERS,
                          use_llm: bool = True) -> List[dict]:
    """
    同步入口：批量抓取详情（兼容旧 batch_detail.py 调用方式）

    Args:
        items: [{"exchange_id": str, "product_ids": [str, ...]}, ...]
        db_path: 数据库路径
        max_workers: 并发数
        use_llm: 是否启用 LLM fallback

    Returns:
        结果列表
    """
    crawler = BatchDetailCrawler(db_path, BatchJobConfig(
        max_workers=max_workers,
        use_llm_fallback=use_llm,
        use_isde_decision=False,
    ))

    job_id = asyncio.run(crawler.start_batch_job(items))
    print(f"[BatchDetailCrawler] Job started: {job_id}")

    while True:
        status = crawler.get_job_status(job_id)
        if not status:
            break
        if status.get("status") in ("completed", "failed", "partial", "cancelled"):
            break
        time.sleep(1)

    final = crawler.get_job_status(job_id)
    if final and final.get("result_json"):
        try:
            result = json.loads(final["result_json"])
            return result.get("results", [])
        except json.JSONDecodeError:
            pass
    return []


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="智能批量详情抓取引擎")
    parser.add_argument("--db", type=str, default=r"E:/1work/data-exchange-platform/storage/data_exchange.db",
                        help="数据库路径")
    parser.add_argument("--exchange", type=str, required=True, help="交易所 ID")
    parser.add_argument("--product-ids", type=str, required=True, help="产品 ID 列表，逗号分隔")
    parser.add_argument("--max-workers", type=int, default=4, help="并发数")
    parser.add_argument("--no-llm", action="store_true", help="禁用 LLM fallback")
    parser.add_argument("--no-isde", action="store_true", help="禁用 ISDE 决策")
    args = parser.parse_args()

    pids = [p.strip() for p in args.product_ids.split(",") if p.strip()]
    cfg = BatchJobConfig(
        max_workers=args.max_workers,
        use_llm_fallback=not args.no_llm,
        use_isde_decision=not args.no_isde,
    )
    crawler = BatchDetailCrawler(args.db, cfg)

    if cfg.use_isde_decision:
        decision = crawler.get_isde_decision(args.exchange)
        print(f"[ISDE Decision] {decision}")

    job_id = asyncio.run(crawler.start_batch_job([{
        "exchange_id": args.exchange,
        "product_ids": pids,
    }]))
    print(f"[Job Started] {job_id}")

    while True:
        status = crawler.get_job_status(job_id)
        if not status:
            break
        st = status.get("status", "")
        proc = status.get("processed_items", 0)
        tot = status.get("total_items", 0)
        print(f"[{st}] {proc}/{tot}")
        if st in ("completed", "failed", "partial", "cancelled"):
            break
        time.sleep(2)

    final = crawler.get_job_status(job_id)
    print(f"\n[Final Status] {final}")
