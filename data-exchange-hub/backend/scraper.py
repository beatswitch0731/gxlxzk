"""
数据采集模块
支持从多个数据交易所平台抓取数据集信息
注意：实际抓取需根据各平台API或页面结构调整
"""
import json
import time
import logging
from datetime import datetime
from urllib.parse import urljoin, quote
import requests
from bs4 import BeautifulSoup

from database import get_db, get_platform_id

logger = logging.getLogger(__name__)

# 平台配置
PLATFORM_CONFIG = {
    "hzde": {
        "name": "杭州数据交易所",
        "base_url": "https://www.hzde.com.cn",
        "search_url": "https://www.hzde.com.cn/api/dataset/search",
        "detail_url": "https://www.hzde.com.cn/dataset/detail/",
    },
    "bjde": {
        "name": "北京国际大数据交易所",
        "base_url": "https://www.bjidex.com",
        "search_url": "https://www.bjidex.com/api/dataset/search",
        "detail_url": "https://www.bjidex.com/dataset/detail/",
    },
    "dyde": {
        "name": "德阳数据交易所",
        "base_url": None,  # 待核实
        "search_url": None,
        "detail_url": None,
    },
    "shde": {
        "name": "上海数据交易所",
        "base_url": "https://www.chinadep.com",
        "search_url": "https://www.chinadep.com/api/dataset/search",
        "detail_url": "https://www.chinadep.com/dataset/detail/",
    },
}


class BaseScraper:
    """数据交易所抓取基类"""

    def __init__(self, platform_code):
        self.platform_code = platform_code
        self.config = PLATFORM_CONFIG.get(platform_code, {})
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/html;q=0.9",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })

    def search(self, keyword, page=1, page_size=20):
        """
        搜索数据集
        返回格式统一的搜索结果列表
        """
        raise NotImplementedError("子类需实现 search 方法")

    def get_detail(self, dataset_id):
        """
        获取数据集详情
        返回包含完整信息和联系方式的字典
        """
        raise NotImplementedError("子类需实现 get_detail 方法")

    def save_to_db(self, datasets):
        """将抓取的数据保存到数据库"""
        with get_db() as conn:
            platform_id = get_platform_id(conn, self.platform_code)
            saved_count = 0
            for ds in datasets:
                existing = conn.execute(
                    "SELECT id FROM datasets WHERE name = ? AND platform_code = ?",
                    (ds.get("name"), self.platform_code)
                ).fetchone()
                if existing:
                    continue
                conn.execute("""
                    INSERT INTO datasets
                        (name, description, provider, platform_id, platform_code, category,
                         price, data_volume, quality_score, source_url, source_type,
                         published_date, verification_status, verification_note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds.get("name"), ds.get("description"), ds.get("provider"),
                    platform_id, self.platform_code, ds.get("category"),
                    ds.get("price"), ds.get("data_volume"), ds.get("quality_score"),
                    ds.get("source_url"), ds.get("source_type", "来源"),
                    ds.get("published_date"),
                    "unverified",
                    f"通过采集脚本从{self.config.get('name', self.platform_code)}获取，需进一步核实"
                ))
                saved_count += 1
            return saved_count


class APIScraper(BaseScraper):
    """基于API的数据交易所抓取器"""

    def search(self, keyword, page=1, page_size=20):
        search_url = self.config.get("search_url")
        if not search_url:
            logger.warning(f"平台 {self.platform_code} 未配置搜索API地址")
            return []

        try:
            resp = self.session.post(search_url, json={
                "keyword": keyword,
                "page": page,
                "page_size": page_size,
            }, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            results = []
            for item in data.get("data", {}).get("list", []):
                results.append({
                    "name": item.get("name", ""),
                    "description": item.get("description", ""),
                    "provider": item.get("provider", ""),
                    "category": item.get("category", ""),
                    "price": item.get("price", "面议"),
                    "data_volume": item.get("dataVolume", "-"),
                    "quality_score": item.get("qualityScore", "未评分"),
                    "source_url": urljoin(self.config.get("base_url", ""), f"/dataset/{item.get('id', '')}"),
                    "source_type": "来源",
                    "published_date": item.get("publishDate", datetime.now().strftime("%Y-%m-%d")),
                })
            return results
        except requests.RequestException as e:
            logger.error(f"搜索失败 [{self.platform_code}]: {e}")
            return []
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"解析失败 [{self.platform_code}]: {e}")
            return []

    def get_detail(self, dataset_id):
        detail_url = self.config.get("detail_url")
        if not detail_url:
            return None

        url = urljoin(detail_url, str(dataset_id))
        try:
            resp = self.session.get(url, timeout=15)
            resp.raise_for_status()
            data = resp.json().get("data", {})

            return {
                "name": data.get("name"),
                "description": data.get("description"),
                "provider": data.get("provider"),
                "category": data.get("category"),
                "price": data.get("price"),
                "data_volume": data.get("dataVolume"),
                "quality_score": data.get("qualityScore"),
                "contact_phone": data.get("contactPhone"),
                "contact_email": data.get("contactEmail"),
                "source_url": url,
                "published_date": data.get("publishDate"),
            }
        except requests.RequestException as e:
            logger.error(f"获取详情失败 [{self.platform_code}]: {e}")
            return None


class HTMLScraper(BaseScraper):
    """基于HTML解析的数据交易所抓取器（备用方案）"""

    def search(self, keyword, page=1, page_size=20):
        base_url = self.config.get("base_url")
        if not base_url:
            return []

        search_url = urljoin(base_url, f"/search?keyword={quote(keyword)}&page={page}")
        try:
            resp = self.session.get(search_url, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            results = []
            cards = soup.select(".dataset-card, .result-item, .data-list-item")
            for card in cards:
                results.append({
                    "name": card.select_one(".title, .name").get_text(strip=True) if card.select_one(".title, .name") else "",
                    "description": card.select_one(".desc, .description").get_text(strip=True) if card.select_one(".desc, .description") else "",
                    "provider": card.select_one(".provider").get_text(strip=True) if card.select_one(".provider") else "",
                    "category": card.select_one(".category").get_text(strip=True) if card.select_one(".category") else "",
                    "price": card.select_one(".price").get_text(strip=True) if card.select_one(".price") else "面议",
                    "source_url": urljoin(base_url, card.select_one("a")["href"]) if card.select_one("a") else None,
                    "source_type": "来源",
                    "published_date": datetime.now().strftime("%Y-%m-%d"),
                })
            return results
        except requests.RequestException as e:
            logger.error(f"HTML搜索失败 [{self.platform_code}]: {e}")
            return []


def get_scraper(platform_code):
    """获取对应平台的抓取器实例"""
    config = PLATFORM_CONFIG.get(platform_code, {})
    if config.get("search_url"):
        return APIScraper(platform_code)
    elif config.get("base_url"):
        return HTMLScraper(platform_code)
    else:
        logger.warning(f"平台 {platform_code} 未配置URL，无法抓取")
        return None


def scrape_platform(platform_code, keyword="", max_pages=5):
    """抓取指定平台的数据集"""
    scraper = get_scraper(platform_code)
    if not scraper:
        return {"success": False, "message": f"平台 {platform_code} 未配置或URL待核实", "count": 0}

    all_results = []
    for page in range(1, max_pages + 1):
        results = scraper.search(keyword, page=page)
        if not results:
            break
        all_results.extend(results)
        time.sleep(1)  # 礼貌延迟

    saved = scraper.save_to_db(all_results)
    return {
        "success": True,
        "platform": platform_code,
        "total_found": len(all_results),
        "saved": saved,
        "message": f"从{PLATFORM_CONFIG[platform_code]['name']}抓取到{len(all_results)}条，新保存{saved}条"
    }


def scrape_all_platforms(keyword=""):
    """抓取所有已配置平台"""
    results = []
    for code in PLATFORM_CONFIG:
        result = scrape_platform(code, keyword)
        results.append(result)
    return results
