"""
数据交易所聚合平台 - API服务
基于 FastAPI 构建，提供数据集查询、联系方式管理、资讯聚合等功能
"""
import csv
import io
import os
import json
import re
import time
import logging
from datetime import datetime
from typing import Optional, List
from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import get_db, init_db
from scraper import scrape_platform, scrape_all_platforms, PLATFORM_CONFIG
from news_fetcher import fetch_all_news, get_news
from seed_data import seed
import scheduler
import enhanced_news
import realtime_scraper

# 性能日志
logger = logging.getLogger("API_Performance")
logger.setLevel(logging.INFO)
_perf_log_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "performance.log")
_perf_fh = logging.FileHandler(_perf_log_path, encoding='utf-8')
_perf_fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
logger.addHandler(_perf_fh)
logger.addHandler(logging.StreamHandler())

def perf_log(func_name: str = ""):
    """API性能日志装饰器：记录请求参数、响应数据量、执行时间"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            name = func_name or func.__name__
            start = time.perf_counter()
            # 提取关键参数
            params = {k: v for k, v in kwargs.items() if v is not None and v != ""}
            logger.info(f"[{name}] 请求参数: {json.dumps(params, ensure_ascii=False, default=str)[:200]}")
            try:
                result = func(*args, **kwargs)
                elapsed = (time.perf_counter() - start) * 1000
                # 提取响应数据量
                if isinstance(result, dict):
                    total = result.get("total", result.get("total_datasets", result.get("total_platforms", "?")))
                    data_len = len(result.get("data", result.get("platforms", [])))
                    logger.info(f"[{name}] 响应: {total}条记录, {data_len}条数据, 耗时: {elapsed:.1f}ms")
                elif isinstance(result, list):
                    logger.info(f"[{name}] 响应: {len(result)}条记录, 耗时: {elapsed:.1f}ms")
                else:
                    logger.info(f"[{name}] 响应类型: {type(result).__name__}, 耗时: {elapsed:.1f}ms")
                return result
            except Exception as e:
                elapsed = (time.perf_counter() - start) * 1000
                logger.error(f"[{name}] 异常: {str(e)[:100]}, 耗时: {elapsed:.1f}ms")
                raise
        return wrapper
    return decorator

# 初始化
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "frontend")

app = FastAPI(
    title="数据交易所聚合平台 API",
    description="聚合多平台数据集信息，提供数据源定位、联系方式管理和全球资讯",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== 数据模型 ====================

class ContactUpdate(BaseModel):
    phone: Optional[str] = None
    phone_type: str = "business"
    verification_status: str = "verified"
    verification_note: Optional[str] = None
    source: Optional[str] = None
    search_clues: Optional[str] = None


class DatasetUpdate(BaseModel):
    verification_status: Optional[str] = None
    verification_note: Optional[str] = None
    source_url: Optional[str] = None


class DataSourceUpdate(BaseModel):
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    source_type: Optional[str] = None
    access_method: Optional[str] = None
    description: Optional[str] = None
    verification_status: Optional[str] = None


# ==================== 启动事件 ====================

@app.on_event("startup")
def startup():
    init_db()
    # 数据库已通过 rebuild_db.py 重建，无需重复种子


# ==================== 数据集 API ====================

@app.get("/api/datasets")
def list_datasets(
    platform: Optional[str] = None,
    category: Optional[str] = None,
    provider: Optional[str] = None,
    keyword: Optional[str] = None,
    verification_status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """获取数据集列表，支持多维度筛选"""
    with get_db() as conn:
        where_parts = ["1=1"]
        params = []
        if platform:
            where_parts.append("platform_code = ?")
            params.append(platform)
        if category:
            where_parts.append("category = ?")
            params.append(category)
        if provider:
            where_parts.append("provider LIKE ?")
            params.append(f"%{provider}%")
        if keyword:
            where_parts.append("(name LIKE ? OR description LIKE ?)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])
        if verification_status:
            where_parts.append("verification_status = ?")
            params.append(verification_status)

        where_clause = " AND ".join(where_parts)
        offset = (page - 1) * page_size

        total = conn.execute(
            f"SELECT COUNT(*) as cnt FROM datasets WHERE {where_clause}", params
        ).fetchone()["cnt"]

        rows = conn.execute(
            f"""SELECT * FROM datasets WHERE {where_clause}
                ORDER BY published_date DESC, id DESC
                LIMIT ? OFFSET ?""",
            params + [page_size, offset]
        ).fetchall()

        datasets = []
        for r in rows:
            ds = dict(r)
            # 获取联系方式
            contacts = conn.execute(
                "SELECT * FROM contacts WHERE dataset_id = ?", (ds["id"],)
            ).fetchall()
            ds["contacts"] = [dict(c) for c in contacts]
            # 获取数据源
            sources = conn.execute(
                "SELECT * FROM data_sources WHERE dataset_id = ?", (ds["id"],)
            ).fetchall()
            ds["data_sources"] = [dict(s) for s in sources]
            datasets.append(ds)

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "data": datasets,
        }


@app.get("/api/datasets/{dataset_id}")
def get_dataset(dataset_id: int):
    """获取数据集详情"""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise HTTPException(404, "数据集不存在")
        ds = dict(row)
        contacts = conn.execute("SELECT * FROM contacts WHERE dataset_id = ?", (dataset_id,)).fetchall()
        ds["contacts"] = [dict(c) for c in contacts]
        sources = conn.execute("SELECT * FROM data_sources WHERE dataset_id = ?", (dataset_id,)).fetchall()
        ds["data_sources"] = [dict(s) for s in sources]
        return ds


@app.put("/api/datasets/{dataset_id}")
def update_dataset(dataset_id: int, update: DatasetUpdate):
    """更新数据集信息（验证状态等）"""
    with get_db() as conn:
        row = conn.execute("SELECT id FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise HTTPException(404, "数据集不存在")

        updates = []
        params = []
        if update.verification_status:
            updates.append("verification_status = ?")
            params.append(update.verification_status)
        if update.verification_note is not None:
            updates.append("verification_note = ?")
            params.append(update.verification_note)
        if update.source_url is not None:
            updates.append("source_url = ?")
            params.append(update.source_url)
        updates.append("updated_at = datetime('now', 'localtime')")

        if updates:
            conn.execute(
                f"UPDATE datasets SET {', '.join(updates)} WHERE id = ?",
                params + [dataset_id]
            )
        return {"success": True, "message": "更新成功"}


# ==================== 联系方式 API ====================

@app.get("/api/datasets/{dataset_id}/contacts")
def get_contacts(dataset_id: int):
    """获取数据集的联系方式"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM contacts WHERE dataset_id = ?", (dataset_id,)).fetchall()
        return [dict(r) for r in rows]


@app.put("/api/contacts/{contact_id}")
def update_contact(contact_id: int, update: ContactUpdate):
    """更新联系方式（用户可点击添加/修改电话号码）"""
    with get_db() as conn:
        row = conn.execute("SELECT id FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        if not row:
            raise HTTPException(404, "联系方式记录不存在")

        updates = []
        params = []
        if update.phone is not None:
            updates.append("phone = ?")
            params.append(update.phone)
        if update.phone_type:
            updates.append("phone_type = ?")
            params.append(update.phone_type)
        if update.verification_status:
            updates.append("verification_status = ?")
            params.append(update.verification_status)
        if update.verification_note is not None:
            updates.append("verification_note = ?")
            params.append(update.verification_note)
        if update.source is not None:
            updates.append("source = ?")
            params.append(update.source)
        if update.search_clues is not None:
            updates.append("search_clues = ?")
            params.append(update.search_clues)
        updates.append("updated_at = datetime('now', 'localtime')")

        if updates:
            conn.execute(
                f"UPDATE contacts SET {', '.join(updates)} WHERE id = ?",
                params + [contact_id]
            )
        return {"success": True, "message": "联系方式更新成功"}


@app.post("/api/datasets/{dataset_id}/contacts")
def add_contact(dataset_id: int, contact: ContactUpdate):
    """为数据集添加新的联系方式"""
    with get_db() as conn:
        row = conn.execute("SELECT id, provider FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise HTTPException(404, "数据集不存在")

        cursor = conn.execute("""
            INSERT INTO contacts (dataset_id, provider, phone, phone_type, verification_status,
                                   verification_note, source, search_clues)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            dataset_id, row["provider"], contact.phone, contact.phone_type,
            contact.verification_status or "unverified", contact.verification_note,
            contact.source, contact.search_clues
        ))
        return {"success": True, "id": cursor.lastrowid, "message": "联系方式添加成功"}


# ==================== 数据源 API ====================

@app.put("/api/data-sources/{source_id}")
def update_data_source(source_id: int, update: DataSourceUpdate):
    """更新数据源定位信息"""
    with get_db() as conn:
        row = conn.execute("SELECT id FROM data_sources WHERE id = ?", (source_id,)).fetchone()
        if not row:
            raise HTTPException(404, "数据源记录不存在")

        updates = []
        params = []
        for field in ["source_name", "source_url", "source_type", "access_method", "description", "verification_status"]:
            val = getattr(update, field)
            if val is not None:
                updates.append(f"{field} = ?")
                params.append(val)

        if updates:
            conn.execute(
                f"UPDATE data_sources SET {', '.join(updates)} WHERE id = ?",
                params + [source_id]
            )
        return {"success": True, "message": "数据源信息更新成功"}


# ==================== 采集 API ====================

@app.get("/api/platforms")
def list_platforms():
    """获取所有平台列表"""
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM platforms ORDER BY code").fetchall()
        platforms = []
        for r in rows:
            p = dict(r)
            count = conn.execute(
                "SELECT COUNT(*) as cnt FROM datasets WHERE platform_code = ?", (p["code"],)
            ).fetchone()["cnt"]
            p["dataset_count"] = count
            platforms.append(p)
        return platforms


@app.post("/api/scrape/{platform_code}")
def trigger_scrape(platform_code: str, keyword: str = ""):
    """触发指定平台的数据采集"""
    if platform_code == "all":
        results = scrape_all_platforms(keyword)
        return {"results": results}
    else:
        result = scrape_platform(platform_code, keyword)
        return result


# ==================== Selenium 爬虫 API ====================

@app.post("/api/selenium/scrape/{platform_code}")
def selenium_scrape(platform_code: str):
    """触发Selenium动态爬虫抓取指定平台"""
    try:
        from selenium_scraper import run_scraper
        result = run_scraper(platform_code, headless=True)
        return result
    except ImportError:
        return {"success": False, "message": "Selenium爬虫未安装，请运行: pip install selenium"}
    except Exception as e:
        return {"success": False, "message": str(e), "platform": platform_code}


@app.post("/api/selenium/scrape-all")
def selenium_scrape_all():
    """触发全量Selenium爬虫抓取"""
    try:
        from selenium_scraper import run_all_scrapers
        results = run_all_scrapers(headless=True)
        return {"results": results, "total": len(results)}
    except ImportError:
        return {"success": False, "message": "Selenium爬虫未安装，请运行: pip install selenium"}
    except Exception as e:
        return {"success": False, "message": str(e)}


@app.get("/api/selenium/report")
def selenium_report():
    """获取最近一次爬虫诊断报告"""
    import os
    report_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scraper_report.json")
    if os.path.exists(report_path):
        with open(report_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"message": "暂无诊断报告，请先运行全量抓取"}


# ==================== 实时联网抓取 API ====================

@app.post("/api/realtime/scrape/{platform_code}")
def realtime_scrape_platform(platform_code: str):
    """实时抓取单个平台数据（联网，非数据库缓存）"""
    try:
        result = realtime_scraper.scrape_platform_realtime(platform_code)
        # 顺便存入数据库
        saved = 0
        if result.get("data"):
            with get_db() as conn:
                from database import get_platform_id
                platform_id = get_platform_id(conn, platform_code)
                for item in result["data"]:
                    existing = conn.execute(
                        "SELECT id FROM datasets WHERE name = ? AND platform_code = ?",
                        (item.get("name"), platform_code)
                    ).fetchone()
                    if existing:
                        continue
                    conn.execute("""
                        INSERT INTO datasets (name, description, provider, platform_id, platform_code,
                                               category, price, source_url, source_type, published_date,
                                               verification_status, verification_note)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        item.get("name", ""), item.get("description", ""), item.get("provider", ""),
                        platform_id, platform_code, item.get("category", ""),
                        item.get("price", "面议"), item.get("source_url"), "实时抓取",
                        datetime.now().strftime("%Y-%m-%d"), "verified",
                        f"实时抓取自{result['platform_name']}，时间: {result['timestamp']}"
                    ))
                    saved += 1
        result["saved_to_db"] = saved
        return result
    except Exception as e:
        return {"success": False, "platform": platform_code, "message": str(e), "total": 0, "data": []}


@app.post("/api/realtime/scrape-all")
def realtime_scrape_all():
    """实时抓取所有平台数据"""
    try:
        result = realtime_scraper.scrape_all_realtime()
        return result
    except Exception as e:
        return {"success": False, "message": str(e)}


@app.post("/api/realtime/news")
def realtime_fetch_news(source: Optional[str] = None):
    """实时抓取资讯（联网，支持指定源）"""
    try:
        result = realtime_scraper.fetch_news_realtime(source_code=source)
        # 存入数据库
        saved = 0
        if result.get("data"):
            with get_db() as conn:
                for item in result["data"]:
                    existing = conn.execute(
                        "SELECT id FROM news WHERE title = ? AND source_name = ?",
                        (item.get("title"), item.get("source"))
                    ).fetchone()
                    if existing:
                        continue
                    conn.execute("""
                        INSERT INTO news (title, summary, source_name, source_url,
                                          published_at, is_active, category)
                        VALUES (?, ?, ?, ?, ?, 1, '实时抓取')
                    """, (
                        item.get("title", ""), item.get("summary", ""),
                        item.get("source", ""), item.get("url", ""),
                        item.get("date", "")
                    ))
                    saved += 1
        result["saved_to_db"] = saved
        return result
    except Exception as e:
        return {"success": False, "message": str(e), "total": 0, "data": []}


@app.get("/api/realtime/platforms")
def realtime_platforms():
    """获取支持实时抓取的平台列表"""
    return {
        "platforms": [
            {"code": code, "name": cfg["name"], "url": cfg["url"], "phone": cfg.get("phone")}
            for code, cfg in realtime_scraper.PLATFORM_RT_CONFIG.items()
        ],
        "news_sources": [
            {"code": code, "name": cfg["name"], "url": cfg["url"]}
            for code, cfg in realtime_scraper.NEWS_SOURCES.items()
        ],
    }

@app.get("/api/news")
def list_news(
    limit: int = Query(50, ge=1, le=200),
    category: Optional[str] = None,
):
    """获取资讯列表"""
    return get_news(limit=limit, category=category)


@app.post("/api/news/refresh")
def refresh_news():
    """手动刷新资讯"""
    result = fetch_all_news()
    return result


# ==================== 统计 API ====================

@app.get("/api/stats")
def get_stats():
    """获取统计数据"""
    with get_db() as conn:
        total_datasets = conn.execute("SELECT COUNT(*) as cnt FROM datasets").fetchone()["cnt"]
        total_platforms = conn.execute("SELECT COUNT(*) as cnt FROM platforms").fetchone()["cnt"]
        verified = conn.execute("SELECT COUNT(*) as cnt FROM datasets WHERE verification_status = 'verified'").fetchone()["cnt"]
        unverified = conn.execute("SELECT COUNT(*) as cnt FROM datasets WHERE verification_status = 'unverified'").fetchone()["cnt"]
        unknown_contacts = conn.execute("SELECT COUNT(*) as cnt FROM contacts WHERE verification_status = 'unknown'").fetchone()["cnt"]
        verified_contacts = conn.execute("SELECT COUNT(*) as cnt FROM contacts WHERE verification_status = 'verified'").fetchone()["cnt"]
        total_news = conn.execute("SELECT COUNT(*) as cnt FROM news WHERE is_active = 1").fetchone()["cnt"]

        # 按平台统计
        platform_stats = conn.execute("""
            SELECT platform_code, COUNT(*) as cnt
            FROM datasets GROUP BY platform_code ORDER BY cnt DESC
        """).fetchall()

        # 按分类统计
        category_stats = conn.execute("""
            SELECT category, COUNT(*) as cnt
            FROM datasets GROUP BY category ORDER BY cnt DESC
        """).fetchall()

        # 按提供方统计
        provider_stats = conn.execute("""
            SELECT provider, COUNT(*) as cnt
            FROM datasets GROUP BY provider ORDER BY cnt DESC
        """).fetchall()

        return {
            "total_datasets": total_datasets,
            "total_platforms": total_platforms,
            "verified_datasets": verified,
            "unverified_datasets": unverified,
            "unknown_contacts": unknown_contacts,
            "verified_contacts": verified_contacts,
            "total_news": total_news,
            "platform_stats": [dict(r) for r in platform_stats],
            "category_stats": [dict(r) for r in category_stats],
            "provider_stats": [dict(r) for r in provider_stats],
        }


# ==================== 导出 API ====================

@app.get("/api/export/csv")
def export_csv(
    platform: Optional[str] = None,
    category: Optional[str] = None,
):
    """导出数据集为CSV"""
    with get_db() as conn:
        query = "SELECT * FROM datasets WHERE 1=1"
        params = []
        if platform:
            query += " AND platform_code = ?"
            params.append(platform)
        if category:
            query += " AND category = ?"
            params.append(category)
        query += " ORDER BY id"

        rows = conn.execute(query, params).fetchall()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "ID", "名称", "描述", "提供方", "平台代码", "分类",
            "价格", "数据量", "质量评分", "来源URL", "来源类型",
            "发布日期", "验证状态", "验证备注", "创建时间"
        ])
        for r in rows:
            writer.writerow([
                r["id"], r["name"], r["description"], r["provider"],
                r["platform_code"], r["category"], r["price"],
                r["data_volume"], r["quality_score"], r["source_url"] or "",
                r["source_type"], r["published_date"], r["verification_status"],
                r["verification_note"] or "", r["created_at"]
            ])

        output.seek(0)
        filename = f"datasets_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        return StreamingResponse(
            iter([output.getvalue().encode('utf-8-sig')]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )


# ==================== 数据需求 API ====================

@app.get("/api/demands")
def list_demands(status: Optional[str] = None):
    """获取需求列表，支持 status 筛选"""
    try:
        with get_db() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM data_demands WHERE status = ? ORDER BY created_at DESC",
                    (status,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM data_demands ORDER BY created_at DESC"
                ).fetchall()
            return [dict(r) for r in rows]
    except Exception as e:
        raise HTTPException(500, f"获取需求列表失败: {e}")


@app.post("/api/demands")
def create_demand(data: dict = Body(...)):
    """发布新需求"""
    try:
        title = data.get("title")
        if not title:
            raise HTTPException(400, "title 不能为空")
        with get_db() as conn:
            cursor = conn.execute("""
                INSERT INTO data_demands
                    (title, description, data_type, region, budget,
                     contact_name, contact_phone, contact_email, status, matched_platforms)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                title, data.get("description"), data.get("data_type"),
                data.get("region"), data.get("budget"),
                data.get("contact_name"), data.get("contact_phone"),
                data.get("contact_email"), data.get("status", "open"),
                data.get("matched_platforms")
            ))
            return {"success": True, "id": cursor.lastrowid, "message": "需求发布成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"发布需求失败: {e}")


@app.put("/api/demands/{demand_id}")
def update_demand(demand_id: int, data: dict = Body(...)):
    """更新需求"""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT id FROM data_demands WHERE id = ?", (demand_id,)).fetchone()
            if not row:
                raise HTTPException(404, "需求不存在")
            allowed = ["title", "description", "data_type", "region", "budget",
                       "contact_name", "contact_phone", "contact_email",
                       "status", "matched_platforms"]
            updates = []
            params = []
            for field in allowed:
                if field in data:
                    updates.append(f"{field} = ?")
                    params.append(data[field])
            updates.append("updated_at = datetime('now', 'localtime')")
            conn.execute(
                f"UPDATE data_demands SET {', '.join(updates)} WHERE id = ?",
                params + [demand_id]
            )
            return {"success": True, "message": "需求更新成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"更新需求失败: {e}")


@app.delete("/api/demands/{demand_id}")
def delete_demand(demand_id: int):
    """删除需求"""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT id FROM data_demands WHERE id = ?", (demand_id,)).fetchone()
            if not row:
                raise HTTPException(404, "需求不存在")
            conn.execute("DELETE FROM data_demands WHERE id = ?", (demand_id,))
            return {"success": True, "message": "需求已删除"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"删除需求失败: {e}")


@app.post("/api/demands/{demand_id}/match")
def match_demand(demand_id: int):
    """根据需求类型和地区匹配有相关数据的平台"""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT * FROM data_demands WHERE id = ?", (demand_id,)).fetchone()
            if not row:
                raise HTTPException(404, "需求不存在")
            demand = dict(row)
            data_type = demand.get("data_type")
            region = demand.get("region")

            where_parts = ["1=1"]
            params = []
            if data_type:
                where_parts.append("category = ?")
                params.append(data_type)
            if region:
                where_parts.append("(region = ? OR region IS NULL OR region = '')")
                params.append(region)
            where_clause = " AND ".join(where_parts)

            # 按平台聚合匹配到的数据集
            rows = conn.execute(f"""
                SELECT platform_code, COUNT(*) as cnt, MIN(price) as min_price, MAX(price) as max_price
                FROM datasets WHERE {where_clause}
                GROUP BY platform_code ORDER BY cnt DESC
            """, params).fetchall()

            matched = []
            platform_codes = [r["platform_code"] for r in rows]
            for r in rows:
                pinfo = conn.execute(
                    "SELECT code, name, url, phone FROM platforms WHERE code = ?",
                    (r["platform_code"],)
                ).fetchone()
                matched.append({
                    "platform_code": r["platform_code"],
                    "platform_name": dict(pinfo)["name"] if pinfo else r["platform_code"],
                    "url": dict(pinfo)["url"] if pinfo else None,
                    "phone": dict(pinfo)["phone"] if pinfo else None,
                    "matched_count": r["cnt"],
                    "min_price": r["min_price"],
                    "max_price": r["max_price"],
                })

            # 将匹配结果写回需求记录
            conn.execute(
                "UPDATE data_demands SET matched_platforms = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (json.dumps(matched, ensure_ascii=False), demand_id)
            )

            return {
                "demand_id": demand_id,
                "data_type": data_type,
                "region": region,
                "matched_platforms": matched,
                "total": len(matched),
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"匹配平台失败: {e}")


# ==================== 平台评分 API ====================
# 注意：/api/ratings/summary 必须在 /api/ratings/{platform_code} 之前定义

@app.get("/api/ratings/summary")
def ratings_summary():
    """所有平台评分汇总"""
    try:
        with get_db() as conn:
            rows = conn.execute("""
                SELECT
                    r.platform_code,
                    p.name as platform_name,
                    COUNT(r.id) as rating_count,
                    AVG(r.rating) as avg_rating,
                    AVG(r.data_quality_score) as avg_quality,
                    AVG(r.service_score) as avg_service,
                    AVG(r.price_score) as avg_price
                FROM platform_ratings r
                LEFT JOIN platforms p ON p.code = r.platform_code
                GROUP BY r.platform_code
                ORDER BY avg_rating DESC
            """).fetchall()
            return {
                "platforms": [
                    {
                        "platform_code": r["platform_code"],
                        "platform_name": r["platform_name"] or r["platform_code"],
                        "rating_count": r["rating_count"],
                        "avg_rating": round(r["avg_rating"], 2) if r["avg_rating"] is not None else None,
                        "avg_quality": round(r["avg_quality"], 2) if r["avg_quality"] is not None else None,
                        "avg_service": round(r["avg_service"], 2) if r["avg_service"] is not None else None,
                        "avg_price": round(r["avg_price"], 2) if r["avg_price"] is not None else None,
                    }
                    for r in rows
                ]
            }
    except Exception as e:
        raise HTTPException(500, f"获取评分汇总失败: {e}")


@app.get("/api/ratings/{platform_code}")
def get_ratings(platform_code: str):
    """获取平台评分"""
    try:
        with get_db() as conn:
            rows = conn.execute("""
                SELECT * FROM platform_ratings WHERE platform_code = ?
                ORDER BY created_at DESC
            """, (platform_code,)).fetchall()
            agg = conn.execute("""
                SELECT COUNT(*) as cnt, AVG(rating) as avg_rating,
                       AVG(data_quality_score) as avg_quality,
                       AVG(service_score) as avg_service,
                       AVG(price_score) as avg_price
                FROM platform_ratings WHERE platform_code = ?
            """, (platform_code,)).fetchone()
            return {
                "platform_code": platform_code,
                "total": dict(agg)["cnt"],
                "avg_rating": round(dict(agg)["avg_rating"], 2) if dict(agg)["avg_rating"] is not None else None,
                "avg_quality": round(dict(agg)["avg_quality"], 2) if dict(agg)["avg_quality"] is not None else None,
                "avg_service": round(dict(agg)["avg_service"], 2) if dict(agg)["avg_service"] is not None else None,
                "avg_price": round(dict(agg)["avg_price"], 2) if dict(agg)["avg_price"] is not None else None,
                "ratings": [dict(r) for r in rows],
            }
    except Exception as e:
        raise HTTPException(500, f"获取平台评分失败: {e}")


@app.post("/api/ratings")
def submit_rating(data: dict = Body(...)):
    """提交评分（1-5星）"""
    try:
        platform_code = data.get("platform_code")
        rating = data.get("rating")
        if not platform_code:
            raise HTTPException(400, "platform_code 不能为空")
        if rating is None:
            raise HTTPException(400, "rating 不能为空")
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            raise HTTPException(400, "rating 必须是整数")
        if rating < 1 or rating > 5:
            raise HTTPException(400, "rating 必须在 1-5 之间")

        with get_db() as conn:
            cursor = conn.execute("""
                INSERT INTO platform_ratings
                    (platform_code, dataset_id, user_name, rating, comment,
                     data_quality_score, service_score, price_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                platform_code, data.get("dataset_id"), data.get("user_name"),
                rating, data.get("comment"),
                data.get("data_quality_score"), data.get("service_score"),
                data.get("price_score")
            ))
            return {"success": True, "id": cursor.lastrowid, "message": "评分提交成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"提交评分失败: {e}")


# ==================== API密钥管理 API ====================

@app.get("/api/api-keys")
def list_api_keys():
    """获取所有密钥"""
    try:
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM api_keys ORDER BY created_at DESC").fetchall()
            keys = []
            for r in rows:
                item = dict(r)
                # 脱敏显示
                if item.get("api_key"):
                    item["api_key_masked"] = item["api_key"][:4] + "****" + item["api_key"][-4:] if len(item["api_key"]) > 8 else "****"
                if item.get("api_secret"):
                    item["api_secret_masked"] = "****"
                if item.get("access_token"):
                    item["access_token_masked"] = "****"
                keys.append(item)
            return keys
    except Exception as e:
        raise HTTPException(500, f"获取密钥列表失败: {e}")


@app.post("/api/api-keys")
def add_api_key(data: dict = Body(...)):
    """添加密钥"""
    try:
        platform_code = data.get("platform_code")
        if not platform_code:
            raise HTTPException(400, "platform_code 不能为空")
        with get_db() as conn:
            cursor = conn.execute("""
                INSERT INTO api_keys
                    (platform_code, api_key, api_secret, access_token, token_expires,
                     status, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                platform_code, data.get("api_key"), data.get("api_secret"),
                data.get("access_token"), data.get("token_expires"),
                data.get("status", "active"), data.get("description")
            ))
            return {"success": True, "id": cursor.lastrowid, "message": "密钥添加成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"添加密钥失败: {e}")


@app.put("/api/api-keys/{key_id}")
def update_api_key(key_id: int, data: dict = Body(...)):
    """更新密钥"""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT id FROM api_keys WHERE id = ?", (key_id,)).fetchone()
            if not row:
                raise HTTPException(404, "密钥不存在")
            allowed = ["platform_code", "api_key", "api_secret", "access_token",
                       "token_expires", "status", "description"]
            updates = []
            params = []
            for field in allowed:
                if field in data:
                    updates.append(f"{field} = ?")
                    params.append(data[field])
            updates.append("updated_at = datetime('now', 'localtime')")
            conn.execute(
                f"UPDATE api_keys SET {', '.join(updates)} WHERE id = ?",
                params + [key_id]
            )
            return {"success": True, "message": "密钥更新成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"更新密钥失败: {e}")


@app.delete("/api/api-keys/{key_id}")
def delete_api_key(key_id: int):
    """删除密钥"""
    try:
        with get_db() as conn:
            row = conn.execute("SELECT id FROM api_keys WHERE id = ?", (key_id,)).fetchone()
            if not row:
                raise HTTPException(404, "密钥不存在")
            conn.execute("DELETE FROM api_keys WHERE id = ?", (key_id,))
            return {"success": True, "message": "密钥已删除"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"删除密钥失败: {e}")


# ==================== 定时调度 API ====================
# 注意：/api/schedule/run-now 必须在 /api/schedule/{platform_code} 之前定义

@app.get("/api/schedule")
def get_schedule():
    """获取调度状态"""
    try:
        return scheduler.get_schedule_status()
    except Exception as e:
        raise HTTPException(500, f"获取调度状态失败: {e}")


@app.post("/api/schedule/run-now")
def schedule_run_now():
    """立即执行一次全量抓取"""
    try:
        ok, msg = scheduler.run_now()
        return {"success": ok, "message": msg}
    except Exception as e:
        raise HTTPException(500, f"触发立即抓取失败: {e}")


@app.post("/api/schedule/{platform_code}")
def set_schedule(platform_code: str, data: dict = Body(...)):
    """设置平台调度（body: {enabled, frequency}）"""
    try:
        enabled = bool(data.get("enabled", True))
        frequency = data.get("frequency", "daily")
        ok = scheduler.set_platform_schedule(platform_code, enabled, frequency)
        if not ok:
            raise HTTPException(500, "设置调度失败")
        return {
            "success": True,
            "platform_code": platform_code,
            "enabled": enabled,
            "frequency": frequency,
            "message": "调度设置成功"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"设置调度失败: {e}")


# ==================== 增强搜索 API ====================

def _parse_price(price_str):
    """从价格字符串中解析数值，无法解析返回 None"""
    if not price_str:
        return None
    s = str(price_str).strip()
    if not s:
        return None
    if "免费" in s or "free" in s.lower():
        return 0.0
    # 去除千分位逗号
    s = s.replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", s)
    if m:
        try:
            return float(m.group(1))
        except ValueError:
            return None
    return None


@app.get("/api/search")
def enhanced_search(
    keyword: Optional[str] = None,
    platform: Optional[str] = None,
    category: Optional[str] = None,
    provider: Optional[str] = None,
    region: Optional[str] = None,
    data_type: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    verification_status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """增强搜索（支持多维度筛选与价格区间）"""
    _t0 = time.perf_counter()
    try:
        # 兼容直接调用（Query对象提取default值）
        if not isinstance(page, int):
            page = getattr(page, 'default', 1)
        if not isinstance(page_size, int):
            page_size = getattr(page_size, 'default', 20)
        # data_type 视作 category 的别名
        category_filter = category or data_type
        with get_db() as conn:
            where_parts = ["1=1"]
            params = []
            if keyword:
                where_parts.append("(name LIKE ? OR description LIKE ?)")
                params.extend([f"%{keyword}%", f"%{keyword}%"])
            if platform:
                where_parts.append("platform_code = ?")
                params.append(platform)
            if category_filter:
                where_parts.append("category = ?")
                params.append(category_filter)
            if provider:
                where_parts.append("provider LIKE ?")
                params.append(f"%{provider}%")
            if region:
                where_parts.append("(region = ? OR region LIKE ?)")
                params.extend([region, f"%{region}%"])
            if verification_status:
                where_parts.append("verification_status = ?")
                params.append(verification_status)
            where_clause = " AND ".join(where_parts)

            rows = conn.execute(
                f"""SELECT * FROM datasets WHERE {where_clause}
                    ORDER BY published_date DESC, id DESC""",
                params
            ).fetchall()

            # 价格区间过滤（price 是文本字段，需在 Python 中解析）
            if min_price is not None or max_price is not None:
                filtered = []
                for r in rows:
                    p = _parse_price(r["price"])
                    if p is None:
                        # 无法解析价格的记录在指定价格区间时不纳入
                        continue
                    if min_price is not None and p < min_price:
                        continue
                    if max_price is not None and p > max_price:
                        continue
                    filtered.append(r)
                rows = filtered

            total = len(rows)
            offset = (page - 1) * page_size
            page_rows = rows[offset: offset + page_size]
            _elapsed = (time.perf_counter() - _t0) * 1000
            _filters = [k for k,v in [("kw",keyword),("pf",platform),("cat",category),("prov",provider),("reg",region),("dt",data_type),("min",min_price),("max",max_price),("ver",verification_status)] if v]
            logger.info(f"[搜索] 筛选条件:{_filters} | 结果:{total}条(返回{len(page_rows)}) | 耗时:{_elapsed:.1f}ms")
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "data": [dict(r) for r in page_rows],
            }
    except Exception as e:
        _elapsed = (time.perf_counter() - _t0) * 1000
        logger.error(f"[搜索] 异常: {str(e)[:80]} | 耗时:{_elapsed:.1f}ms")
        raise HTTPException(500, f"增强搜索失败: {e}")


# ==================== 数据对比 API ====================

@app.get("/api/compare")
def compare_data(
    category: Optional[str] = None,
    provider: Optional[str] = None,
):
    """数据对比（支持 category 和 provider 筛选，返回不同平台同类数据的定价对比）"""
    _t0 = time.perf_counter()
    try:
        with get_db() as conn:
            where_parts = ["1=1"]
            params = []
            if category:
                where_parts.append("category = ?")
                params.append(category)
            if provider:
                where_parts.append("provider LIKE ?")
                params.append(f"%{provider}%")
            where_clause = " AND ".join(where_parts)

            rows = conn.execute(f"""
                SELECT d.*, p.name as platform_name
                FROM datasets d
                LEFT JOIN platforms p ON p.code = d.platform_code
                WHERE {where_clause}
                ORDER BY d.category, d.platform_code
            """, params).fetchall()

            # 按平台分组，汇总各平台的定价信息
            by_platform = {}
            for r in rows:
                pc = r["platform_code"]
                if pc not in by_platform:
                    by_platform[pc] = {
                        "platform_code": pc,
                        "platform_name": r["platform_name"] or pc,
                        "dataset_count": 0,
                        "prices": [],
                        "datasets": [],
                    }
                entry = by_platform[pc]
                entry["dataset_count"] += 1
                price_val = _parse_price(r["price"])
                if price_val is not None:
                    entry["prices"].append(price_val)
                entry["datasets"].append({
                    "id": r["id"],
                    "name": r["name"],
                    "provider": r["provider"],
                    "price": r["price"],
                    "price_value": price_val,
                    "category": r["category"],
                    "data_volume": r["data_volume"],
                    "verification_status": r["verification_status"],
                })

            # 计算每个平台的定价统计
            platforms_summary = []
            for pc, info in by_platform.items():
                prices = info["prices"]
                info["min_price"] = min(prices) if prices else None
                info["max_price"] = max(prices) if prices else None
                info["avg_price"] = round(sum(prices) / len(prices), 2) if prices else None
                info.pop("prices", None)
                platforms_summary.append(info)

            # 按数据集数量降序
            platforms_summary.sort(key=lambda x: x["dataset_count"], reverse=True)

            _elapsed = (time.perf_counter() - _t0) * 1000
            _pcounts = [f"{p['platform_name']}:{p['dataset_count']}" for p in platforms_summary]
            logger.info(f"[对比] cat={category or '全部'},prov={provider or '全部'} | 数据集:{len(rows)},平台:{len(platforms_summary)} [{', '.join(_pcounts)}] | 耗时:{_elapsed:.1f}ms")
            return {
                "category": category,
                "provider": provider,
                "total_datasets": len(rows),
                "total_platforms": len(platforms_summary),
                "platforms": platforms_summary,
            }
    except Exception as e:
        _elapsed = (time.perf_counter() - _t0) * 1000
        logger.error(f"[对比] 异常: {str(e)[:80]} | 耗时:{_elapsed:.1f}ms")
        raise HTTPException(500, f"数据对比失败: {e}")


# ==================== 资讯源管理 API ====================

@app.get("/api/news/sources")
def list_news_sources():
    """获取资讯源列表（数据库配置 + 增强资讯源）"""
    try:
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM news_sources ORDER BY created_at DESC").fetchall()
            db_sources = [dict(r) for r in rows]
        enhanced = enhanced_news.get_enhanced_sources()
        return {
            "db_sources": db_sources,
            "enhanced_sources": enhanced,
        }
    except Exception as e:
        raise HTTPException(500, f"获取资讯源列表失败: {e}")


@app.post("/api/news/sources")
def add_news_source(data: dict = Body(...)):
    """添加资讯源"""
    try:
        name = data.get("name")
        url = data.get("url")
        if not name or not url:
            raise HTTPException(400, "name 和 url 不能为空")
        with get_db() as conn:
            cursor = conn.execute("""
                INSERT INTO news_sources
                    (name, url, source_type, category, region, enabled, last_fetch)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                name, url, data.get("source_type", "rss"),
                data.get("category"), data.get("region"),
                1 if data.get("enabled", True) else 0, None
            ))
            return {"success": True, "id": cursor.lastrowid, "message": "资讯源添加成功"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"添加资讯源失败: {e}")


@app.post("/api/news/refresh-enhanced")
def refresh_enhanced_news():
    """从增强源刷新资讯"""
    try:
        result = enhanced_news.fetch_enhanced_news()
        return {"success": True, **result}
    except Exception as e:
        raise HTTPException(500, f"刷新增强资讯失败: {e}")


# ==================== 静态文件服务 ====================

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    from fastapi.responses import FileResponse

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    @app.get("/css/{filename}")
    def serve_css(filename: str):
        return FileResponse(os.path.join(STATIC_DIR, "css", filename))

    @app.get("/js/{filename}")
    def serve_js(filename: str):
        return FileResponse(os.path.join(STATIC_DIR, "js", filename))


if __name__ == "__main__":
    import sys
    if sys.platform == "win32":
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
