"""
Selenium 动态爬虫 v2 - 集成登录框架 + 详细日志
功能:
  - 每个数据交易所的自动登录框架
  - 关键步骤详细日志（页面加载、元素查找、数据提取、登录过程）
  - 失败原因诊断报告
  - 反爬处理（UA轮换、延时、webdriver标志清除、代理配置）
  - API集成接口
"""
import os
import sys
import json
import time
import random
import logging
import traceback
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, ElementNotInteractableException,
    StaleElementReferenceException, WebDriverException
)

sys.path.insert(0, os.path.dirname(__file__))
from database import get_db, get_platform_id

# ==================== 日志配置 ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] [%(name)s] %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(
            os.path.join(os.path.dirname(__file__), '..', 'scraper.log'),
            encoding='utf-8'
        )
    ]
)
logger = logging.getLogger("Scraper")


# ==================== 登录凭证配置 ====================
# 在此处填入账号密码即可启用自动登录
# 格式: "平台代码": {"username": "xxx", "password": "xxx", "login_url": "xxx"}
LOGIN_CREDENTIALS = {
    "shde": {
        "username": "",
        "password": "",
        "login_url": "https://www.chinadep.com/dex-inter/zh/login",
        "username_selector": "input[placeholder*='账号'], input[placeholder*='手机'], input[name='username'], input[name='account']",
        "password_selector": "input[placeholder*='密码'], input[type='password'], input[name='password']",
        "submit_selector": "button[type='submit'], button.login-btn, .login-button, .ant-btn-primary",
    },
    "bjde": {
        "username": "",
        "password": "",
        "login_url": "https://www.bjidex.com/login",
        "username_selector": "input[placeholder*='账号'], input[placeholder*='手机'], input[name='username']",
        "password_selector": "input[type='password'], input[name='password']",
        "submit_selector": "button[type='submit'], .login-btn, .ant-btn-primary",
    },
    "gzde": {
        "username": "",
        "password": "",
        "login_url": "https://www.cantonde.cn/login",
        "username_selector": "input[placeholder*='账号'], input[placeholder*='手机'], input[name='username']",
        "password_selector": "input[type='password'], input[name='password']",
        "submit_selector": "button[type='submit'], .login-btn",
    },
    "szde": {
        "username": "",
        "password": "",
        "login_url": "https://www.szdex.com/portal/login",
        "username_selector": "input[placeholder*='账号'], input[placeholder*='手机'], input[name='username']",
        "password_selector": "input[type='password'], input[name='password']",
        "submit_selector": "button[type='submit'], .login-btn",
    },
    "hzde": {
        "username": "",
        "password": "",
        "login_url": "https://www.hzdex.cn/login",
        "username_selector": "input[placeholder*='账号'], input[placeholder*='手机'], input[name='username']",
        "password_selector": "input[type='password'], input[name='password']",
        "submit_selector": "button[type='submit'], .login-btn",
    },
}


# ==================== 反爬配置 ====================
class AntiScrapeConfig:
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    PROXY = None  # "http://127.0.0.1:7890"
    DELAY_MIN = 2
    DELAY_MAX = 5
    PAGE_TIMEOUT = 30
    ELEMENT_TIMEOUT = 15

    @classmethod
    def random_delay(cls, label=""):
        delay = random.uniform(cls.DELAY_MIN, cls.DELAY_MAX)
        if label:
            logger.info(f"⏳ {label} - 等待 {delay:.1f}秒")
        time.sleep(delay)
        return delay

    @classmethod
    def random_ua(cls):
        return random.choice(cls.USER_AGENTS)


# ==================== 平台配置 ====================
PLATFORM_CONFIG = {
    "shde": {
        "name": "上海数据交易所",
        "base_url": "https://www.chinadep.com",
        "product_pages": [
            "https://www.chinadep.com/dex-inter/zh/sector/international/list",
        ],
        "phone": "021-50872568",
        "requires_login": False,  # 国际专区不需要登录
        "login_required_pages": [],  # 需要登录才能访问的页面
    },
    "bjde": {
        "name": "北京国际大数据交易所",
        "base_url": "https://www.bjidex.com",
        "product_pages": [
            "https://www.bjidex.com/",
            "https://www.bjidex.com/dataProduct",
            "https://www.bjidex.com/product/list",
        ],
        "phone": "010-56081022",
        "requires_login": True,
        "login_required_pages": ["dataProduct", "product"],
    },
    "gzde": {
        "name": "广州数据交易所",
        "base_url": "https://www.cantonde.cn",
        "product_pages": [
            "https://www.cantonde.cn/",
            "https://www.cantonde.cn/dataProduct",
            "https://www.cantonde.cn/product",
        ],
        "phone": "020-36660930",
        "requires_login": True,
        "login_required_pages": ["dataProduct", "product"],
    },
    "szde": {
        "name": "深圳数据交易所",
        "base_url": "https://www.szdex.com",
        "product_pages": [
            "https://www.szdex.com/portal/home",
            "https://www.szdex.com/portal/product",
            "https://www.szdex.com/portal/market",
        ],
        "phone": "0755-88999757",
        "requires_login": True,
        "login_required_pages": ["product", "market"],
    },
    "hzde": {
        "name": "杭州数据交易所",
        "base_url": "https://www.hzdex.cn",
        "product_pages": [
            "https://www.hzdex.cn/",
            "https://www.hzdex.cn/product",
            "https://www.hzdex.cn/market",
        ],
        "phone": "0571-87918713",
        "requires_login": True,
        "login_required_pages": ["product", "market"],
    },
    "gyde": {
        "name": "贵阳大数据交易所",
        "base_url": "http://www.gbdex.com/website/",
        "product_pages": [
            "http://www.gbdex.com/website/",
            "http://www.gbdex.com/website/product",
        ],
        "phone": None,
        "requires_login": True,
        "login_required_pages": ["product"],
    },
}


# ==================== 爬虫基类 ====================
class DataExchangeScraper:
    """数据交易所通用爬虫"""

    def __init__(self, platform_code, headless=True):
        self.platform_code = platform_code
        self.config = PLATFORM_CONFIG.get(platform_code, {})
        self.platform_name = self.config.get("name", platform_code)
        self.headless = headless
        self.driver = None
        self.results = []
        self.diagnostic = {
            "platform": platform_code,
            "platform_name": self.platform_name,
            "url": self.config.get("base_url"),
            "requires_login": self.config.get("requires_login", False),
            "has_credentials": False,
            "login_attempted": False,
            "login_success": False,
            "login_error": None,
            "pages_tried": [],
            "products_found": 0,
            "products_saved": 0,
            "errors": [],
            "page_details": [],
        }

    def setup_driver(self):
        """初始化浏览器"""
        logger.info(f"[{self.platform_code}] 🔧 初始化Edge浏览器 (headless={self.headless})")
        options = EdgeOptions()

        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument(f"--user-agent={AntiScrapeConfig.random_ua()}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-extensions")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        # 忽略SSL证书错误（部分平台证书过期或不被信任）
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--ignore-ssl-errors=yes")
        options.set_capability("acceptInsecureCerts", True)

        if AntiScrapeConfig.PROXY:
            options.add_argument(f"--proxy-server={AntiScrapeConfig.PROXY}")
            logger.info(f"[{self.platform_code}] 🌐 使用代理: {AntiScrapeConfig.PROXY}")

        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        service = EdgeService()
        self.driver = webdriver.Edge(service=service, options=options)
        self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
                window.chrome = {runtime: {}};
            """
        })
        self.driver.set_page_load_timeout(AntiScrapeConfig.PAGE_TIMEOUT)
        logger.info(f"[{self.platform_code}] ✅ 浏览器启动成功")

    def teardown_driver(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.driver = None
            logger.info(f"[{self.platform_code}] 🔒 浏览器已关闭")

    def try_login(self):
        """尝试自动登录"""
        cred = LOGIN_CREDENTIALS.get(self.platform_code, {})
        self.diagnostic["has_credentials"] = bool(cred.get("username") and cred.get("password"))

        if not self.diagnostic["has_credentials"]:
            logger.warning(f"[{self.platform_code}] ⚠️ 未配置登录凭证，跳过登录")
            self.diagnostic["login_error"] = "未配置账号密码，请在 selenium_scraper.py 的 LOGIN_CREDENTIALS 中填入"
            return False

        login_url = cred.get("login_url", "")
        logger.info(f"[{self.platform_code}] 🔑 开始登录: {login_url}")
        self.diagnostic["login_attempted"] = True

        try:
            self.driver.get(login_url)
            AntiScrapeConfig.random_delay("登录页加载")

            # 查找用户名输入框
            username_selector = cred.get("username_selector", "input[type='text']")
            logger.info(f"[{self.platform_code}] 🔍 查找用户名输入框: {username_selector}")
            username_input = self._find_element(By.CSS_SELECTOR, username_selector, timeout=10)
            if not username_input:
                # 尝试更通用的选择器
                username_input = self._find_element(By.CSS_SELECTOR, "input[type='text']", timeout=5)
                if not username_input:
                    # 尝试通过XPath
                    username_input = self._find_element(By.XPATH, "//input[@placeholder and not(@type='password')]", timeout=5)

            if not username_input:
                msg = "找不到用户名输入框"
                logger.error(f"[{self.platform_code}] ❌ {msg}")
                self.diagnostic["login_error"] = msg
                return False

            logger.info(f"[{self.platform_code}] ✅ 找到用户名输入框，输入用户名")
            username_input.clear()
            username_input.send_keys(cred["username"])

            # 查找密码输入框
            password_selector = cred.get("password_selector", "input[type='password']")
            logger.info(f"[{self.platform_code}] 🔍 查找密码输入框: {password_selector}")
            password_input = self._find_element(By.CSS_SELECTOR, password_selector, timeout=10)
            if not password_input:
                msg = "找不到密码输入框"
                logger.error(f"[{self.platform_code}] ❌ {msg}")
                self.diagnostic["login_error"] = msg
                return False

            logger.info(f"[{self.platform_code}] ✅ 找到密码输入框，输入密码")
            password_input.clear()
            password_input.send_keys(cred["password"])

            # 查找登录按钮
            submit_selector = cred.get("submit_selector", "button[type='submit']")
            logger.info(f"[{self.platform_code}] 🔍 查找登录按钮: {submit_selector}")
            submit_btn = self._find_element(By.CSS_SELECTOR, submit_selector, timeout=10)
            if not submit_btn:
                # 尝试通过文本查找
                submit_btn = self._find_element(By.XPATH, "//button[contains(text(), '登录') or contains(text(), 'Login')]", timeout=5)

            if not submit_btn:
                msg = "找不到登录按钮"
                logger.error(f"[{self.platform_code}] ❌ {msg}")
                self.diagnostic["login_error"] = msg
                return False

            logger.info(f"[{self.platform_code}] ✅ 找到登录按钮，点击登录")
            submit_btn.click()
            AntiScrapeConfig.random_delay("等待登录响应")

            # 检查是否登录成功（检查URL变化或特定元素）
            current_url = self.driver.current_url
            logger.info(f"[{self.platform_code}] 📍 登录后URL: {current_url}")

            if "login" not in current_url.lower():
                logger.info(f"[{self.platform_code}] ✅ 登录成功")
                self.diagnostic["login_success"] = True
                return True
            else:
                # 检查是否有错误提示
                error_msg = self._find_element(By.CSS_SELECTOR, ".error-message, .ant-message-error, .el-message--error", timeout=3)
                if error_msg:
                    msg = f"登录失败: {error_msg.text}"
                else:
                    msg = "登录后仍在登录页，可能登录失败"
                logger.error(f"[{self.platform_code}] ❌ {msg}")
                self.diagnostic["login_error"] = msg
                return False

        except Exception as e:
            msg = f"登录异常: {str(e)}"
            logger.error(f"[{self.platform_code}] ❌ {msg}")
            logger.debug(traceback.format_exc())
            self.diagnostic["login_error"] = msg
            return False

    def _find_element(self, by, selector, timeout=None):
        """安全查找单个元素"""
        timeout = timeout or AntiScrapeConfig.ELEMENT_TIMEOUT
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, selector))
            )
        except TimeoutException:
            return None

    def _find_elements(self, by, selector, timeout=None):
        """安全查找多个元素"""
        timeout = timeout or AntiScrapeConfig.ELEMENT_TIMEOUT
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, selector))
            )
            return self.driver.find_elements(by, selector)
        except TimeoutException:
            return []

    def scroll_page(self):
        """滚动页面触发懒加载"""
        logger.info(f"[{self.platform_code}] 📜 滚动页面触发懒加载")
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        scroll_count = 0
        while scroll_count < 10:
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            scroll_count += 1
            if new_height == last_height:
                break
            last_height = new_height
            logger.info(f"[{self.platform_code}] 📜 滚动 {scroll_count} 次, 页面高度: {new_height}")
        self.driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)

    def diagnose_page(self, url):
        """诊断页面状态"""
        details = {"url": url, "status": None, "title": None, "has_content": False, "has_login_redirect": False}
        try:
            current_url = self.driver.current_url
            page_title = self.driver.title
            page_source_len = len(self.driver.page_source)

            # 检查是否被重定向到登录页
            if "login" in current_url.lower() or "登录" in page_title:
                details["has_login_redirect"] = True
                details["status"] = "redirected_to_login"
                logger.warning(f"[{self.platform_code}] 🔄 页面重定向到登录页: {current_url}")
            else:
                details["status"] = "loaded"

            details["title"] = page_title
            details["current_url"] = current_url
            details["source_length"] = page_source_len

            # 检查页面内容
            body_text = self.driver.find_element(By.TAG_NAME, "body").text
            details["body_text_length"] = len(body_text)
            details["has_content"] = len(body_text) > 100

            logger.info(f"[{self.platform_code}] 📄 页面诊断: title='{page_title}', content_len={len(body_text)}, source_len={page_source_len}")

        except Exception as e:
            details["status"] = "error"
            details["error"] = str(e)
            logger.error(f"[{self.platform_code}] ❌ 页面诊断失败: {e}")

        return details

    def scrape(self):
        """执行抓取"""
        logger.info(f"[{'='*20} {self.platform_code} {self.platform_name} {'='*20}]")

        # 如果需要登录，先尝试登录
        if self.config.get("requires_login"):
            login_result = self.try_login()
            if not login_result and self.diagnostic["has_credentials"]:
                logger.error(f"[{self.platform_code}] ❌ 登录失败，可能无法获取需认证的数据")
            elif not self.diagnostic["has_credentials"]:
                logger.warning(f"[{self.platform_code}] ⚠️ 无账号，将尝试抓取公开内容")

        # 遍历产品页面
        for page_url in self.config.get("product_pages", []):
            page_detail = {"url": page_url, "products_found": 0, "error": None}
            logger.info(f"[{self.platform_code}] 🌐 访问产品页: {page_url}")

            try:
                self.driver.get(page_url)
                AntiScrapeConfig.random_delay("页面加载")

                # 诊断页面
                diag = self.diagnose_page(page_url)
                page_detail["diagnostic"] = diag
                self.diagnostic["page_details"].append(diag)

                if diag.get("has_login_redirect"):
                    page_detail["error"] = "页面重定向到登录页，需登录后访问"
                    self.diagnostic["errors"].append(f"{page_url}: 需要登录")
                    logger.warning(f"[{self.platform_code}] ⚠️ {page_detail['error']}")
                    continue

                # 滚动加载
                self.scroll_page()

                # 提取产品
                products = self._extract_products(page_url)
                page_detail["products_found"] = len(products)
                logger.info(f"[{self.platform_code}] 📦 从 {page_url} 提取到 {len(products)} 条产品")

                if products:
                    self.results.extend(products)
                else:
                    # 尝试从JS数据提取
                    logger.info(f"[{self.platform_code}] 🔍 CSS选择器未匹配到产品，尝试从JS数据提取")
                    js_products = self._extract_from_js(page_url)
                    page_detail["products_found"] = len(js_products)
                    if js_products:
                        self.results.extend(js_products)
                        logger.info(f"[{self.platform_code}] 📦 从JS数据提取到 {len(js_products)} 条产品")
                    else:
                        page_detail["error"] = "未找到产品数据（可能需要登录或页面结构不匹配）"
                        logger.warning(f"[{self.platform_code}] ⚠️ {page_detail['error']}")

            except WebDriverException as e:
                page_detail["error"] = f"页面加载失败: {str(e)[:200]}"
                self.diagnostic["errors"].append(f"{page_url}: {str(e)[:100]}")
                logger.error(f"[{self.platform_code}] ❌ {page_detail['error']}")
            except Exception as e:
                page_detail["error"] = f"抓取异常: {str(e)[:200]}"
                self.diagnostic["errors"].append(f"{page_url}: {str(e)[:100]}")
                logger.error(f"[{self.platform_code}] ❌ {page_detail['error']}")
                logger.debug(traceback.format_exc())

            self.diagnostic["pages_tried"].append(page_detail)
            AntiScrapeConfig.random_delay("页面间隔")

        # 去重
        seen = set()
        unique = []
        for r in self.results:
            key = r.get("name", "")
            if key and key not in seen:
                seen.add(key)
                unique.append(r)
        self.results = unique
        self.diagnostic["products_found"] = len(self.results)
        logger.info(f"[{self.platform_code}] 📊 去重后共 {len(self.results)} 条产品")

    def _extract_products(self, page_url):
        """从页面CSS选择器提取产品"""
        products = []
        selectors = [
            "a[href*='nidts.chinadep.com']",
            ".product-card", ".product-item", ".data-product", ".data-item",
            ".list-item", ".card-item", ".market-item", ".goods-item",
            ".ant-card", ".el-card", ".product-list li", ".product-list .item",
            ".dex-product", ".trading-item", ".exchange-item",
            "[class*='product']", "[class*='data-item']", "[class*='goods']",
        ]

        for selector in selectors:
            cards = self._find_elements(By.CSS_SELECTOR, selector, timeout=5)
            if cards and len(cards) > 0:
                logger.info(f"[{self.platform_code}] 🎯 CSS选择器 '{selector}' 匹配到 {len(cards)} 个元素")
                for card in cards:
                    try:
                        product = self._parse_card(card, page_url)
                        if product and product.get("name") and len(product["name"]) > 2:
                            if product["name"] not in ["首页", "登录", "注册", "更多", "搜索"]:
                                products.append(product)
                    except Exception:
                        continue
                if products:
                    break

        return products

    def _extract_from_js(self, page_url):
        """从页面JS数据中提取"""
        products = []
        try:
            import re
            page_source = self.driver.page_source
            logger.info(f"[{self.platform_code}] 🔍 扫描页面源码 ({len(page_source)} 字符) 中的JS数据")

            patterns = [
                (r'href=["\']?(https?://nidts\.chinadep\.com/ep-hall/spec\?id=(\d+))["\']?', "shde_link"),
                (r'"name"\s*:\s*"([^"]{3,50})".*?"provider"\s*:\s*"([^"]*)"', "name_provider"),
                (r'"productName"\s*:\s*"([^"]{3,50})".*?"providerName"\s*:\s*"([^"]*)"', "name_provider"),
                (r'"title"\s*:\s*"([^"]{3,50})".*?"company"\s*:\s*"([^"]*)"', "name_provider"),
            ]

            for pattern, ptype in patterns:
                matches = re.findall(pattern, page_source)
                if matches and len(matches) > 0:
                    logger.info(f"[{self.platform_code}] 🔍 JS模式 '{ptype}' 匹配到 {len(matches)} 个结果")
                    for match in matches:
                        if ptype == "shde_link":
                            url, pid = match
                            products.append({
                                "name": f"数据产品_{pid}",
                                "provider": "",
                                "description": "",
                                "category": "数据产品",
                                "source_url": url,
                                "platform_name": self.platform_name,
                                "phone": self.config.get("phone"),
                                "price": "面议",
                            })
                        else:
                            name, provider = match
                            if name and len(name) > 2 and name not in ["首页", "登录", "注册"]:
                                products.append({
                                    "name": name,
                                    "provider": provider,
                                    "description": "",
                                    "category": "数据产品",
                                    "source_url": page_url,
                                    "platform_name": self.platform_name,
                                    "phone": self.config.get("phone"),
                                    "price": "面议",
                                })
                    if products:
                        break

        except Exception as e:
            logger.error(f"[{self.platform_code}] ❌ JS提取失败: {e}")

        return products

    def _parse_card(self, element, page_url):
        """解析产品卡片"""
        name = ""
        provider = ""
        desc = ""
        source_url = ""

        for sel in [".title", ".name", ".product-name", "h3", "h4", ".card-title", "a"]:
            try:
                el = element.find_element(By.CSS_SELECTOR, sel)
                if el and el.text.strip() and len(el.text.strip()) > 2:
                    name = el.text.strip()
                    break
            except NoSuchElementException:
                continue

        if not name:
            text = element.text.strip()
            if text:
                name = text.split("\n")[0]

        try:
            link = element.find_element(By.CSS_SELECTOR, "a")
            href = link.get_attribute("href") or ""
            if href and href.startswith("http"):
                source_url = href
        except NoSuchElementException:
            pass

        if not name or len(name) < 3:
            return None

        return {
            "name": name,
            "provider": provider,
            "description": desc,
            "category": "数据产品",
            "source_url": source_url or page_url,
            "platform_name": self.platform_name,
            "phone": self.config.get("phone"),
            "price": "面议",
        }

    def save_to_db(self):
        """保存到数据库"""
        if not self.results:
            logger.warning(f"[{self.platform_code}] ⚠️ 无数据可保存")
            return 0

        saved = 0
        with get_db() as conn:
            platform_id = get_platform_id(conn, self.platform_code)
            for item in self.results:
                existing = conn.execute(
                    "SELECT id FROM datasets WHERE name = ? AND platform_code = ?",
                    (item.get("name"), self.platform_code)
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
                    platform_id, self.platform_code, item.get("category", ""),
                    item.get("price", "面议"), item.get("source_url"), "来源",
                    datetime.now().strftime("%Y-%m-%d"),
                    "verified",
                    f"通过Selenium从{self.platform_name}官网抓取，时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                ))
                saved += 1

                ds_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
                phone = item.get("phone")
                conn.execute("""
                    INSERT INTO contacts (dataset_id, provider, phone, phone_type, verification_status,
                                           verification_note, source, search_clues)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds_id, item.get("provider", ""), phone, "business",
                    "verified" if phone else "unknown",
                    f"来自{self.platform_name}官网" if phone else "电话未在产品页展示",
                    self.platform_name if phone else None,
                    None if phone else "可通过天眼查/企查查查询提供方联系方式"
                ))

                conn.execute("""
                    INSERT INTO data_sources (dataset_id, source_name, source_url, source_type,
                                              access_method, description, verification_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds_id, self.platform_name, item.get("source_url"),
                    "数据交易所", "详见产品详情页",
                    item.get("description", "")[:200] if item.get("description") else "",
                    "verified"
                ))

        self.diagnostic["products_saved"] = saved
        logger.info(f"[{self.platform_code}] 💾 保存 {saved} 条新数据（共{len(self.results)}条）")
        return saved


# ==================== 运行函数 ====================
def run_scraper(platform_code, headless=True):
    """运行单个平台爬虫"""
    logger.info(f"\n{'='*60}")
    logger.info(f"开始抓取: {platform_code}")
    logger.info(f"{'='*60}")

    scraper = DataExchangeScraper(platform_code, headless=headless)
    try:
        scraper.setup_driver()
        scraper.scrape()
        saved = scraper.save_to_db()
        return {
            "success": True,
            "platform": platform_code,
            "platform_name": scraper.platform_name,
            "total_found": len(scraper.results),
            "saved": saved,
            "diagnostic": scraper.diagnostic,
            "message": f"从{scraper.platform_name}抓取到{len(scraper.results)}条，新保存{saved}条"
        }
    except Exception as e:
        logger.error(f"[{platform_code}] ❌ 爬虫运行失败: {e}")
        logger.debug(traceback.format_exc())
        scraper.diagnostic["errors"].append(str(e))
        return {
            "success": False,
            "platform": platform_code,
            "platform_name": scraper.platform_name,
            "message": str(e),
            "diagnostic": scraper.diagnostic,
            "total_found": 0,
            "saved": 0,
        }
    finally:
        scraper.teardown_driver()


def run_all_scrapers(headless=True):
    """运行全部平台爬虫"""
    results = []
    platforms = list(PLATFORM_CONFIG.keys())
    logger.info(f"🚀 开始全量抓取，共 {len(platforms)} 个平台")

    for i, code in enumerate(platforms, 1):
        logger.info(f"\n{'#'*60}")
        logger.info(f"进度: {i}/{len(platforms)} - {code}")
        logger.info(f"{'#'*60}")
        result = run_scraper(code, headless=headless)
        results.append(result)
        if i < len(platforms):
            time.sleep(3)

    # 生成汇总报告
    logger.info(f"\n{'='*60}")
    logger.info(f"📊 全量抓取完成 - 汇总报告")
    logger.info(f"{'='*60}")
    for r in results:
        diag = r.get("diagnostic", {})
        status = "✅" if r.get("total_found", 0) > 0 else "❌"
        login_status = ""
        if diag.get("requires_login"):
            if diag.get("login_success"):
                login_status = " [登录成功]"
            elif diag.get("has_credentials"):
                login_status = f" [登录失败: {diag.get('login_error', '未知')}]"
            else:
                login_status = " [无账号]"

        logger.info(f"  {status} {r.get('platform_name', r['platform'])}: "
                     f"发现{r.get('total_found', 0)}条, 保存{r.get('saved', 0)}条{login_status}")

        # 输出每个页面的诊断
        for page in diag.get("pages_tried", []):
            err = page.get("error", "OK")
            logger.info(f"      └─ {page['url']}: {page.get('products_found', 0)}条 ({err})")

    return results


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="数据交易所 Selenium 爬虫 v2")
    parser.add_argument("--platform", default="all",
                        choices=["all"] + list(PLATFORM_CONFIG.keys()),
                        help="目标平台")
    parser.add_argument("--headed", action="store_true", help="显示浏览器窗口")
    args = parser.parse_args()

    if args.platform == "all":
        results = run_all_scrapers(headless=not args.headed)
        # 输出JSON格式的诊断报告
        report_path = os.path.join(os.path.dirname(__file__), '..', 'scraper_report.json')
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        print(f"\n诊断报告已保存: {report_path}")
    else:
        result = run_scraper(args.platform, headless=not args.headed)
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
