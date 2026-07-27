"""数据交易所聚合平台 - FastAPI 后端"""
import json
import os
import sqlite3
import sys
from contextlib import contextmanager
from typing import List, Optional

# 将项目根目录加入路径，确保能导入 scraper 包
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "data_exchange.db")

app = FastAPI(title="中国数据交易所医疗数据聚合平台")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        # NULLS LAST for price_value
        nulls = "NULLS LAST" if sort_by == "price_value" and order == "DESC" else ""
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


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: str):
    """获取单个数据集详情"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            return {"error": "not found"}, 404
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


@app.post("/api/crawl/{exchange_id}")
def trigger_crawl(exchange_id: str, keyword: str = "医疗", max_pages: int = 5):
    """触发指定交易所的爬虫（同步运行）"""
    # 异步调度：实际应接入任务队列，这里直接执行
    if exchange_id == "hzdex":
        from scraper.hangzhou import HangzhouScraper
        scraper = HangzhouScraper(DB_PATH)
        items = scraper.list_products(keyword=keyword, max_pages=max_pages)
        scraper.save(items)
        return {"exchange": exchange_id, "items": len(items), "status": "success"}
    return {"error": f"scraper for {exchange_id} not implemented"}, 400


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


# 静态前端
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(static_dir, "index.html"))


@app.get("/health")
def health():
    return {"status": "ok", "db": os.path.exists(DB_PATH)}
