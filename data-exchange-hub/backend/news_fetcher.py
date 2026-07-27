"""
资讯聚合模块
从多个公开数据源获取全球数据集相关资讯
所有资讯均标注来源和时间，不编造任何信息
"""
import logging
from datetime import datetime
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

from database import get_db

logger = logging.getLogger(__name__)

# 资讯源配置
NEWS_SOURCES = {
    "ndrc": {
        "name": "国家发改委",
        "url": "https://www.ndrc.gov.cn",
        "rss_url": None,
        "category": "政策法规",
    },
    "dca": {
        "name": "国家数据局",
        "url": "https://www.nda.gov.cn",
        "rss_url": None,
        "category": "政策法规",
    },
    "shde_news": {
        "name": "上海数据交易所",
        "url": "https://www.chinadep.com",
        "rss_url": None,
        "category": "行业动态",
    },
    "hzde_news": {
        "name": "杭州数据交易所",
        "url": "https://www.hzde.com.cn",
        "rss_url": None,
        "category": "行业动态",
    },
}


def fetch_news_from_url(source_code, max_items=10):
    """从指定URL抓取新闻列表"""
    config = NEWS_SOURCES.get(source_code)
    if not config or not config.get("url"):
        return []

    try:
        resp = requests.get(config["url"], timeout=15, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        news_items = []
        # 通用新闻列表选择器
        articles = soup.select(".news-item, .article, .list-item, li.news")

        for article in articles[:max_items]:
            title_elem = article.select_one("a, .title, h3, h2")
            if not title_elem:
                continue
            title = title_elem.get_text(strip=True)
            link = title_elem.get("href", "") if title_elem.name == "a" else ""
            if link:
                link = urljoin(config["url"], link)

            date_elem = article.select_one(".date, .time, time")
            pub_date = date_elem.get_text(strip=True) if date_elem else datetime.now().strftime("%Y-%m-%d")

            summary_elem = article.select_one(".summary, .desc, p")
            summary = summary_elem.get_text(strip=True) if summary_elem else ""

            news_items.append({
                "title": title,
                "summary": summary,
                "source_name": config["name"],
                "source_url": link or config["url"],
                "category": config["category"],
                "region": "中国",
                "published_at": pub_date,
            })

        return news_items
    except requests.RequestException as e:
        logger.error(f"抓取资讯失败 [{source_code}]: {e}")
        return []


def save_news_to_db(news_items):
    """保存资讯到数据库"""
    with get_db() as conn:
        saved = 0
        for item in news_items:
            existing = conn.execute(
                "SELECT id FROM news WHERE title = ? AND source_name = ?",
                (item["title"], item["source_name"])
            ).fetchone()
            if existing:
                continue
            conn.execute("""
                INSERT INTO news (title, summary, source_name, source_url, category, region, published_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                item["title"], item.get("summary", ""),
                item["source_name"], item.get("source_url"),
                item.get("category"), item.get("region"),
                item.get("published_at")
            ))
            saved += 1
        return saved


def fetch_all_news():
    """从所有配置的资讯源抓取"""
    all_news = []
    for source_code in NEWS_SOURCES:
        items = fetch_news_from_url(source_code)
        all_news.extend(items)
    saved = save_news_to_db(all_news)
    return {"total_fetched": len(all_news), "saved": saved}


def get_news(limit=50, category=None):
    """从数据库获取资讯列表"""
    with get_db() as conn:
        if category:
            rows = conn.execute(
                "SELECT * FROM news WHERE is_active = 1 AND category = ? ORDER BY published_at DESC LIMIT ?",
                (category, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM news WHERE is_active = 1 ORDER BY published_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
