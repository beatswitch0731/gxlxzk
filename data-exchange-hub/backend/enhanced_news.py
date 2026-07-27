"""
增强资讯源抓取模块
从国家数据局、国家发改委、中国信通院、工信部等公开来源获取数据要素相关资讯
使用 requests + BeautifulSoup 抓取，结果存入 news 表
注意：单个源抓取失败（超时/403等）会跳过并记录日志，不影响其他源
"""
import os
import sys
import re
import logging
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(__file__))
from database import get_db

logger = logging.getLogger("enhanced_news")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] [%(name)s] %(message)s',
        handlers=[logging.StreamHandler()]
    )

# 公共请求头，模拟浏览器访问
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# 增强资讯源配置
ENHANCED_NEWS_SOURCES = {
    "nda": {
        "name": "国家数据局",
        "url": "https://www.nda.gov.cn/",
        "category": "政策法规",
        "region": "中国",
        "keywords": ["数据", "数据要素", "数据安全", "数字经济", "数据流通"],
        # 列表页通用选择器（多套备选）
        "list_selectors": [
            ".list li", ".news-list li", ".cont-list li",
            ".article-list li", "ul.list li", ".wzlb li",
            ".news_list li", ".list-content li",
        ],
        "link_selectors": ["a"],
        "title_selectors": ["a"],
        "date_selectors": [".date", ".time", ".pubtime", "span.time"],
    },
    "ndrc": {
        "name": "国家发改委",
        "url": "https://www.ndrc.gov.cn/",
        "category": "政策法规",
        "region": "中国",
        "keywords": ["数据", "数据要素", "数字经济", "数据流通"],
        "list_selectors": [
            ".list li", ".news-list li", ".cont-list li",
            ".article-list li", "ul.list li",
        ],
        "link_selectors": ["a"],
        "title_selectors": ["a"],
        "date_selectors": [".date", ".time", ".pubtime"],
    },
    "caict": {
        "name": "中国信通院",
        "url": "http://www.caict.ac.cn/",
        "category": "行业动态",
        "region": "中国",
        "keywords": ["数据", "数据要素", "数字经济", "数据流通", "数据安全"],
        "list_selectors": [
            ".list li", ".news-list li", ".cont-list li",
            ".article-list li", "ul.list li",
        ],
        "link_selectors": ["a"],
        "title_selectors": ["a"],
        "date_selectors": [".date", ".time", ".pubtime"],
    },
    "miit": {
        "name": "工信部",
        "url": "https://www.miit.gov.cn/",
        "category": "政策法规",
        "region": "中国",
        "keywords": ["数据", "数据要素", "数字经济", "数据流通"],
        "list_selectors": [
            ".list li", ".news-list li", ".cont-list li",
            ".article-list li", "ul.list li",
        ],
        "link_selectors": ["a"],
        "title_selectors": ["a"],
        "date_selectors": [".date", ".time", ".pubtime"],
    },
}

# 数据要素相关关键词（用于过滤标题）
DATA_KEYWORDS = ["数据要素", "数据交易所", "数据交易", "数据流通", "数据安全",
                 "数字经济", "数据治理", "公共数据", "数据产权", "数据资源"]


def _select_first(soup, selectors):
    """从备选选择器中选择第一个匹配到的元素列表"""
    for sel in selectors:
        try:
            items = soup.select(sel)
            if items:
                return items
        except Exception:
            continue
    return []


def _extract_date(item, date_selectors):
    """从列表项中提取日期文本"""
    for sel in date_selectors:
        try:
            el = item.select_one(sel)
            if el:
                txt = el.get_text(strip=True)
                if txt:
                    return txt
        except Exception:
            continue
    # 退化：从文本中匹配 YYYY-MM-DD / YYYY.MM.DD / YYYY年MM月DD日
    text = item.get_text(" ", strip=True)
    m = re.search(r"(\d{4}[/-\.年]\d{1,2}[/-\.月]\d{1,2})", text)
    if m:
        return m.group(1)
    return datetime.now().strftime("%Y-%m-%d")


def _extract_link(item, base_url, link_selectors):
    """从列表项中提取链接"""
    for sel in link_selectors:
        try:
            el = item.select_one(sel)
            if el and el.has_attr("href"):
                href = el["href"].strip()
                if href and not href.startswith("javascript:"):
                    return urljoin(base_url, href)
        except Exception:
            continue
    return ""


def _extract_title(item, title_selectors):
    """从列表项中提取标题"""
    for sel in title_selectors:
        try:
            el = item.select_one(sel)
            if el:
                title = el.get_text(strip=True)
                if title and len(title) > 4:
                    return title
        except Exception:
            continue
    # 退化：取整个列表项的第一行文本
    text = item.get_text(" ", strip=True)
    return text.split("\n")[0].strip() if text else ""


def _is_relevant(title, keywords=None):
    """根据标题判断是否数据要素相关"""
    if not title:
        return False
    kw_list = keywords or DATA_KEYWORDS
    return any(k in title for k in kw_list)


def fetch_from_source(source_code, max_items=20, timeout=15):
    """从单个资讯源抓取"""
    config = ENHANCED_NEWS_SOURCES.get(source_code)
    if not config:
        logger.warning(f"[enhanced_news] 未知资讯源: {source_code}")
        return [], f"未知资讯源: {source_code}"

    url = config["url"]
    news_items = []
    err_msg = ""
    try:
        resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        # 部分403/503等不会抛异常，需检查状态码
        if resp.status_code != 200:
            err_msg = f"HTTP {resp.status_code}"
            logger.warning(f"[enhanced_news] [{source_code}] {config['name']} 抓取失败: {err_msg}")
            return [], err_msg
        # 编码处理
        if resp.encoding and resp.encoding.lower() in ("iso-8859-1",):
            resp.encoding = resp.apparent_encoding
        soup = BeautifulSoup(resp.text, "html.parser")

        list_items = _select_first(soup, config.get("list_selectors", []))
        if not list_items:
            err_msg = "未找到列表项（选择器未匹配）"
            logger.info(f"[enhanced_news] [{source_code}] {err_msg}")
            return [], err_msg

        for item in list_items[:max_items]:
            try:
                title = _extract_title(item, config.get("title_selectors", ["a"]))
                if not title or len(title) < 5:
                    continue
                # 过滤导航类文本
                if title in ["首页", "登录", "注册", "更多", "搜索", "上一页", "下一页"]:
                    continue
                link = _extract_link(item, url, config.get("link_selectors", ["a"]))
                pub_date = _extract_date(item, config.get("date_selectors", []))
                summary = ""
                news_items.append({
                    "title": title,
                    "summary": summary,
                    "source_name": config["name"],
                    "source_url": link or url,
                    "category": config.get("category", "行业动态"),
                    "region": config.get("region", "中国"),
                    "published_at": pub_date,
                })
            except Exception as e:
                logger.debug(f"[enhanced_news] [{source_code}] 解析单项失败: {e}")
                continue

        logger.info(f"[enhanced_news] [{source_code}] {config['name']} 抓取到 {len(news_items)} 条")
        return news_items, ""
    except requests.Timeout:
        err_msg = "请求超时"
        logger.warning(f"[enhanced_news] [{source_code}] {config['name']} {err_msg}")
        return [], err_msg
    except requests.ConnectionError as e:
        err_msg = f"连接错误: {str(e)[:100]}"
        logger.warning(f"[enhanced_news] [{source_code}] {config['name']} {err_msg}")
        return [], err_msg
    except requests.RequestException as e:
        err_msg = f"请求异常: {str(e)[:100]}"
        logger.warning(f"[enhanced_news] [{source_code}] {config['name']} {err_msg}")
        return [], err_msg
    except Exception as e:
        err_msg = f"解析异常: {str(e)[:100]}"
        logger.error(f"[enhanced_news] [{source_code}] {config['name']} {err_msg}")
        return [], err_msg


def save_news_to_db(news_items):
    """保存资讯到 news 表（按 title + source_name 去重）"""
    saved = 0
    if not news_items:
        return saved
    try:
        with get_db() as conn:
            for item in news_items:
                if not item.get("title"):
                    continue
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
    except Exception as e:
        logger.error(f"[enhanced_news] 保存到数据库失败: {e}")
    return saved


def fetch_enhanced_news(max_per_source=20):
    """
    从所有增强资讯源抓取资讯并保存到 news 表
    返回:
      {
        "total_fetched": int,    # 抓取总数
        "saved": int,            # 新保存数
        "sources": [             # 各源状态
          {"code": ..., "name": ..., "fetched": ..., "error": ...}, ...
        ]
      }
    单个源失败不会中断整体流程
    """
    all_news = []
    sources_status = []
    for source_code, config in ENHANCED_NEWS_SOURCES.items():
        items, err = fetch_from_source(source_code, max_items=max_per_source)
        sources_status.append({
            "code": source_code,
            "name": config["name"],
            "url": config["url"],
            "fetched": len(items),
            "error": err or None,
        })
        all_news.extend(items)

    saved = save_news_to_db(all_news)
    result = {
        "total_fetched": len(all_news),
        "saved": saved,
        "sources": sources_status,
    }
    logger.info(f"[enhanced_news] 抓取完成: 总计{len(all_news)}条, 新保存{saved}条")
    return result


def get_enhanced_sources():
    """返回增强资讯源配置列表"""
    return [
        {
            "code": code,
            "name": cfg["name"],
            "url": cfg["url"],
            "category": cfg.get("category", "行业动态"),
            "region": cfg.get("region", "中国"),
        }
        for code, cfg in ENHANCED_NEWS_SOURCES.items()
    ]


if __name__ == "__main__":
    import json
    print(json.dumps(fetch_enhanced_news(max_per_source=5), ensure_ascii=False, indent=2))
