"""
实时联网抓取引擎 v1.0
功能:
  1. Selenium网络拦截 - 捕获SPA网站的API请求，直接调用API获取数据
  2. 反爬绕过 - UA轮换、Cookie池、Referer伪装、TLS指纹模拟
  3. 混合模式 - requests(快速) + Selenium(绕反爬) 自动切换
  4. 政府资讯源 - 多选择器匹配 + Selenium降级
  5. 实时返回 - 抓取结果直接返回，不依赖数据库
"""
import os
import sys
import re
import json
import time
import random
import logging
import traceback
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests
from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException

sys.path.insert(0, os.path.dirname(__file__))

logger = logging.getLogger("RealtimeScraper")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _rt_log = os.path.join(os.path.dirname(os.path.dirname(__file__)), "realtime.log")
    _fh = logging.FileHandler(_rt_log, encoding='utf-8')
    _fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
    logger.addHandler(_fh)
    logger.addHandler(logging.StreamHandler())


# ==================== 反爬配置 ====================
class AntiScrape:
    """反爬策略配置"""
    UA_POOL = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 OPR/106.0.0.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]

    @classmethod
    def random_headers(cls, referer=None):
        h = {
            "User-Agent": random.choice(cls.UA_POOL),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Cache-Control": "max-age=0",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
        }
        if referer:
            h["Referer"] = referer
        return h

    @classmethod
    def api_headers(cls, origin, referer):
        return {
            "User-Agent": random.choice(cls.UA_POOL),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Origin": origin,
            "Referer": referer,
            "Connection": "keep-alive",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
        }

    @classmethod
    def delay(cls, label=""):
        d = random.uniform(1.0, 2.5)
        if label:
            logger.info(f"⏳ {label} - 延迟{d:.1f}s")
        time.sleep(d)


# ==================== 平台实时抓取配置 ====================
PLATFORM_RT_CONFIG = {
    "shde": {
        "name": "上海数据交易所",
        "url": "https://www.chinadep.com/dex-inter/zh/sector/international/list",
        "method": "selenium_css",
        "selectors": ["a[href*='nidts.chinadep.com']"],
        "phone": "021-50872568",
    },
    "bjde": {
        "name": "北京国际大数据交易所",
        "url": "https://www.bjidex.com/",
        "method": "network_intercept",
        "api_patterns": [r"/api/product", r"/api/dataProduct", r"/api/list", r"/product/query"],
        "fallback_selectors": [".product-card", ".data-item", ".trading-item", "[class*='product']"],
        "phone": "010-56081022",
    },
    "gzde": {
        "name": "广州数据交易所",
        "url": "https://www.cantonde.cn/",
        "method": "network_intercept",
        "api_patterns": [r"/api/product", r"/api/trade", r"/product/list", r"/dataProduct"],
        "fallback_selectors": [".product-item", ".data-product", "[class*='product']"],
        "phone": "020-36660930",
    },
    "szde": {
        "name": "深圳数据交易所",
        "url": "https://www.szdex.com/portal/home",
        "method": "network_intercept",
        "api_patterns": [r"/api/product", r"/portal/api", r"/product/query", r"/market/list"],
        "fallback_selectors": [".product-card", ".market-item", "[class*='product']"],
        "phone": "0755-88999757",
    },
    "hzde": {
        "name": "杭州数据交易所",
        "url": "https://www.hzdex.cn/",
        "method": "network_intercept",
        "api_patterns": [r"/api/product", r"/api/trade", r"/product/list"],
        "fallback_selectors": [".product-item", ".data-item", "[class*='product']"],
        "phone": "0571-87918713",
    },
}


# ==================== Selenium 浏览器管理 ====================
_browser = None

def get_browser():
    """获取或创建浏览器实例（复用单例）"""
    global _browser
    if _browser is not None:
        try:
            _browser.current_url
            return _browser
        except:
            _browser = None

    options = EdgeOptions()
    options.add_argument("--headless=new")
    options.add_argument(f"--user-agent={AntiScrape.UA_POOL[0]}")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--ignore-ssl-errors=yes")
    options.add_argument("--disable-extensions")
    options.set_capability("acceptInsecureCerts", True)
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    # 启用性能日志以捕获网络请求
    options.set_capability("ms:edgeOptions", {"perfLoggingPrefs": {"enableNetwork": True}})

    service = EdgeService()
    _browser = webdriver.Edge(service=service, options=options)
    _browser.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
            window.chrome = {runtime: {}};
        """
    })
    _browser.set_page_load_timeout(30)
    logger.info("🔧 浏览器实例已创建")
    return _browser


def close_browser():
    global _browser
    if _browser:
        _browser.quit()
        _browser = None
        logger.info("🔒 浏览器已关闭")


# ==================== 核心抓取函数 ====================

def scrape_platform_realtime(platform_code):
    """
    实时抓取单个平台数据
    返回: {platform, name, total, data:[...], method, elapsed_ms, errors:[]}
    """
    config = PLATFORM_RT_CONFIG.get(platform_code)
    if not config:
        return {"platform": platform_code, "error": "未知平台", "total": 0, "data": []}

    t0 = time.perf_counter()
    name = config["name"]
    url = config["url"]
    method = config["method"]
    results = []
    errors = []
    used_method = ""

    logger.info(f"[{platform_code}] 🚀 开始实时抓取: {name} ({url})")

    try:
        if method == "selenium_css":
            # 上海数交所 - CSS选择器直接提取
            results = _scrape_by_selenium_css(platform_code, config)
            used_method = "selenium_css"

        elif method == "network_intercept":
            # SPA网站 - 先尝试网络拦截，失败则降级到CSS
            api_results = _scrape_by_network_intercept(platform_code, config)
            if api_results:
                results = api_results
                used_method = "network_intercept"
            else:
                logger.info(f"[{platform_code}] 网络拦截未捕获API，降级到CSS选择器")
                css_results = _scrape_by_selenium_css(platform_code, config)
                results = css_results
                used_method = "selenium_css_fallback"
                if not css_results:
                    # 最后尝试requests直接访问
                    req_results = _scrape_by_requests(platform_code, config)
                    if req_results:
                        results = req_results
                        used_method = "requests_fallback"

    except Exception as e:
        errors.append(str(e)[:200])
        logger.error(f"[{platform_code}] ❌ 抓取异常: {e}")
        logger.debug(traceback.format_exc())

    elapsed = (time.perf_counter() - t0) * 1000

    # 去重
    seen = set()
    unique = []
    for r in results:
        key = r.get("name", "")
        if key and key not in seen and len(key) > 2:
            seen.add(key)
            unique.append(r)

    logger.info(f"[{platform_code}] ✅ 完成: {len(unique)}条, 方法={used_method}, 耗时={elapsed:.0f}ms")

    return {
        "platform": platform_code,
        "platform_name": name,
        "url": url,
        "total": len(unique),
        "data": unique,
        "method": used_method,
        "elapsed_ms": round(elapsed),
        "errors": errors,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _scrape_by_selenium_css(platform_code, config):
    """用Selenium+CSS选择器抓取"""
    browser = get_browser()
    url = config["url"]
    results = []

    try:
        browser.get(url)
    except Exception as e:
        logger.warning(f"[{platform_code}] 页面加载超时，尝试继续: {str(e)[:60]}")
    AntiScrape.delay("页面加载")

    # 滚动加载
    for i in range(5):
        try:
            browser.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        except:
            pass
        time.sleep(1)
    try:
        browser.execute_script("window.scrollTo(0, 0);")
    except:
        pass
    time.sleep(0.5)

    for selector in config.get("selectors", []) + config.get("fallback_selectors", []):
        cards = browser.find_elements(By.CSS_SELECTOR, selector)
        if cards and len(cards) > 0:
            logger.info(f"[{platform_code}] 🎯 CSS '{selector}' 匹配 {len(cards)} 个元素")
            for card in cards:
                try:
                    product = _parse_card(card, config, url)
                    if product:
                        results.append(product)
                except:
                    continue
            if results:
                break

    return results


def _scrape_by_network_intercept(platform_code, config):
    """
    网络拦截模式：通过JS注入拦截SPA网站的XHR/Fetch请求，提取API响应中的数据
    """
    browser = get_browser()
    url = config["url"]
    api_patterns = config.get("api_patterns", [])

    # 注入JS拦截器 - 在页面加载前捕获所有XHR和Fetch请求
    intercept_js = """
    window.__captured_apis = [];
    (function() {
        // 拦截 XMLHttpRequest
        var origOpen = XMLHttpRequest.prototype.open;
        XMLHttpRequest.prototype.open = function(method, url) {
            if (url) window.__captured_apis.push({method: method, url: url, type: 'xhr'});
            return origOpen.apply(this, arguments);
        };
        // 拦截 fetch
        var origFetch = window.fetch;
        window.fetch = function(input, init) {
            var url = typeof input === 'string' ? input : (input && input.url ? input.url : '');
            if (url) window.__captured_apis.push({method: (init&&init.method)||'GET', url: url, type: 'fetch'});
            return origFetch.apply(this, arguments);
        };
    })();
    """

    # 注入到新文档
    browser.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": intercept_js})

    # 加载页面 - 即使超时也继续（JS拦截器可能已捕获API）
    try:
        browser.get(url)
    except Exception as e:
        logger.warning(f"[{platform_code}] 页面加载超时，尝试继续提取: {str(e)[:60]}")
    AntiScrape.delay("SPA页面加载")

    # 滚动触发更多API请求
    for i in range(3):
        try:
            browser.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        except:
            pass
        time.sleep(1.5)

    # 等待异步请求完成
    time.sleep(2)

    # 提取捕获的API URL
    try:
        captured = browser.execute_script("return window.__captured_apis || [];")
    except:
        captured = []

    api_urls = set()
    for item in captured:
        req_url = item.get("url", "")
        if not req_url:
            continue
        # 转换相对URL为绝对URL
        if req_url.startswith("/"):
            req_url = urljoin(url, req_url)
        elif not req_url.startswith("http"):
            req_url = urljoin(url, req_url)
        for pattern in api_patterns:
            if re.search(pattern, req_url, re.I):
                api_urls.add(req_url)
                logger.info(f"[{platform_code}] 📡 捕获API: {req_url}")
                break

    # 如果没匹配到API模式，尝试所有包含关键词的API
    if not api_urls:
        for item in captured:
            req_url = item.get("url", "")
            if not req_url:
                continue
            if req_url.startswith("/"):
                req_url = urljoin(url, req_url)
            elif not req_url.startswith("http"):
                req_url = urljoin(url, req_url)
            if any(kw in req_url.lower() for kw in ["product", "list", "data", "trade", "market", "api", "content"]):
                api_urls.add(req_url)
                logger.info(f"[{platform_code}] 📡 模糊匹配API: {req_url}")

    if not api_urls:
        logger.info(f"[{platform_code}] 未捕获到API请求 (共{len(captured)}个请求)")
        # 清理注入
        try:
            browser.execute_cdp_cmd("Page.removeScriptToEvaluateOnNewDocument", {"identifier": ""})
        except:
            pass
        return []

    # 直接调用捕获的API
    results = []
    for api_url in list(api_urls)[:10]:  # 最多尝试10个API
        try:
            headers = AntiScrape.api_headers(
                origin=f"https://{urlparse(url).netloc}",
                referer=url,
            )
            # 先尝试GET，失败尝试POST
            resp = requests.get(api_url, headers=headers, timeout=10, verify=False)
            if resp.status_code != 200:
                # 尝试POST
                resp = requests.post(api_url, headers=headers, json={}, timeout=10, verify=False)

            if resp.status_code == 200:
                try:
                    data = resp.json()
                    products = _extract_from_api_response(data, config, api_url)
                    if products:
                        results.extend(products)
                        logger.info(f"[{platform_code}] ✅ API {api_url} 返回 {len(products)} 条数据")
                    else:
                        # 记录API返回的数据结构，便于调试
                        resp_preview = str(data)[:200]
                        logger.info(f"[{platform_code}] API {api_url} 返回200但无产品数据: {resp_preview}")
                except Exception as je:
                    logger.warning(f"[{platform_code}] API {api_url} JSON解析失败: {str(je)[:60]}")
            else:
                logger.warning(f"[{platform_code}] API {api_url} 返回 {resp.status_code}")
        except Exception as e:
            logger.warning(f"[{platform_code}] API调用失败 {api_url}: {e}")

    return results


def _scrape_by_requests(platform_code, config):
    """用requests直接抓取（最简模式）"""
    url = config["url"]
    results = []

    try:
        headers = AntiScrape.random_headers()
        resp = requests.get(url, headers=headers, timeout=15, verify=False)
        if resp.status_code != 200:
            logger.warning(f"[{platform_code}] requests返回 {resp.status_code}")
            return []

        # 尝试从HTML中提取JSON数据
        html = resp.text
        # 查找内嵌的JSON数据
        json_patterns = [
            r'window\.__NUXT__\s*=\s*(\{.*?\});',
            r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\});',
            r'"productList"\s*:\s*(\[.*?\])',
            r'"data"\s*:\s*(\[.*?\])',
        ]
        for pattern in json_patterns:
            match = re.search(pattern, html, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group(1))
                    products = _extract_from_api_response(data, config, url)
                    if products:
                        results.extend(products)
                        logger.info(f"[{platform_code}] requests提取到 {len(products)} 条数据")
                        return results
                except:
                    continue

    except Exception as e:
        logger.warning(f"[{platform_code}] requests异常: {e}")

    return results


def _parse_card(element, config, page_url):
    """解析卡片元素为数据产品"""
    name = ""
    for sel in [".title", ".name", ".product-name", "h3", "h4", ".card-title", "a"]:
        try:
            el = element.find_element(By.CSS_SELECTOR, sel)
            if el and el.text.strip() and len(el.text.strip()) > 2:
                name = el.text.strip()
                break
        except:
            continue
    if not name:
        text = element.text.strip()
        if text:
            name = text.split("\n")[0]
    if not name or len(name) < 3:
        return None
    if name in ["首页", "登录", "注册", "更多", "搜索", "关于我们", "联系我们"]:
        return None

    source_url = ""
    try:
        link = element.find_element(By.CSS_SELECTOR, "a")
        href = link.get_attribute("href") or ""
        if href and href.startswith("http"):
            source_url = href
    except:
        pass

    return {
        "name": name,
        "provider": "",
        "description": "",
        "category": "数据产品",
        "source_url": source_url or page_url,
        "platform_name": config["name"],
        "phone": config.get("phone"),
        "price": "面议",
    }


def _extract_from_api_response(data, config, api_url):
    """从API响应JSON中提取数据产品列表"""
    results = []

    # 尝试多种数据结构
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        for key in ["data", "list", "result", "products", "records", "rows", "items"]:
            if key in data and isinstance(data[key], list):
                items = data[key]
                break
        if not items and "data" in data and isinstance(data["data"], dict):
            for key in ["list", "records", "rows", "items"]:
                if key in data["data"] and isinstance(data["data"][key], list):
                    items = data["data"][key]
                    break

    for item in items:
        if not isinstance(item, dict):
            continue
        # 扩展字段名匹配（不同平台用不同字段名）
        name = (item.get("name") or item.get("title") or item.get("bt") or
                item.get("productName") or item.get("dataName") or
                item.get("cptName") or item.get("mc") or "")
        if not name or len(name) < 2:
            continue

        provider = (item.get("provider") or item.get("providerName") or
                    item.get("company") or item.get("sellerName") or
                    item.get("tgdw") or item.get("sqr") or "")
        price = item.get("price") or item.get("amount") or item.get("jg") or "面议"
        desc = (item.get("description") or item.get("intro") or item.get("detail") or
                item.get("ms") or item.get("zy") or "")
        category = (item.get("category") or item.get("typeName") or
                    item.get("industry") or item.get("fl") or "数据产品")
        item_id = item.get("id") or item.get("productId") or item.get("cptId") or ""
        item_url = item.get("url") or item.get("link") or item.get("lj") or ""

        source_url = item_url or api_url
        if item_id and not item_url:
            base = f"https://{urlparse(api_url).netloc}"
            source_url = f"{base}/product/{item_id}"

        results.append({
            "name": name,
            "provider": provider,
            "description": desc[:200] if desc else "",
            "category": category,
            "source_url": source_url,
            "platform_name": config["name"],
            "phone": config.get("phone"),
            "price": str(price) if price else "面议",
        })

    return results


# ==================== 实时资讯抓取 ====================

NEWS_SOURCES = {
    "nda": {
        "name": "国家数据局",
        "url": "https://www.nda.gov.cn/",
        "api_url": None,
        "selectors": [".list-item a", ".news-list li a", ".content-list a", "ul.list li a", ".article-item a", ".banner a", ".swiper-slide a"],
        "title_selectors": [".title", ".article-title", "h3", "h4", "a"],
        "require_selenium": False,
    },
    "ndrc": {
        "name": "国家发改委",
        "url": "https://www.ndrc.gov.cn/xwdt/xwfb/",
        "api_url": None,
        "selectors": [".list-item a", ".news-item a", ".content-list li a", "ul.list li a", ".box-item a", ".article a"],
        "title_selectors": [".title", ".news-title", "h3", "h4", "a"],
        "require_selenium": False,
    },
    "caict": {
        "name": "中国信通院",
        "url": "http://www.caict.ac.cn/kxyj/qwfb/",
        "api_url": None,
        "selectors": [".list-item a", ".news-list a", ".content-list a", "ul.list li a", ".article-item a", ".Rlist a", ".list_cont a"],
        "title_selectors": [".title", "h3", "h4", "a", ".Rlist_title"],
        "require_selenium": True,  # 412反爬，必须用Selenium
    },
    "miit": {
        "name": "工信部",
        "url": "https://www.miit.gov.cn/jgsj/sjgs/",
        "api_url": None,
        "selectors": [".list-item a", ".news-item a", ".content-list a", "ul.list li a", ".article-list a", ".pagenews a", ".list_content a"],
        "title_selectors": [".title", "h3", "h4", "a", ".news_title"],
        "require_selenium": False,
    },
}

# 扩展关键词（更宽泛，匹配政府新闻）
KEYWORDS = ["数据", "数字", "要素", "交易", "交易所", "智能", "信息", "通信", "算力",
            "隐私", "安全", "经济", "发展", "改革", "产业", "技术", "创新", "互联网",
            "人工智能", "工业", "信息化", "规划", "政策", "发布"]


def fetch_news_realtime(source_code=None):
    """
    实时抓取资讯
    source_code: 指定源代码，None则抓取全部
    返回: {total, data:[{title, url, source, date}], details:[{source, fetched, error}]}
    """
    sources = [source_code] if source_code else list(NEWS_SOURCES.keys())
    all_news = []
    details = []

    for code in sources:
        config = NEWS_SOURCES.get(code)
        if not config:
            continue

        logger.info(f"[资讯] 📰 抓取: {config['name']} ({config['url']})")
        news, error = _fetch_news_from_source(code, config)
        all_news.extend(news)
        details.append({
            "code": code,
            "name": config["name"],
            "fetched": len(news),
            "error": error,
        })
        logger.info(f"[资讯] {config['name']}: {len(news)}条 {'错误:' + error if error else '成功'}")

    return {
        "total": len(all_news),
        "data": all_news,
        "details": details,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _fetch_news_from_source(code, config):
    """从单个资讯源抓取，先requests，失败用Selenium"""
    # 如果标记了require_selenium，直接用Selenium
    if config.get("require_selenium"):
        news, error = _fetch_news_selenium(code, config)
        if news:
            return news, None
        return [], error or "Selenium抓取失败"

    # 方法1: requests + 完整浏览器头
    news, error = _fetch_news_requests(code, config)
    if news:
        return news, None

    # 方法2: 如果有API URL，尝试直接调用API
    if config.get("api_url"):
        news, error = _fetch_news_api(code, config)
        if news:
            return news, None

    # 方法3: Selenium降级
    news, error = _fetch_news_selenium(code, config)
    if news:
        return news, None

    return [], error or "所有方法均失败"


def _fetch_news_requests(code, config):
    """requests方式抓取资讯"""
    try:
        headers = AntiScrape.random_headers(referer=config["url"].rsplit("/", 2)[0])
        resp = requests.get(config["url"], headers=headers, timeout=15, verify=False)
        if resp.status_code != 200:
            return [], f"HTTP {resp.status_code}"

        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text

        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")

        news = _extract_news_from_soup(soup, config)
        if news:
            logger.info(f"[资讯] {config['name']} requests成功: {len(news)}条")
            return news, None
        return [], "选择器未匹配"
    except Exception as e:
        return [], f"requests异常: {str(e)[:80]}"


def _fetch_news_api(code, config):
    """直接调用API获取资讯"""
    try:
        api_url = config["api_url"]
        headers = AntiScrape.api_headers(
            origin=f"https://{urlparse(config['url']).netloc}",
            referer=config["url"],
        )
        resp = requests.get(api_url, headers=headers, params={"pageSize": 20, "pageNum": 1}, timeout=10, verify=False)
        if resp.status_code != 200:
            return [], f"API HTTP {resp.status_code}"

        data = resp.json()
        items = data.get("data", {}).get("list", data.get("data", {}).get("records", []))
        if not isinstance(items, list):
            items = data.get("list", data.get("records", []))

        news = []
        for item in items[:20]:
            title = item.get("title") or item.get("name") or ""
            if not title:
                continue
            date = item.get("publishTime") or item.get("createTime") or item.get("publishDate") or ""
            content_id = item.get("id") or item.get("contentId") or ""
            url = f"{config['url'].rsplit('/', 2)[0]}/{content_id}" if content_id else config["url"]

            # 关键词过滤
            if not any(kw in title for kw in KEYWORDS):
                continue

            news.append({
                "title": title,
                "url": url,
                "source": config["name"],
                "source_code": code,
                "date": str(date)[:10] if date else datetime.now().strftime("%Y-%m-%d"),
                "summary": (item.get("summary") or item.get("description") or "")[:100],
            })

        if news:
            logger.info(f"[资讯] {config['name']} API成功: {len(news)}条")
        return news, None if news else "API返回空"
    except Exception as e:
        return [], f"API异常: {str(e)[:80]}"


def _fetch_news_selenium(code, config):
    """Selenium降级抓取资讯"""
    try:
        browser = get_browser()
        browser.get(config["url"])
        AntiScrape.delay("资讯页加载")

        from bs4 import BeautifulSoup
        html = browser.page_source
        soup = BeautifulSoup(html, "html.parser")

        news = _extract_news_from_soup(soup, config)
        if news:
            logger.info(f"[资讯] {config['name']} Selenium成功: {len(news)}条")
            return news, None
        return [], "Selenium选择器也未匹配"
    except Exception as e:
        return [], f"Selenium异常: {str(e)[:80]}"


def _extract_news_from_soup(soup, config):
    """从BeautifulSoup提取新闻列表 - 通用方法"""
    news = []
    found_links = []

    # 方法1: 尝试预设选择器
    for selector in config["selectors"]:
        links = soup.select(selector)
        if links:
            logger.info(f"[资讯] {config['name']} 选择器 '{selector}' 匹配 {len(links)} 个链接")
            found_links = links
            break

    # 方法2: 如果预设选择器都没匹配，扫描所有<a>标签
    if not found_links:
        all_links = soup.find_all("a", href=True)
        logger.info(f"[资讯] {config['name']} 预设选择器未匹配，扫描全部{len(all_links)}个<a>标签")
        # 过滤：文本长度>8 且包含关键词
        for link in all_links:
            text = link.get_text(strip=True)
            if len(text) > 8 and any(kw in text for kw in KEYWORDS):
                found_links.append(link)
        if found_links:
            logger.info(f"[资讯] {config['name']} 通用扫描匹配到 {len(found_links)} 个链接")

    for link in found_links:
        title = link.get_text(strip=True)
        if not title or len(title) < 8:
            continue
        # 过滤导航链接
        skip_words = ["首页", "登录", "注册", "更多", "关于我们", "联系我们", "网站地图",
                       "请输入", "搜索", "上一页", "下一页", "尾页", "首页", "列表"]
        if any(w in title for w in skip_words):
            continue
        # 关键词过滤
        if not any(kw in title for kw in KEYWORDS):
            continue

        href = link.get("href", "")
        if href and not href.startswith("http"):
            href = urljoin(config["url"], href)

        # 提取日期
        date = ""
        parent = link.parent
        for _ in range(4):
            if parent:
                date_text = parent.get_text()
                date_match = re.search(r'(\d{4}[-/年]\d{1,2}[-/月]\d{1,2})', date_text)
                if date_match:
                    date = date_match.group(1).replace("年", "-").replace("月", "-").replace("/", "-")
                    break
                parent = parent.parent

        news.append({
            "title": title,
            "url": href,
            "source": config["name"],
            "source_code": config.get("code", ""),
            "date": date or datetime.now().strftime("%Y-%m-%d"),
            "summary": "",
        })

    return news[:20]


# ==================== 批量实时抓取 ====================

def scrape_all_realtime():
    """实时抓取所有平台数据"""
    t0 = time.perf_counter()
    results = []
    for code in PLATFORM_RT_CONFIG:
        result = scrape_platform_realtime(code)
        results.append(result)
        AntiScrape.delay("平台间隔")

    elapsed = (time.perf_counter() - t0) * 1000
    total_data = sum(r["total"] for r in results)

    logger.info(f"📊 全平台实时抓取完成: {total_data}条数据, 总耗时={elapsed:.0f}ms")

    return {
        "total_platforms": len(results),
        "total_data": total_data,
        "elapsed_ms": round(elapsed),
        "results": results,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def fetch_all_news_realtime():
    """实时抓取所有资讯源"""
    return fetch_news_realtime(source_code=None)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="实时联网抓取引擎")
    parser.add_argument("--platform", help="目标平台代码")
    parser.add_argument("--news", action="store_true", help="抓取资讯")
    parser.add_argument("--all", action="store_true", help="全平台抓取")
    args = parser.parse_args()

    if args.news:
        result = fetch_all_news_realtime()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.platform:
        result = scrape_platform_realtime(args.platform)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif args.all:
        result = scrape_all_realtime()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        parser.print_help()

    close_browser()
