"""数据交易所聚合平台 - FastAPI 后端"""
import asyncio
import json
import os
import sqlite3
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from typing import List, Optional

# 将项目根目录加入路径，确保能导入 scraper 包
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "data_exchange.db"),
)

# 导入定价计算器
from pricing import PricingCalculator, PricingInput as PricingInputModel
from pricing.token_model import TokenPricingModel, TokenPricingInput as TokenPricingInputModel

# 全局定价模型实例
_pricing_calc = PricingCalculator()
_token_model = TokenPricingModel()


def _env_flag(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


PUBLIC_MODE = _env_flag("APP_PUBLIC_MODE")
app = FastAPI(
    title="中国数据交易所医疗数据聚合平台",
    docs_url=None if PUBLIC_MODE else "/docs",
    redoc_url=None if PUBLIC_MODE else "/redoc",
    openapi_url=None if PUBLIC_MODE else "/openapi.json",
)

from intelligence.api import router as intelligence_router
from pricing.api import router as price_intelligence_router

app.include_router(intelligence_router)
app.include_router(price_intelligence_router)

cors_origins = _env_csv(
    "APP_CORS_ORIGINS",
    "http://127.0.0.1:8081,http://localhost:8081,http://127.0.0.1:8080,http://localhost:8080",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)


@app.middleware("http")
async def add_public_response_guards(request, call_next):
    """Keep edge/browser caching away from live APIs and add safe baseline headers."""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/static/"):
        # Static filenames are not content-hashed yet, so keep browser TTL conservative.
        response.headers["Cache-Control"] = "public, max-age=3600, s-maxage=86400, must-revalidate"
    elif path.startswith("/api/") or path == "/health":
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers.setdefault("Cache-Control", "no-cache")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    # The unified workspace embeds the same-origin price workbench.
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=(), payment=()",
    )
    return response


@app.on_event("startup")
def start_background_services():
    """Initialize intelligence storage and start durable collection schedules."""
    from intelligence import get_intelligence_service

    intelligence = get_intelligence_service(DB_PATH)
    app.state.heartbeat_stop = threading.Event()
    def heartbeat_loop():
        while not app.state.heartbeat_stop.is_set():
            try:
                intelligence.touch_heartbeat(
                    "web",
                    "running",
                    {"port": int(os.environ.get("APP_PORT", "8081"))},
                )
                if os.environ.get("GX_DESKTOP_MODE") == "1":
                    intelligence.touch_heartbeat("scheduler", "running", {"mode": "desktop_embedded"})
            except Exception as exc:
                print(f"[WebHeartbeat] {exc}")
            app.state.heartbeat_stop.wait(20)
    app.state.heartbeat_thread = threading.Thread(target=heartbeat_loop, name="web-heartbeat", daemon=True)
    app.state.heartbeat_thread.start()
    if os.environ.get("ENABLE_SCHEDULER", "1").lower() not in {"0", "false", "no"}:
        from scheduler import get_scheduler

        app.state.scheduler = get_scheduler()
        if os.environ.get("GX_DESKTOP_MODE") == "1":
            intelligence.touch_heartbeat("scheduler", "running", {"mode": "desktop_embedded"})


@app.on_event("shutdown")
def stop_background_services():
    heartbeat_stop = getattr(app.state, "heartbeat_stop", None)
    if heartbeat_stop:
        heartbeat_stop.set()
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler and scheduler.scheduler.running:
        scheduler.shutdown()


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


@app.get("/api/exchanges")
def list_exchanges(status: Optional[str] = None):
    """列出所有交易所"""
    with get_db() as conn:
        sql = "SELECT * FROM exchanges"
        params = []
        if status:
            sql += " WHERE status = ?"
            params.append(status)
        sql += " ORDER BY province, city"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


@app.get("/api/datasets")
def list_datasets(
    keyword: Optional[str] = None,
    exchange: Optional[str] = None,
    price_type: Optional[str] = None,  # fixed, negotiable, free, unknown
    subcategory: Optional[str] = None,
    has_price: Optional[bool] = None,
    sort_by: str = "captured_at",  # captured_at, price_value, title, release_date
    order: str = "desc",
    page: int = 1,
    page_size: int = 20,
):
    """查询数据集列表，支持过滤和排序"""
    with get_db() as conn:
        where = ["is_medical = 1"]
        params = []
        if keyword:
            where.append("(title LIKE ? OR provider LIKE ? OR description LIKE ?)")
            params.extend([f"%{keyword}%"] * 3)
        if exchange:
            where.append("exchange_id = ?")
            params.append(exchange)
        if price_type:
            where.append("price_type = ?")
            params.append(price_type)
        if subcategory:
            where.append("subcategory = ?")
            params.append(subcategory)
        if has_price is True:
            where.append("price_value IS NOT NULL")
        elif has_price is False:
            where.append("price_value IS NULL")

        where_sql = " AND ".join(where)
        count = conn.execute(f"SELECT COUNT(*) FROM datasets WHERE {where_sql}", params).fetchone()[0]

        # 排序
        allowed_sort = {"captured_at", "price_value", "title", "release_date", "data_count_max"}
        sort_by = sort_by if sort_by in allowed_sort else "captured_at"
        order = "DESC" if order.lower() == "desc" else "ASC"
        # 价格排序时，把 NULL（面议/未知）统一放最后
        nulls = "NULLS LAST" if sort_by == "price_value" else ""
        sql = f"SELECT * FROM datasets WHERE {where_sql} ORDER BY {sort_by} {order}"
        if nulls:
            sql += " NULLS LAST"
        sql += " LIMIT ? OFFSET ?"
        params.extend([page_size, (page - 1) * page_size])
        rows = conn.execute(sql, params).fetchall()
        return {
            "total": count,
            "page": page,
            "page_size": page_size,
            "data": [dict(r) for r in rows],
        }


@app.get("/api/datasets/compare")
def compare_datasets(a: str, b: str):
    """对比两个数据集"""
    with get_db() as conn:
        row_a = conn.execute("SELECT * FROM datasets WHERE id = ?", (a,)).fetchone()
        row_b = conn.execute("SELECT * FROM datasets WHERE id = ?", (b,)).fetchone()

    if not row_a or not row_b:
        missing = []
        if not row_a:
            missing.append(a)
        if not row_b:
            missing.append(b)
        raise HTTPException(status_code=404, detail=f"not found: {missing}")

    da = dict(row_a)
    db_ = dict(row_b)

    # 价格对比
    price_diff = None
    if da.get("price_value") and db_.get("price_value") and db_["price_value"] > 0:
        price_diff = (da["price_value"] - db_["price_value"]) / db_["price_value"]

    # 字段对比（简单）
    fields_a = set()
    fields_b = set()
    try:
        if da.get("fields"):
            parsed = json.loads(da["fields"])
            if isinstance(parsed, list):
                fields_a = set(parsed)
            elif isinstance(parsed, dict):
                fields_a = set(parsed.keys())
    except Exception:
        pass
    try:
        if db_.get("fields"):
            parsed = json.loads(db_["fields"])
            if isinstance(parsed, list):
                fields_b = set(parsed)
            elif isinstance(parsed, dict):
                fields_b = set(parsed.keys())
    except Exception:
        pass

    common_fields = fields_a & fields_b
    only_a = fields_a - fields_b
    only_b = fields_b - fields_a

    # 质量对比
    try:
        from storage.quality_engine import QualityEngine
        engine = QualityEngine(DB_PATH)
        qa = engine.scan_dataset(a) or {}
        qb = engine.scan_dataset(b) or {}
    except Exception:
        qa = {}
        qb = {}

    return {
        "dataset_a": {
            "id": da["id"],
            "title": da["title"],
            "exchange": da["exchange_id"],
            "provider": da["provider"],
            "price_value": da["price_value"],
            "price_raw": da["price_raw"],
            "data_count": da["data_count"],
            "subcategory": da["subcategory"],
            "source_url": da["source_url"],
            "captured_at": da["captured_at"],
            "quality_score": qa.get("overall_score"),
        },
        "dataset_b": {
            "id": db_["id"],
            "title": db_["title"],
            "exchange": db_["exchange_id"],
            "provider": db_["provider"],
            "price_value": db_["price_value"],
            "price_raw": db_["price_raw"],
            "data_count": db_["data_count"],
            "subcategory": db_["subcategory"],
            "source_url": db_["source_url"],
            "captured_at": db_["captured_at"],
            "quality_score": qb.get("overall_score"),
        },
        "comparison": {
            "price_diff_ratio": price_diff,
            "price_diff_text": f"{price_diff:+.0%}" if price_diff is not None else "N/A",
            "common_fields": list(common_fields),
            "only_a_fields": list(only_a),
            "only_b_fields": list(only_b),
            "quality_a": qa.get("overall_score"),
            "quality_b": qb.get("overall_score"),
        },
    }


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: str):
    """获取单个数据集详情"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="dataset not found")
        return dict(row)


@app.get("/api/stats")
def get_stats():
    """统计面板：各交易所数据集数量、价格类型分布、子分类分布"""
    with get_db() as conn:
        by_exchange = conn.execute(
            "SELECT exchange_id, COUNT(*) as cnt FROM datasets WHERE is_medical=1 GROUP BY exchange_id"
        ).fetchall()
        by_price = conn.execute(
            "SELECT price_type, COUNT(*) as cnt FROM datasets WHERE is_medical=1 GROUP BY price_type"
        ).fetchall()
        by_subcat = conn.execute(
            "SELECT subcategory, COUNT(*) as cnt FROM datasets WHERE is_medical=1 GROUP BY subcategory"
        ).fetchall()
        total_fixed = conn.execute(
            "SELECT COUNT(*), AVG(price_value), MIN(price_value), MAX(price_value) FROM datasets WHERE price_type='fixed' AND is_medical=1"
        ).fetchone()
        return {
            "total": sum(r[1] for r in by_exchange),
            "by_exchange": [dict(r) for r in by_exchange],
            "by_price_type": [dict(r) for r in by_price],
            "by_subcategory": [dict(r) for r in by_subcat],
            "fixed_price_stats": {
                "count": total_fixed[0],
                "avg": total_fixed[1],
                "min": total_fixed[2],
                "max": total_fixed[3],
            },
        }


# ===================== 爬虫 API =====================

@app.post("/api/crawl/{exchange_id}")
def trigger_crawl(exchange_id: str, keyword: str = "医疗", max_pages: int = 5):
    """触发指定交易所的爬虫（同步运行）"""
    from scraper import get_scraper
    try:
        scraper = get_scraper(exchange_id, DB_PATH)
        items = scraper.list_products(keyword=keyword, max_pages=max_pages)
        count = scraper.save(items)
        return {"exchange": exchange_id, "items": len(items), "saved": count, "status": "success"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e), "exchange": exchange_id, "status": "failed"}) from e


@app.post("/api/crawl/{exchange_id}/detail/{product_id}")
def trigger_detail_crawl(exchange_id: str, product_id: str):
    """触发指定产品的详情抓取"""
    from scraper import get_scraper
    try:
        scraper = get_scraper(exchange_id, DB_PATH)
        item = scraper.get_product_detail(product_id)
        if item:
            scraper.save([item])
            return {"exchange": exchange_id, "product_id": product_id, "title": item.title, "status": "success"}
        return {"error": "fetch failed", "status": "failed"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": str(e), "exchange": exchange_id, "product_id": product_id, "status": "failed"},
        ) from e


# ===================== 智能批量详情抓取 API (v2) =====================

class BatchCrawlV2Item(BaseModel):
    exchange_id: str
    product_ids: List[str] = Field(default_factory=list)


class BatchCrawlV2Request(BaseModel):
    items: List[BatchCrawlV2Item]
    max_workers: int = 4
    use_llm_fallback: bool = True
    use_isde_decision: bool = True
    adaptive_rate_limit: bool = True


@app.post("/api/crawl/batch/v2")
async def batch_crawl_v2(req: BatchCrawlV2Request):
    """
    智能批量详情抓取 v2 — 集成 ISDE 决策、自适应限流、LLM fallback、策略学习

    特性：
    - 抓取前调用 ISDE 获取决策建议（如启用 use_isde_decision）
    - 自适应限流：根据成功率动态调整并发和延迟
    - 多策略重试：default -> stealth -> llm
    - LLM 辅助解析：当页面结构复杂时，用 Kimi API 提取结构化数据
    - 实时进度追踪：通过 /api/crawl/status/{job_id} 查询
    """
    from scraper.batch_detail_crawler import BatchDetailCrawler, BatchJobConfig

    config = BatchJobConfig(
        max_workers=req.max_workers,
        use_llm_fallback=req.use_llm_fallback,
        use_isde_decision=req.use_isde_decision,
        adaptive_rate_limit=req.adaptive_rate_limit,
    )
    crawler = BatchDetailCrawler(DB_PATH, config)

    # ISDE 预检（如启用）
    isde_decisions = []
    if req.use_isde_decision:
        exchange_ids = [item.exchange_id for item in req.items]
        isde_decisions = crawler.get_isde_decisions_for_batch(exchange_ids)
        # 过滤掉 SKIP 决策的交易所
        skip_exchanges = {d["exchange_id"] for d in isde_decisions if d.get("decision") == "skip"}
        if skip_exchanges:
            req.items = [item for item in req.items if item.exchange_id not in skip_exchanges]

    items_data = [{"exchange_id": item.exchange_id, "product_ids": item.product_ids} for item in req.items]
    job_id = await crawler.start_batch_job(items_data)

    return {
        "job_id": job_id,
        "status": "pending",
        "total": sum(len(item.product_ids) for item in req.items),
        "isde_decisions": isde_decisions,
        "message": "智能批量抓取任务已启动，请通过 /api/crawl/status/{job_id} 查询进度",
    }


@app.get("/api/crawl/batch/v2/jobs")
def list_batch_v2_jobs(limit: int = 20):
    """列出最近的智能批量抓取任务"""
    from scraper.batch_detail_crawler import BatchDetailCrawler
    crawler = BatchDetailCrawler(DB_PATH)
    return {"jobs": crawler.list_recent_jobs(limit=limit)}


@app.post("/api/crawl/batch/v2/cancel/{job_id}")
def cancel_batch_v2_job(job_id: str):
    """取消运行中的智能批量抓取任务"""
    from scraper.batch_detail_crawler import BatchDetailCrawler
    crawler = BatchDetailCrawler(DB_PATH)
    success = crawler.cancel_job(job_id)
    return {"job_id": job_id, "cancelled": success}


@app.post("/api/crawl/batch/v2/isde-check")
def batch_v2_isde_check(exchange_ids: List[str]):
    """批量获取 ISDE 决策建议（不执行抓取）"""
    from scraper.batch_detail_crawler import BatchDetailCrawler
    crawler = BatchDetailCrawler(DB_PATH)
    decisions = crawler.get_isde_decisions_for_batch(exchange_ids)
    return {"decisions": decisions}


# ===================== 批量爬虫 API (v1 - 兼容旧版) =====================

class BatchCrawlItem(BaseModel):
    exchange_id: str
    product_ids: List[str] = Field(default_factory=list)


class BatchCrawlRequest(BaseModel):
    items: List[BatchCrawlItem]


@app.post("/api/crawl/batch")
async def batch_crawl(req: BatchCrawlRequest):
    """批量详情抓取，异步执行"""
    job_id = str(uuid.uuid4())
    total = sum(len(item.product_ids) for item in req.items)

    # 创建任务记录
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now = datetime.now().isoformat()
    for item in req.items:
        cur.execute(
            """INSERT INTO crawl_jobs (id, exchange_id, job_type, status, total_items, created_at, started_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job_id, item.exchange_id, "batch_detail", "pending", total, now, now),
        )
    conn.commit()
    conn.close()

    # 后台执行
    async def run_batch():
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE crawl_jobs SET status = ? WHERE id = ?", ("running", job_id))
        conn.commit()

        processed = 0
        failed = 0
        results = []

        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = []
            for item in req.items:
                for pid in item.product_ids:
                    future = loop.run_in_executor(
                        executor, _fetch_detail_sync, item.exchange_id, pid
                    )
                    futures.append((future, item.exchange_id, pid))

            for future, eid, pid in futures:
                try:
                    res = await future
                    results.append(res)
                    if res.get("status") == "success":
                        processed += 1
                    else:
                        failed += 1
                except Exception as e:
                    results.append({"exchange_id": eid, "product_id": pid, "status": "failed", "error": str(e)})
                    failed += 1

        cur.execute(
            """UPDATE crawl_jobs SET status = ?, processed_items = ?, failed_items = ?, result_json = ?, finished_at = ?
               WHERE id = ?""",
            ("completed", processed, failed, json.dumps({"results": results}, ensure_ascii=False), datetime.now().isoformat(), job_id),
        )
        conn.commit()
        conn.close()

    asyncio.create_task(run_batch())
    return {"job_id": job_id, "status": "pending", "total": total}


def _fetch_detail_sync(exchange_id: str, product_id: str) -> dict:
    """同步抓取详情（用于线程池）"""
    from scraper import get_scraper
    try:
        scraper = get_scraper(exchange_id, DB_PATH)
        item = scraper.get_product_detail(product_id)
        if item:
            scraper.save([item])
            return {
                "exchange_id": exchange_id,
                "product_id": product_id,
                "status": "success",
                "title": item.title,
            }
        return {
            "exchange_id": exchange_id,
            "product_id": product_id,
            "status": "failed",
            "error": "fetch returned None",
        }
    except Exception as e:
        return {
            "exchange_id": exchange_id,
            "product_id": product_id,
            "status": "failed",
            "error": str(e),
        }


# ===================== 发现新 ID API =====================

class DiscoverRequest(BaseModel):
    exchange_id: str
    keyword: str = "医疗"
    max_pages: int = 5


@app.post("/api/crawl/discover")
async def discover_products(req: DiscoverRequest):
    """发现新医疗数据集产品 ID"""
    job_id = str(uuid.uuid4())
    from scraper import get_scraper

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now = datetime.now().isoformat()
    cur.execute(
        """INSERT INTO crawl_jobs (id, exchange_id, job_type, status, created_at, started_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (job_id, req.exchange_id, "discover", "pending", now, now),
    )
    conn.commit()
    conn.close()

    async def run_discover():
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("UPDATE crawl_jobs SET status = ? WHERE id = ?", ("running", job_id))
        conn.commit()

        try:
            scraper = get_scraper(req.exchange_id, DB_PATH)
            items = scraper.list_products(keyword=req.keyword, max_pages=req.max_pages)
            discovered_ids = [item.product_id for item in items if item.product_id]

            # 对比数据库已有 ID
            cur.execute(
                "SELECT product_id FROM datasets WHERE exchange_id = ?",
                (req.exchange_id,),
            )
            existing = {r[0] for r in cur.fetchall()}
            new_ids = [pid for pid in discovered_ids if pid not in existing]

            cur.execute(
                """UPDATE crawl_jobs SET status = ?, processed_items = ?, result_json = ?, finished_at = ?
                   WHERE id = ?""",
                ("completed", len(new_ids), json.dumps({
                    "discovered": len(discovered_ids),
                    "new": len(new_ids),
                    "new_ids": new_ids,
                }, ensure_ascii=False), datetime.now().isoformat(), job_id),
            )
            conn.commit()
        except Exception as e:
            cur.execute(
                """UPDATE crawl_jobs SET status = ?, error_msg = ?, finished_at = ? WHERE id = ?""",
                ("failed", str(e), datetime.now().isoformat(), job_id),
            )
            conn.commit()
        finally:
            conn.close()

    asyncio.create_task(run_discover())
    return {"job_id": job_id, "status": "pending", "exchange_id": req.exchange_id}


# ===================== 爬虫任务状态 API =====================

@app.get("/api/crawl/status/{job_id}")
def get_crawl_status(job_id: str):
    """获取异步爬虫任务状态"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM crawl_jobs WHERE id = ?", (job_id,)).fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail="job not found")
        # 合并多个 exchange 的记录
        total = len(rows)
        status_counts = {}
        for r in rows:
            status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1

        main = dict(rows[0])
        result_json = main.get("result_json", "")
        try:
            result = json.loads(result_json) if result_json else {}
        except json.JSONDecodeError:
            result = {}

        return {
            "job_id": job_id,
            "status": main["status"],
            "exchange_id": main["exchange_id"],
            "job_type": main["job_type"],
            "total_items": main["total_items"],
            "processed_items": main["processed_items"],
            "failed_items": main["failed_items"],
            "created_at": main["created_at"],
            "started_at": main["started_at"],
            "finished_at": main["finished_at"],
            "result": result,
            "error_msg": main["error_msg"],
        }


@app.get("/api/crawl/logs")
def get_crawl_logs(exchange_id: Optional[str] = None, limit: int = 50):
    """获取爬虫运行日志"""
    with get_db() as conn:
        sql = "SELECT * FROM crawl_logs"
        params = []
        if exchange_id:
            sql += " WHERE exchange_id = ?"
            params.append(exchange_id)
        sql += " ORDER BY finished_at DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


# ===================== 调度器 API =====================

@app.get("/api/scheduler/status")
def scheduler_status():
    """获取调度器状态"""
    if os.environ.get("ENABLE_SCHEDULER", "1").lower() in {"0", "false", "no"}:
        from intelligence import get_intelligence_service
        return {"mode": "external", "jobs": [], "services": get_intelligence_service(DB_PATH).service_status()}
    try:
        from scheduler import get_scheduler
        s = get_scheduler()
        return {"jobs": s.list_jobs()}
    except ImportError:
        raise HTTPException(status_code=503, detail="scheduler not available, install apscheduler")


@app.post("/api/scheduler/add")
def scheduler_add(exchange_id: str, schedule_type: str = "daily", hour: int = 6, interval_hours: int = 6):
    """添加定时任务: schedule_type=daily (每日hour:00) 或 interval (每N小时)"""
    try:
        from scheduler import get_scheduler
        s = get_scheduler()
        if schedule_type == "daily":
            s.add_daily_job(exchange_id, hour=hour)
        elif schedule_type == "interval":
            s.add_interval_job(exchange_id, hours=interval_hours)
        else:
            raise HTTPException(status_code=400, detail="schedule_type must be 'daily' or 'interval'")
        s.add_change_detection_job(exchange_id, hours=12)
        return {"status": "ok", "exchange": exchange_id, "schedule_type": schedule_type}
    except ImportError:
        raise HTTPException(status_code=503, detail="scheduler not available")


@app.delete("/api/scheduler/{exchange_id}")
def scheduler_remove(exchange_id: str):
    """删除定时任务"""
    try:
        from scheduler import get_scheduler
        s = get_scheduler()
        s.remove_job(exchange_id, "crawl")
        s.remove_job(exchange_id, "detect")
        return {"status": "ok"}
    except ImportError:
        raise HTTPException(status_code=503, detail="scheduler not available")


@app.post("/api/scheduler/pause")
def scheduler_pause():
    try:
        from scheduler import get_scheduler
        return get_scheduler().pause_all()
    except ImportError:
        raise HTTPException(status_code=503, detail="scheduler not available")


@app.post("/api/scheduler/resume")
def scheduler_resume():
    try:
        from scheduler import get_scheduler
        return get_scheduler().resume_all()
    except ImportError:
        raise HTTPException(status_code=503, detail="scheduler not available")


# ===================== 定价估算 API =====================

class PricingRequest(BaseModel):
    """定价估算请求体"""
    dataset_name: str = ""
    description: str = ""
    data_source: str = ""  # 自有 | 爬取 | 转卖
    authorization: str = ""  # 版权 | 个人授权 | 伦理批件 | 数据产权登记号
    modality: str = ""  # 文本EMR | 影像DICOM | 病理WSI | 超声视频 | 多模态融合
    covered_tables: List[str] = Field(default_factory=list)
    available_fields: List[str] = Field(default_factory=list)
    has_lab_quantitative: bool = False
    annotation: str = ""  # 无 | 检测框 | 分割mask | 分级标签 | 文本结论
    desensitization: str = ""  # 去标识 | 匿名化(保留UID) | 未脱敏
    specialty: str = ""
    followup_duration: str = ""
    delivery_format: str = ""
    supports_tee: bool = False
    has_property_registration: bool = False
    target_scenario: str = ""  # 药企研发 | AI大模型训练 | 保险精算 | 科研
    patient_count: int = 0
    record_count: int = 0
    image_count: int = 0
    storage_gb: float = 0


@app.post("/api/pricing/estimate")
def pricing_estimate(req: PricingRequest):
    """六维加权定价估算 — 输入数据集规格，输出价格区间 + 六维拆解 + 合规旗标 + 询价路径"""
    inp = PricingInputModel(
        dataset_name=req.dataset_name,
        description=req.description,
        data_source=req.data_source,
        authorization=req.authorization,
        modality=req.modality,
        covered_tables=req.covered_tables,
        available_fields=req.available_fields,
        has_lab_quantitative=req.has_lab_quantitative,
        annotation=req.annotation,
        desensitization=req.desensitization,
        specialty=req.specialty,
        followup_duration=req.followup_duration,
        delivery_format=req.delivery_format,
        supports_tee=req.supports_tee,
        has_property_registration=req.has_property_registration,
        target_scenario=req.target_scenario,
        patient_count=req.patient_count,
        record_count=req.record_count,
        image_count=req.image_count,
        storage_gb=req.storage_gb,
    )
    result = _pricing_calc.calculate(inp)

    return {
        "tier": result.tier,
        "tier_label": result.tier_label,
        "base_price": result.base_price,
        "dimension_product": result.dimension_product,
        "scale_factor": result.scale_factor,
        "estimated_price": result.estimated_price,
        "price_low": result.price_low,
        "price_high": result.price_high,
        "compliance_passed": result.compliance_passed,
        "compliance_flags": result.compliance_flags,
        "anchor_used": result.anchor_used,
        "anchor_price": result.anchor_price,
        "inquiry_needed": result.inquiry_needed,
        "inquiry_script": result.inquiry_script,
        "summary": result.summary,
        "market_calibration": result.market_calibration,
        "dimensions": [
            {
                "name": d.name,
                "weight": d.weight,
                "score": d.score,
                "max_score": d.max_score,
                "min_score": d.min_score,
                "weighted_score": d.weighted_score,
                "reasoning": d.reasoning,
                "flags": d.flags,
            }
            for d in result.dimensions
        ],
        "recommended_exchanges": result.recommended_exchanges,
        "field_completeness": result.field_completeness,
    }


@app.get("/api/pricing/anchors")
def pricing_anchors():
    """获取市场锚点价格列表（用于前端展示和校准参考）"""
    from pricing.anchors import ANCHOR_PRICES, BASE_TIERS
    return {
        "anchors": [
            {
                "id": a["id"],
                "case": a["case"],
                "target": a["target"],
                "scale": a["scale"],
                "price": a["price"],
                "price_type": a["price_type"],
                "level": a["level"],
                "source": a["source"],
                "url": a["url"],
                "date": a["date"],
                "note": a["note"],
            }
            for a in ANCHOR_PRICES
        ],
        "base_tiers": BASE_TIERS,
    }


@app.get("/api/pricing/emr-schema")
def pricing_emr_schema():
    """获取EMR 9表字段Schema（用于前端展示字段完整度比对表）"""
    from pricing.emr_schema import EMR_TABLES
    return {
        "tables": {
            name: {
                "fields": info["fields"],
                "weight": info["weight"],
                "field_count": len(info["fields"]),
            }
            for name, info in EMR_TABLES.items()
        },
        "total_tables": len(EMR_TABLES),
        "total_fields": sum(len(info["fields"]) for info in EMR_TABLES.values()),
    }


@app.get("/api/pricing/examples")
def pricing_examples():
    """获取预设示例输入（用于前端一键填充演示）"""
    examples = _pricing_calc.get_example_inputs()
    return {
        name: {
            "dataset_name": inp.dataset_name,
            "description": inp.description,
            "data_source": inp.data_source,
            "authorization": inp.authorization,
            "modality": inp.modality,
            "covered_tables": inp.covered_tables,
            "has_lab_quantitative": inp.has_lab_quantitative,
            "annotation": inp.annotation,
            "desensitization": inp.desensitization,
            "specialty": inp.specialty,
            "followup_duration": inp.followup_duration,
            "delivery_format": inp.delivery_format,
            "supports_tee": inp.supports_tee,
            "has_property_registration": inp.has_property_registration,
            "target_scenario": inp.target_scenario,
            "patient_count": inp.patient_count,
            "record_count": inp.record_count,
            "image_count": inp.image_count,
            "storage_gb": inp.storage_gb,
        }
        for name, inp in examples.items()
    }


# ===================== Token 计费 API =====================

class TokenPricingRequest(BaseModel):
    disease_type: str = ""
    data_volume: int = 0
    data_modality: str = "文本EMR"
    has_annotation: bool = False
    has_followup: bool = False


@app.post("/api/pricing/token")
def token_pricing(req: TokenPricingRequest):
    """青岛数据集团 Token 计费体系"""
    inp = TokenPricingInputModel(
        disease_type=req.disease_type,
        data_volume=req.data_volume,
        data_modality=req.data_modality,
        has_annotation=req.has_annotation,
        has_followup=req.has_followup,
    )
    result = _token_model.calculate(inp)
    return {
        "total_tokens": result.total_tokens,
        "disease_coefficient": result.coefficient,
        "unit_price": result.unit_price,
        "total_price": result.total_price,
        "breakdown": result.breakdown,
    }


@app.get("/api/pricing/token/coefficients")
def token_coefficients():
    """获取 Token 计费疾病系数表"""
    return {"coefficients": _token_model.get_coefficients(), "modalities": _token_model.get_modalities()}


@app.get("/api/pricing/token/examples")
def token_examples():
    """获取 Token 计费示例"""
    return {"examples": [
        {"disease_type": "高血压", "data_volume": 5000, "data_modality": "文本EMR"},
        {"disease_type": "肿瘤", "data_volume": 3000, "data_modality": "影像DICOM", "has_annotation": True},
        {"disease_type": "罕见病", "data_volume": 1000, "data_modality": "多模态", "has_annotation": True, "has_followup": True},
    ]}


# ===================== 价格趋势 API =====================

@app.get("/api/pricing/market-trend")
def market_trend(exchange_id: Optional[str] = None, days: int = 90):
    """获取价格趋势（从 crawl_logs + datasets 历史）"""
    with get_db() as conn:
        # 按日期统计价格数据
        if exchange_id:
            rows = conn.execute(
                """SELECT date(captured_at) as date, COUNT(*) as count,
                          AVG(price_value) as avg_price,
                          MIN(price_value) as min_price,
                          MAX(price_value) as max_price
                   FROM datasets
                   WHERE exchange_id = ? AND price_type = 'fixed' AND captured_at >= date('now', ?)
                   GROUP BY date(captured_at)
                   ORDER BY date""",
                (exchange_id, f"-{days} days"),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT date(captured_at) as date, COUNT(*) as count,
                          AVG(price_value) as avg_price,
                          MIN(price_value) as min_price,
                          MAX(price_value) as max_price
                   FROM datasets
                   WHERE price_type = 'fixed' AND captured_at >= date('now', ?)
                   GROUP BY date(captured_at)
                   ORDER BY date""",
                (f"-{days} days",),
            ).fetchall()

        # 爬虫日志趋势
        log_rows = conn.execute(
            """SELECT date(finished_at) as date, COUNT(*) as crawl_count, SUM(items_count) as total_items
               FROM crawl_logs
               WHERE finished_at >= date('now', ?)
               GROUP BY date(finished_at)
               ORDER BY date""",
            (f"-{days} days",),
        ).fetchall()

        return {
            "price_trend": [dict(r) for r in rows],
            "crawl_trend": [dict(r) for r in log_rows],
            "days": days,
            "exchange_id": exchange_id,
        }


# ===================== 数据质量 API =====================

@app.get("/api/quality/scan/{dataset_id}")
def quality_scan(dataset_id: str):
    """对指定数据集执行质量扫描"""
    try:
        from storage.quality_engine import QualityEngine, get_quality_badge, get_quality_color
        engine = QualityEngine(DB_PATH)
        result = engine.scan_dataset(dataset_id)
        if result is None:
            raise HTTPException(status_code=404, detail="dataset not found")
        result["badge"] = get_quality_badge(result["overall_score"])
        result["color"] = get_quality_color(result["overall_score"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/quality/batch")
def quality_batch(exchange_id: Optional[str] = None):
    """批量扫描所有数据集质量"""
    try:
        from storage.quality_engine import QualityEngine, get_quality_badge, get_quality_color
        engine = QualityEngine(DB_PATH)
        results = engine.scan_all_datasets(exchange_id=exchange_id)
        for r in results:
            r["badge"] = get_quality_badge(r["overall_score"])
            r["color"] = get_quality_color(r["overall_score"])

        # 汇总统计
        total = len(results)
        avg_score = sum(r["overall_score"] for r in results) / total if total else 0
        excellent = sum(1 for r in results if r["overall_score"] >= 80)
        good = sum(1 for r in results if 60 <= r["overall_score"] < 80)
        poor = sum(1 for r in results if r["overall_score"] < 60)

        return {
            "total": total,
            "average_score": round(avg_score, 2),
            "excellent": excellent,
            "good": good,
            "poor": poor,
            "datasets": results,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/quality/history/{dataset_id}")
def quality_history(dataset_id: str, limit: int = 10):
    """获取数据集质量历史"""
    try:
        from storage.quality_engine import QualityEngine
        engine = QualityEngine(DB_PATH)
        return {"history": engine.get_quality_history(dataset_id, limit=limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/quality/exchange/{exchange_id}")
def quality_exchange_summary(exchange_id: str):
    """获取交易所质量汇总"""
    try:
        from storage.quality_engine import QualityEngine
        engine = QualityEngine(DB_PATH)
        return engine.get_exchange_quality_summary(exchange_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===================== 智能调度决策引擎 (ISDE) API =====================

class ISDECreateTaskRequest(BaseModel):
    exchange_id: str


class ISDEReviewRequest(BaseModel):
    task_id: str
    reviewer: str = "admin"
    action: str = "approve"  # approve / reject / modify
    comment: str = ""


@app.get("/api/isde/decisions")
def isde_decisions(exchange_id: Optional[str] = None):
    """智能决策引擎：返回各交易所的爬取决策建议（非自动执行）"""
    try:
        from scheduler.intelligent_decision_engine import IntelligentDecisionEngine, DecisionType
        engine = IntelligentDecisionEngine(DB_PATH)
        
        if exchange_id:
            decision = engine.make_decision(exchange_id)
            return {
                "exchange_id": decision.exchange_id,
                "decision": decision.decision.value,
                "confidence": round(decision.confidence, 4),
                "reason": decision.reason,
                "risk_level": decision.risk_level,
                "suggested_action": decision.suggested_action,
                "estimated_items": decision.estimated_items,
                "estimated_time": decision.estimated_time,
                "signals": decision.signals,
            }
        else:
            decisions = engine.generate_decisions_for_all()
            return {
                "total": len(decisions),
                "decisions": [
                    {
                        "exchange_id": d.exchange_id,
                        "decision": d.decision.value,
                        "confidence": round(d.confidence, 4),
                        "reason": d.reason,
                        "risk_level": d.risk_level,
                        "suggested_action": d.suggested_action,
                        "estimated_items": d.estimated_items,
                        "estimated_time": d.estimated_time,
                        "signals": d.signals,
                    }
                    for d in decisions
                ]
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/isde/approvals")
def isde_create_approval_task(req: ISDECreateTaskRequest):
    """创建审批任务：将决策转为待审批任务"""
    try:
        from scheduler.intelligent_decision_engine import IntelligentDecisionEngine
        from scheduler.approval_hub import ApprovalHub
        
        engine = IntelligentDecisionEngine(DB_PATH)
        hub = ApprovalHub(DB_PATH)
        
        decision = engine.make_decision(req.exchange_id)
        
        # 只有 RECOMMEND 和 MANUAL 类型的决策才创建审批任务
        if decision.decision.value in ("recommend", "manual"):
            task_id = hub.create_task(
                exchange_id=req.exchange_id,
                decision_type=decision.decision.value,
                confidence=decision.confidence,
                reason=decision.reason,
                suggested_action=decision.suggested_action,
            )
            return {
                "task_id": task_id,
                "exchange_id": req.exchange_id,
                "decision": decision.decision.value,
                "confidence": round(decision.confidence, 4),
                "reason": decision.reason,
                "status": "pending",
                "message": "审批任务已创建，请前往智能调度Tab确认",
            }
        else:
            return {
                "exchange_id": req.exchange_id,
                "decision": decision.decision.value,
                "confidence": round(decision.confidence, 4),
                "message": f"决策类型为 {decision.decision.value}，无需审批",
            }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/isde/approvals/review")
def isde_review_approval(req: ISDEReviewRequest):
    """审批任务：人工确认/拒绝/修改"""
    try:
        from scheduler.approval_hub import ApprovalHub
        hub = ApprovalHub(DB_PATH)
        success = hub.review_task(req.task_id, req.reviewer, req.action, req.comment)
        if not success:
            raise HTTPException(status_code=400, detail="审批失败：任务不存在或已处理")
        return {
            "task_id": req.task_id,
            "action": req.action,
            "reviewer": req.reviewer,
            "status": req.action,
            "message": f"任务已{req.action}",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/isde/approvals/pending")
def isde_pending_approvals(limit: int = 20):
    """获取待审批任务列表"""
    try:
        from scheduler.approval_hub import ApprovalHub
        hub = ApprovalHub(DB_PATH)
        tasks = hub.list_pending_tasks(limit=limit)
        stats = hub.get_task_stats()
        return {"tasks": tasks, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/isde/learning/{exchange_id}")
def isde_learning(exchange_id: str):
    """策略学习：获取某交易所的推荐策略"""
    try:
        from scheduler.learning_engine import StrategyLearningEngine
        engine = StrategyLearningEngine(DB_PATH)
        analysis = engine.analyze_patterns(exchange_id)
        recommendation = engine.recommend_strategy(exchange_id)
        return {
            "exchange_id": exchange_id,
            "analysis": analysis,
            "recommendation": recommendation,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===================== 买方需求匹配 API =====================

class DemandCreateRequest(BaseModel):
    """创建买方需求请求"""
    title: str
    description: str = ""
    buyer_name: str = ""
    buyer_contact: str = ""
    data_type: str = ""  # 文本EMR | 影像DICOM | 病理WSI | 超声视频 | 多模态融合
    subcategory: str = ""  # 影像 | 病历 | 检验 | 基因 | 药品 | 器械
    modality: str = ""
    specialty: str = ""
    target_scenario: str = ""  # 药企研发 | AI大模型训练 | 保险精算 | 科研
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    patient_count: int = 0
    record_count: int = 0
    storage_gb: float = 0
    followup_duration: str = ""
    desensitization: str = ""
    annotation: str = ""
    required_fields: List[str] = Field(default_factory=list)
    covered_tables: List[str] = Field(default_factory=list)
    exchange_id: str = ""
    priority: int = 3


class DemandStatusUpdate(BaseModel):
    status: str  # active | matched | closed | expired


@app.post("/api/demands")
def create_demand(req: DemandCreateRequest):
    """创建买方需求"""
    demand_id = str(uuid.uuid4())
    now = datetime.now().isoformat()
    
    with get_db() as conn:
        conn.execute(
            """INSERT INTO buyer_demands 
            (id, title, description, buyer_name, buyer_contact, data_type, subcategory,
             modality, specialty, target_scenario, min_price, max_price, patient_count,
             record_count, storage_gb, followup_duration, desensitization, annotation,
             required_fields, covered_tables, exchange_id, priority, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (demand_id, req.title, req.description, req.buyer_name, req.buyer_contact,
             req.data_type, req.subcategory, req.modality, req.specialty, req.target_scenario,
             req.min_price, req.max_price, req.patient_count, req.record_count, req.storage_gb,
             req.followup_duration, req.desensitization, req.annotation,
             json.dumps(req.required_fields, ensure_ascii=False),
             json.dumps(req.covered_tables, ensure_ascii=False),
             req.exchange_id, req.priority, "active", now, now)
        )
        conn.commit()
    
    return {"id": demand_id, "status": "active", "created_at": now}


@app.get("/api/demands")
def list_demands(status: Optional[str] = None, limit: int = 50):
    """列出买方需求"""
    with get_db() as conn:
        sql = "SELECT * FROM buyer_demands"
        params = []
        if status:
            sql += " WHERE status = ?"
            params.append(status)
        sql += " ORDER BY priority ASC, created_at DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return {"demands": [dict(r) for r in rows]}


@app.get("/api/demands/{demand_id}")
def get_demand(demand_id: str):
    """获取需求详情"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM buyer_demands WHERE id = ?", (demand_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="demand not found")
        return dict(row)


@app.post("/api/demands/{demand_id}/match")
def match_demand(demand_id: str, top_k: int = 10):
    """执行需求匹配"""
    from storage.matching_engine import DemandMatchingEngine, DemandSpec
    
    with get_db() as conn:
        row = conn.execute("SELECT * FROM buyer_demands WHERE id = ?", (demand_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="demand not found")
        
        demand = DemandSpec(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            data_type=row["data_type"] or "",
            subcategory=row["subcategory"] or "",
            modality=row["modality"] or "",
            specialty=row["specialty"] or "",
            target_scenario=row["target_scenario"] or "",
            min_price=row["min_price"],
            max_price=row["max_price"],
            patient_count=row["patient_count"] or 0,
            record_count=row["record_count"] or 0,
            storage_gb=row["storage_gb"] or 0,
            followup_duration=row["followup_duration"] or "",
            desensitization=row["desensitization"] or "",
            annotation=row["annotation"] or "",
            required_fields=json.loads(row["required_fields"]) if row["required_fields"] else [],
            covered_tables=json.loads(row["covered_tables"]) if row["covered_tables"] else [],
            exchange_id=row["exchange_id"] or "",
        )
    
    engine = DemandMatchingEngine(DB_PATH)
    matches = engine.match_all(demand, top_k=top_k)
    saved = engine.save_matches(demand_id, matches)
    
    return {
        "demand_id": demand_id,
        "matches_count": len(matches),
        "saved": saved,
        "matches": [
            {
                "dataset_id": m.dataset_id,
                "match_score": round(m.match_score, 2),
                "keyword_score": round(m.keyword_score, 2),
                "price_score": round(m.price_score, 2),
                "type_score": round(m.type_score, 2),
                "field_score": round(m.field_score, 2),
                "quality_score": round(m.quality_score, 2),
                "reasons": m.match_reasons,
            }
            for m in matches
        ]
    }


@app.get("/api/demands/{demand_id}/matches")
def get_demand_matches(demand_id: str, min_score: float = 0):
    """获取需求匹配结果"""
    from storage.matching_engine import DemandMatchingEngine
    engine = DemandMatchingEngine(DB_PATH)
    matches = engine.get_matches(demand_id, min_score=min_score)
    return {"demand_id": demand_id, "matches": matches}


@app.put("/api/demands/{demand_id}/status")
def update_demand_status(demand_id: str, req: DemandStatusUpdate):
    """更新需求状态"""
    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE buyer_demands SET status = ?, updated_at = ? WHERE id = ?",
            (req.status, datetime.now().isoformat(), demand_id)
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="demand not found")
    return {"demand_id": demand_id, "status": req.status}


# ===================== 智能助手前端 (Agent Assistant) =====================

try:
    from agent.app import router as agent_router
    app.include_router(agent_router)

    # Agent Assistant 静态文件
    agent_static_dir = os.path.join(PROJECT_ROOT, "agent", "static")
    agent_assets = {
        "app.js": ("app.js", "application/javascript"),
        "style.css": ("style.css", "text/css"),
        "markdown-it.min.js": (
            os.path.join("vendor", "node_modules", "markdown-it", "dist", "markdown-it.min.js"),
            "application/javascript",
        ),
        "echarts.min.js": (
            os.path.join("vendor", "node_modules", "echarts", "dist", "echarts.min.js"),
            "application/javascript",
        ),
        "lucide.min.js": (
            os.path.join("vendor", "node_modules", "lucide", "dist", "umd", "lucide.min.js"),
            "application/javascript",
        ),
    }

    @app.get("/api/agent/ui-health", include_in_schema=False)
    def agent_ui_health():
        return {
            "static_dir": agent_static_dir,
            "directory_exists": os.path.isdir(agent_static_dir),
            "files": {
                name: os.path.isfile(os.path.join(agent_static_dir, name))
                for name in ("index.html", "style.css", "app.js")
            },
        }

    @app.get("/agent-static/{filename}", include_in_schema=False)
    def serve_agent_asset(filename: str):
        """仅提供助手页面声明过的静态资源，避免路径穿越。"""
        asset = agent_assets.get(filename)
        if not asset:
            raise HTTPException(status_code=404, detail="asset not found")
        relative_path, media_type = asset
        asset_path = os.path.join(agent_static_dir, relative_path)
        if not os.path.isfile(asset_path):
            raise HTTPException(status_code=404, detail="asset not found")
        with open(asset_path, "rb") as asset_file:
            return Response(content=asset_file.read(), media_type=media_type)

    @app.get("/agent")
    def serve_agent_index():
        """智能助手前端入口"""
        index_path = os.path.join(agent_static_dir, "index.html")
        with open(index_path, "r", encoding="utf-8") as index_file:
            return HTMLResponse(index_file.read())

    print("[Agent Assistant] 智能助手模块已加载，访问 /agent 使用")
except ImportError as e:
    print(f"[Agent Assistant] 模块加载失败: {e}")


# ===================== 静态前端 =====================
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

hub_frontend_dir = os.path.abspath(os.path.join(PROJECT_ROOT, "..", "data-exchange-hub", "frontend"))
if os.path.exists(hub_frontend_dir):
    app.mount("/hub-assets", StaticFiles(directory=hub_frontend_dir), name="hub_assets")


@app.get("/")
def serve_index():
    return RedirectResponse("/hub")


@app.get("/hub", include_in_schema=False)
@app.get("/hub/index.html", include_in_schema=False)
def serve_hub():
    hub_index = os.path.join(hub_frontend_dir, "index.html")
    if os.path.exists(hub_index):
        return FileResponse(hub_index)
    return RedirectResponse("/intelligence")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/intelligence", include_in_schema=False)
def serve_intelligence_dashboard():
    return FileResponse(os.path.join(static_dir, "intelligence.html"))


@app.get("/price-intelligence", include_in_schema=False)
def serve_price_intelligence():
    return FileResponse(os.path.join(static_dir, "price-intelligence.html"))


@app.get("/legacy-hub", include_in_schema=False)
def open_legacy_hub():
    return RedirectResponse("/hub")


@app.get("/health")
def health():
    from intelligence import get_intelligence_service
    services = get_intelligence_service(DB_PATH).service_status()
    scheduler = next((item for item in services if item["service_name"] == "scheduler"), None)
    return {"status": "ok", "db": os.path.exists(DB_PATH), "scheduler_healthy": bool(scheduler and scheduler["healthy"]), "services": services}
