"""浙江大数据交易中心爬虫

交易所信息:
- 名称: 浙江大数据交易中心
- 官网: https://www.zjdex.com
- 运营方: 浙报数字文化集团（浙数文化 600633）
- 成立时间: 2016年5月
- 监管: 浙江省委金融办
- 模式: "1+N"统分结合（1个主平台 + N个行业/地域专区）

网站结构:
- 前端: Vue SPA 单页应用，Hash路由 (#/xxx)
- 首页: /index.html#/ 可访问
- 产品列表: 分散在多个专区，无统一公开产品列表API
- 部分路由有反爬限制（返回403/OOPS页面）
- 阿里云市场有入口: https://market.aliyun.com/dataexchange-center

已知专区（截至调研时）:
- 行业专区: 数据国际交易专区、产业数据流通交易专区、电力数据专区、
           中国数谷专区、影视数字资产专区、中科视语专区等
- 地域专区: 宁波、温州、湖州、余杭、义乌、新昌、舟山、台州等

反爬策略:
- 部分Hash路由直接访问返回403
- 需要Playwright渲染SPA
- 可能需要从首页导航进入

TODO:
- [ ] 确认产品列表页的确切路由和DOM结构
- [ ] 确认产品详情页路由格式
- [ ] 确认是否有公开API（目前未发现）
- [ ] 确认各专区的产品列表是否统一或分散
- [ ] 实现完整的产品列表抓取逻辑
- [ ] 实现完整的产品详情抓取逻辑
"""

import json
import re
import time
from typing import List, Optional
from urllib.parse import urljoin

from .base import BaseScraper, DatasetItem, parse_price, parse_data_count, normalize_medical_subcategory
from .stealth import StealthClient, detect_framework


class ZhejiangScraper(BaseScraper):
    """浙江大数据交易中心 (zjdex)

    官网: https://www.zjdex.com
    阿里云市场: https://market.aliyun.com/dataexchange-center

    当前状态: 基础框架已实现，部分页面需要进一步确认DOM结构后完善提取逻辑。
    """

    def __init__(self, db_path: str):
        super().__init__("zjdex", "浙江大数据交易中心", db_path)
        self.base_url = "https://www.zjdex.com"
        self.aliyun_market_url = "https://market.aliyun.com/dataexchange-center"
        self.stealth = StealthClient()

    # ------------------------------------------------------------------
    # Playwright 工具
    # ------------------------------------------------------------------
    def _ensure_playwright(self):
        """检查Playwright是否可用"""
        try:
            from playwright.sync_api import sync_playwright
            return sync_playwright
        except ImportError:
            return None

    def _launch_browser(self, p):
        """优先使用系统 Chrome/Edge，避免下载 Playwright 浏览器"""
        for channel in ["chrome", "msedge", None]:
            try:
                kwargs = {"headless": True}
                if channel:
                    kwargs["channel"] = channel
                return p.chromium.launch(**kwargs)
            except Exception:
                continue
        raise RuntimeError("无法启动浏览器，请安装 Chrome 或 Edge")

    # ------------------------------------------------------------------
    # 产品列表
    # ------------------------------------------------------------------
    def list_products(self, keyword: str = "医疗", max_pages: int = 5) -> List[DatasetItem]:
        """获取产品列表

        TODO: 当前实现为基础框架。浙江大数据交易中心采用"1+N"模式，
        产品分散在多个专区，需要进一步确认:
        1. 是否有统一的产品搜索/列表页面
        2. 各专区的产品列表路由格式
        3. 产品卡片的DOM结构

        当前策略: 先尝试访问官网首页，通过导航进入产品列表。
        如官网无法获取，可尝试阿里云市场入口作为备选。
        """
        pw = self._ensure_playwright()
        if pw is None:
            self.log("list", "failed", 0, "Playwright未安装，无法抓取SPA页面")
            return []

        items = []
        with pw() as p:
            try:
                browser = self._launch_browser(p)
            except RuntimeError as e:
                self.log("list", "failed", 0, str(e))
                return []

            page = browser.new_page(viewport={"width": 1920, "height": 1080})

            try:
                # 策略1: 尝试从官网首页进入，寻找产品列表入口
                items = self._list_from_official(page, keyword, max_pages)

                # 策略2: 如果官网无结果，尝试阿里云市场
                if not items:
                    self.log("list", "info", 0, "官网未获取到产品，尝试阿里云市场")
                    items = self._list_from_aliyun(page, keyword, max_pages)

            except Exception as e:
                self.log("list", "failed", len(items), str(e))
            finally:
                browser.close()

        self.log("list", "success" if items else "empty", len(items))
        return items

    def _list_from_official(self, page, keyword: str, max_pages: int) -> List[DatasetItem]:
        """从官网获取产品列表（TODO: 需根据实际DOM结构完善）"""
        items = []

        # 访问首页
        try:
            page.goto(self.base_url, wait_until="networkidle", timeout=30000)
            time.sleep(3)
        except Exception as e:
            self.log("list", "warning", 0, f"首页加载失败: {e}")
            return items

        # TODO: 确认首页是否有产品列表入口或搜索功能
        # 浙江大数据交易中心首页主要是公司介绍，产品分散在各专区
        # 需要确认:
        # - 是否有"产品服务"或"数据产品"导航菜单
        # - 点击后的路由和页面结构
        # - 产品卡片的CSS选择器

        # 尝试查找产品相关链接
        product_links = page.evaluate(r"""
            () => {
                const links = Array.from(document.querySelectorAll('a'));
                return links
                    .filter(a => {
                        const text = (a.innerText || '').trim();
                        const href = (a.getAttribute('href') || '');
                        return /产品|数据|交易|市场|商城/i.test(text)
                            || /product|data|market|mall/i.test(href);
                    })
                    .map(a => ({
                        text: (a.innerText || '').trim(),
                        href: a.getAttribute('href') || ''
                    }));
            }
        """)

        if product_links:
            # TODO: 根据找到的链接进入产品列表页
            # 当前仅记录日志，待确认后实现完整逻辑
            self.log("list", "info", 0, f"发现 {len(product_links)} 个产品相关链接: {json.dumps(product_links[:5], ensure_ascii=False)}")

        # TODO: 实现完整的产品列表提取逻辑
        # 参考实现模式（需根据实际页面调整）:
        # 1. 点击导航进入产品列表页
        # 2. 等待产品卡片渲染
        # 3. 提取产品ID、标题、价格等字段
        # 4. 翻页/滚动加载更多

        return items

    def _list_from_aliyun(self, page, keyword: str, max_pages: int) -> List[DatasetItem]:
        """从阿里云市场获取产品列表（TODO: 备选方案）"""
        items = []

        try:
            page.goto(self.aliyun_market_url, wait_until="networkidle", timeout=30000)
            time.sleep(3)
        except Exception as e:
            self.log("list", "warning", 0, f"阿里云市场加载失败: {e}")
            return items

        # TODO: 阿里云市场的DOM结构需要进一步确认
        # 当前仅记录日志，待确认后实现完整逻辑

        return items

    # ------------------------------------------------------------------
    # 产品详情
    # ------------------------------------------------------------------
    def get_product_detail(self, product_id: str) -> Optional[DatasetItem]:
        """获取产品详情

        TODO: 需要确认:
        1. 产品详情页路由格式（如 /#/product-detail?id=xxx 等）
        2. 详情页的DOM结构和字段分布
        3. 是否需要登录才能查看详情
        """
        pw = self._ensure_playwright()
        if pw is None:
            self.log("detail", "failed", 0, "Playwright未安装")
            return None

        with pw() as p:
            try:
                browser = self._launch_browser(p)
            except RuntimeError:
                return None

            page = browser.new_page()

            # TODO: 确认详情页URL格式
            # 可能的格式:
            # - https://www.zjdex.com/index.html#/product-detail?id={product_id}
            # - https://www.zjdex.com/index.html#/data-product/{product_id}
            # 需要根据实际页面确认
            url = f"{self.base_url}/index.html#/product-detail?id={product_id}"

            try:
                page.goto(url, wait_until="networkidle", timeout=30000)
                time.sleep(3)
            except Exception as e:
                browser.close()
                self.log("detail", "failed", 0, f"页面加载失败: {e}")
                return None

            # TODO: 根据实际DOM结构提取详情字段
            # 参考其他交易所的提取模式:
            # - 标题: h1/h2 或特定class
            # - 价格: 包含"价格"标签的相邻元素
            # - 提供商: 包含"服务商"标签的相邻元素
            # - 描述: 产品详情区域文本

            data = self._extract_detail_page(page)
            browser.close()

            if data:
                data.product_id = product_id
                data.source_url = url
                self.log("detail", "success", 1)
                return data

        self.log("detail", "empty", 0)
        return None

    def _extract_detail_page(self, page) -> Optional[DatasetItem]:
        """从详情页提取完整字段（TODO: 需根据实际DOM结构完善）"""

        # TODO: 根据浙江大数据交易中心实际页面调整选择器和提取逻辑
        # 当前使用通用模式，可能不准确
        info = page.evaluate(r"""
            () => {
                const text = document.body.innerText || '';

                // 通用字段提取模式
                const getField = (labels) => {
                    for (const label of labels) {
                        const regex = new RegExp(label + '\\s*[：:]\\s*(.+?)(?:\\n|$)', 'i');
                        const match = text.match(regex);
                        if (match) return match[1].trim();
                    }
                    return '';
                };

                // 尝试多种标题选择器
                let title = '';
                const titleSelectors = ['h1', 'h2', '.title', '[class*="title"]', '[class*="name"]'];
                for (const sel of titleSelectors) {
                    const el = document.querySelector(sel);
                    if (el && el.innerText.trim().length > 3) {
                        title = el.innerText.trim();
                        break;
                    }
                }

                return {
                    title: title,
                    provider: getField(['服务商家', '提供方', '供应商', '服务商']),
                    priceText: getField(['价格', '售价', '定价']) || (text.includes('面议') ? '面议' : ''),
                    category: getField(['产品类型', '类型', '分类', '类别']),
                    dataCount: getField(['数据条数', '数据量', '数据规模']),
                    storage: getField(['存储', '数据大小', '容量']),
                    updateFreq: getField(['更新频率', '更新周期']),
                    releaseDate: getField(['发布时间', '上架时间', '发布日期']),
                    blockchain: getField(['区块链', 'Hash', '存证']),
                    contact: getField(['联系方式', '联系电话', '客服']),
                    description: text.substring(0, 2000),
                };
            }
        """)

        if not info or not info.get("title"):
            return None

        price_type, price_value, price_unit, price_raw = parse_price(info.get("priceText", "面议"))
        count_text, count_min, count_max = parse_data_count(info.get("dataCount", ""))
        subcategory = normalize_medical_subcategory(
            info.get("title", "") + " " + info.get("description", "")
        )

        return DatasetItem(
            product_id="",
            title=info.get("title", ""),
            provider=info.get("provider", ""),
            category=info.get("category", ""),
            subcategory=subcategory,
            price_type=price_type,
            price_value=price_value,
            price_unit=price_unit,
            price_raw=price_raw,
            data_count=count_text,
            data_count_min=count_min,
            data_count_max=count_max,
            storage_size=info.get("storage", ""),
            update_frequency=info.get("updateFreq", ""),
            release_date=info.get("releaseDate", ""),
            description=info.get("description", ""),
            blockchain_hash=info.get("blockchain", ""),
            contact_phone=info.get("contact", ""),
            source_url="",
            raw_json=json.dumps(info, ensure_ascii=False),
            confidence="medium",  # TODO: 确认后提升为high
            is_medical=1,
        )

    # ------------------------------------------------------------------
    # HTTP 直接抓取（备用）
    # ------------------------------------------------------------------
    def list_products_http(self, keyword: str = "医疗", page: int = 1) -> List[DatasetItem]:
        """HTTP 直接抓取（备用方案）

        TODO: 如果发现公开API，可在此实现HTTP模式
        """
        # 尝试检测是否有可抓取的API端点
        # 浙江大数据交易中心目前未发现公开API
        self.log("list_http", "info", 0, "未发现公开API，请使用Playwright模式")
        return []

    def _detect_page_framework(self, html: str) -> str:
        """检测页面使用的框架"""
        return detect_framework(html)

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------
    def _extract_from_next_data(self, html: str) -> Optional[dict]:
        """从Next.js SSR数据中提取（如果适用）"""
        from .stealth import extract_next_data
        return extract_next_data(html)

    def _extract_from_nuxt_data(self, html: str) -> Optional[dict]:
        """从Nuxt.js SSR数据中提取（如果适用）"""
        from .stealth import extract_nuxt_data
        return extract_nuxt_data(html)
