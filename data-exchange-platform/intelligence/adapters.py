"""Network adapters for public dataset catalogs and news sources."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any
from zoneinfo import ZoneInfo


USER_AGENT = "DatasetIntelligencePlatform/1.0 (+public metadata collector)"


@dataclass
class FetchResponse:
    url: str
    status: int
    content_type: str
    body: bytes
    fetched_at: str


def fetch_url(
    url: str,
    timeout: int = 30,
    max_bytes: int = 8_000_000,
    retries: int = 2,
    method: str = "GET",
    json_body: dict | None = None,
    referer: str | None = None,
) -> FetchResponse:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            headers = {
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json, application/xml, text/xml, text/html;q=0.9, */*;q=0.5",
                    "Accept-Encoding": "identity",
                }
            if referer:
                headers["Referer"] = referer
            data = None
            if json_body is not None:
                data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
                headers["Content-Type"] = "application/json;charset=UTF-8"
            request = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read(max_bytes + 1)
                if len(body) > max_bytes:
                    raise ValueError(f"response exceeds {max_bytes} bytes")
                return FetchResponse(
                    url=response.geturl(),
                    status=int(getattr(response, "status", 200)),
                    content_type=response.headers.get("Content-Type", "application/octet-stream"),
                    body=body,
                    fetched_at=datetime.now(timezone.utc).isoformat(),
                )
        except urllib.error.HTTPError as exc:
            last_error = exc
            if attempt < retries:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                delay = float(retry_after) if str(retry_after or "").isdigit() else min(30.0, 2.0 ** (attempt + 1))
                time.sleep(delay)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(min(10.0, 1.5 ** (attempt + 1)))
    raise RuntimeError(f"fetch failed after {retries + 1} attempts: {last_error}")


def build_source_url(source: dict, page: int = 1) -> str:
    adapter = source["adapter"]
    base = source["url"]
    config = source.get("config", {})
    params: dict[str, Any] = {}
    if adapter == "modelscope":
        params = {
            "page_number": page,
            "page_size": min(int(config.get("limit", 50)), 100),
            "search": config.get("search", ""),
        }
    elif adapter == "huggingface":
        params = {
            "search": config.get("search", ""),
            "limit": min(int(config.get("limit", 50)), 100),
            "full": "true",
            "sort": "lastModified",
            "direction": "-1",
        }
    elif adapter == "ckan":
        rows = min(int(config.get("rows", 30)), 100)
        params = {"q": config.get("query", ""), "rows": rows, "start": (page - 1) * rows, "sort": "metadata_modified desc"}
    elif adapter == "rss" and "news.google.com" in base:
        params = {
            "q": config.get("query", ""),
            "hl": config.get("locale", "zh-CN"),
            "gl": config.get("country", "CN"),
            "ceid": config.get("ceid", "CN:zh-Hans"),
        }
    elif adapter == "gdelt":
        params = {
            "query": config.get("query", "health data"),
            "mode": "artlist",
            "maxrecords": min(int(config.get("max_records", 75)), 250),
            "format": "json",
            "sort": "datedesc",
            "timespan": config.get("timespan", "3d"),
        }
    elif adapter == "hangzhou_mall":
        params = {
            "pageSize": min(int(config.get("page_size", 100)), 100),
            "keyword": config.get("keyword", "医疗"),
            "pageNo": page,
        }
    elif adapter == "chinadep_products":
        # The current niDts market uses a JSON POST body.  The legacy dtxp
        # endpoint accepted query parameters but only searched a much smaller,
        # cross-exchange legacy index.
        if str(config.get("http_method") or "GET").upper() != "POST":
            params = {
                "pageNum": page,
                "pageSize": min(int(config.get("page_size", 100)), 100),
                "dataName": config.get("keyword", "医疗"),
            }
    elif adapter == "deyang_services":
        params = {"page": page}
        keyword = str(config.get("keyword") or "").strip()
        if keyword:
            params["search"] = keyword
    elif adapter == "beibu_products":
        params = {
            "pageNum": page,
            "pageSize": min(int(config.get("page_size", 100)), 100),
            "goodsName": config.get("keyword", ""),
            "productTypeList": config.get("product_type", ""),
            "productIndustryList": config.get("industry", ""),
            "productLabelList": config.get("label", ""),
            "hotFlagSortDesc": config.get("hot_sort", ""),
            "upAmallFlagSortDesc": config.get("listed_sort", ""),
        }
    if not params:
        return base
    delimiter = "&" if "?" in base else "?"
    return base + delimiter + urllib.parse.urlencode(params)


SERVER_SIDE_KEYWORD_ADAPTERS = {
    "hangzhou_mall",
    "chinadep_products",
    "deyang_services",
    "beibu_products",
    "shenzhen_registry",
    "guangzhou_products",
    "changchun_products",
    "zhejiang_products",
    "beijing_products",
    "jiangsu_products",
}


def supports_server_side_keyword(source: dict) -> bool:
    """Whether changing config.keyword changes the upstream result set.

    Browser catalogs and static official directories may accept an arbitrary
    ``?keyword=`` query parameter while still returning the same full catalog.
    Re-fetching those sources for every synonym only adds latency and load; the
    fresh local catalog provides identical recall.
    """
    explicit = (source.get("config") or {}).get("supports_server_side_keyword")
    if explicit is not None:
        return bool(explicit)
    return source.get("adapter") in SERVER_SIDE_KEYWORD_ADAPTERS


def build_source_request(source: dict, page: int = 1) -> dict:
    """Build one page request without mutating the registered source config."""
    config = source.get("config", {})
    url = build_source_url(source, page=page)
    body = config.get("json_body")
    if isinstance(body, dict):
        body = dict(body)
        if source["adapter"] in {"shenzhen_registry", "guangzhou_products"}:
            body["pageNo"] = page
        elif source["adapter"] == "beijing_products":
            body["pageNum"] = page
            body["pageSize"] = min(int(config.get("page_size", 100)), 100)
        elif source["adapter"] == "zhejiang_products":
            body["pageNum"] = page
        elif source["adapter"] == "changchun_products":
            body["page"] = dict(body.get("page") or {})
            body["page"]["current"] = page
            body["page"]["size"] = min(int(config.get("page_size", 100)), 100)
        elif source["adapter"] == "jiangsu_products":
            body["pageNo"] = page
            body["pageSize"] = min(int(config.get("page_size", 100)), 100)
        elif source["adapter"] == "chinadep_products":
            body["pageNum"] = page
            body["pageSize"] = min(int(config.get("page_size", 500)), 500)
        keyword = str(config.get("keyword") or "").strip()
        if keyword and source["adapter"] == "shenzhen_registry":
            body["keyword"] = keyword
        elif keyword and source["adapter"] == "guangzhou_products":
            body["NAME"] = keyword
        elif keyword and source["adapter"] == "changchun_products":
            body["goodsName"] = keyword
        elif keyword and source["adapter"] == "zhejiang_products":
            body["keyword"] = keyword
        elif keyword and source["adapter"] == "beijing_products":
            body["searchName"] = keyword
        elif keyword and source["adapter"] == "jiangsu_products":
            body["categoryNames"] = keyword
        elif keyword and source["adapter"] == "chinadep_products":
            body["search"] = keyword
    if source["adapter"] == "ccgp_procurement" and page > 1:
        url = re.sub(r"index(?:_\d+)?\.htm$", f"index_{page - 1}.htm", source["url"])
    return {"url": url, "method": config.get("http_method", "GET"), "json_body": body, "referer": config.get("referer")}


def pagination_meta(source: dict, body: bytes, records: list[dict]) -> dict:
    adapter = source["adapter"]
    total = None
    raw_count = len(records)
    try:
        payload = _json(body)
        if adapter == "hangzhou_mall":
            total = payload.get("data", {}).get("entities", {}).get("total")
        elif adapter == "beijing_products":
            total = payload.get("data", {}).get("pageInfo", {}).get("total")
        elif adapter == "chinadep_products":
            total = payload.get("data", {}).get("total")
        elif adapter == "shenzhen_registry":
            total = payload.get("data", {}).get("totalCount")
        elif adapter == "guangzhou_products":
            extra = payload.get("extra") if isinstance(payload, dict) else None
            total = extra.get("total") if isinstance(extra, dict) else None
        elif adapter == "ckan":
            total = payload.get("result", {}).get("count")
        elif adapter == "modelscope":
            data = payload.get("data", {}) if isinstance(payload, dict) else {}
            total = data.get("total_count") or data.get("total")
        elif adapter == "changchun_products":
            total = payload.get("object", {}).get("total")
        elif adapter == "zhejiang_products":
            total = payload.get("data", {}).get("total")
        elif adapter == "deyang_services":
            decoded = _decode_obfuscated_json(payload)
            total = decoded.get("meta", {}).get("total")
        elif adapter == "beibu_products":
            total = payload.get("total")
        elif adapter == "jiangsu_products":
            total = payload.get("data", {}).get("totalCount")
    except (ValueError, TypeError, AttributeError):
        total = None
    if adapter == "ccgp_procurement":
        text = _decode_html(body)
        block = re.search(r'<ul[^>]+class=["\'][^"\']*c_list_bid[^"\']*["\'][^>]*>(.*?)</ul>', text, re.I | re.S)
        raw_count = len(re.findall(r"<li\b", block.group(1), re.I)) if block else 0
        pages = re.search(r"Pager\s*\(\s*\{\s*size\s*:\s*(\d+)", text)
        if pages and raw_count:
            total = int(pages.group(1)) * raw_count
    config = source.get("config", {})
    page_size = int(config.get("page_size") or config.get("rows") or config.get("limit") or max(len(records), 1))
    return {"total": int(total) if str(total or "").isdigit() else None, "page_size": max(page_size, 1), "raw_count": raw_count}


def supports_pagination(source: dict) -> bool:
    return source["adapter"] in {
        "modelscope", "ckan", "hangzhou_mall", "chinadep_products", "beijing_products",
        "shenzhen_registry", "guangzhou_products", "ccgp_procurement",
        "changchun_products", "deyang_services", "zhejiang_products", "browser_catalog",
        "beibu_products", "jiangsu_products",
    }


def parse_source(source: dict, body: bytes, final_url: str) -> list[dict]:
    adapter = source["adapter"]
    if adapter == "modelscope":
        return _parse_modelscope(source, body)
    if adapter == "huggingface":
        return _parse_huggingface(source, body)
    if adapter == "ckan":
        return _parse_ckan(source, body)
    if adapter == "rss":
        return _parse_rss(source, body)
    if adapter == "gdelt":
        return _parse_gdelt(source, body)
    if adapter == "html_links":
        return _parse_html_links(source, body, final_url)
    if adapter == "hangzhou_mall":
        return _parse_hangzhou_mall(source, body)
    if adapter == "beijing_products":
        return _parse_beijing_products(source, body)
    if adapter == "chinadep_products":
        return _parse_chinadep_products(source, body)
    if adapter == "shandong_registry":
        return _parse_shandong_registry(source, body, final_url)
    if adapter == "shenzhen_registry":
        return _parse_shenzhen_registry(source, body)
    if adapter == "guangzhou_products":
        return _parse_guangzhou_products(source, body)
    if adapter == "anhui_products":
        return _parse_anhui_products(source, body)
    if adapter == "changchun_products":
        return _parse_changchun_products(source, body)
    if adapter == "deyang_services":
        return _parse_deyang_services(source, body)
    if adapter == "fujian_applications":
        return _parse_fujian_applications(source, body)
    if adapter == "zhejiang_products":
        return _parse_zhejiang_products(source, body)
    if adapter == "beibu_products":
        return _parse_beibu_products(source, body)
    if adapter == "jiangsu_products":
        return _parse_jiangsu_products(source, body)
    if adapter == "official_exchange_links":
        return _parse_official_exchange_links(source, body, final_url)
    if adapter == "ccgp_procurement":
        return _parse_ccgp_procurement(source, body, final_url)
    if adapter == "portal_monitor":
        return []
    raise ValueError(f"unsupported adapter: {adapter}")


def collect_browser_catalog(source: dict) -> tuple[FetchResponse, list[dict], dict]:
    """Render a public catalog whose API payload is encrypted by its frontend.

    This collector reads only already-public product cards. It does not log in,
    bypass access controls or reverse private endpoints.
    """
    from playwright.sync_api import sync_playwright

    config = source.get("config", {})
    url = source["url"]
    keyword = str(config.get("keyword") or "").strip()
    if keyword:
        delimiter = "&" if "?" in url else "?"
        url += delimiter + urllib.parse.urlencode({"keyword": keyword})
    max_pages = max(1, min(int(config.get("max_pages", 2)), 250))
    selector = str(config.get("card_selector") or ".list-item-wrapper")
    parser_name = str(config.get("rendered_parser") or "default")
    records_by_id: dict[str, dict] = {}
    captured_pages: list[dict] = []
    advertised_total = None
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(ignore_https_errors=True, user_agent=USER_AGENT)
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        page.wait_for_selector(
            selector,
            timeout=max(25_000, min(int(config.get("wait_timeout_ms", 25_000)), 90_000)),
        )
        if parser_name == "hubei_vue_products":
            page_size = max(12, min(int(config.get("page_size", 100)), 100))
            captured = page.evaluate(
                """async ({pageSize, maxPages}) => {
                    let component = null;
                    const visit = (node, depth = 0) => {
                        if (!node || depth > 24 || component) return;
                        const vm = node.__vue__;
                        if (
                            vm && vm.$data && vm.$data.queryParams &&
                            Array.isArray(vm.$data.dataList) &&
                            vm.$api && vm.$api.product &&
                            vm.$api.product.getHotListMore
                        ) {
                            component = vm;
                            return;
                        }
                        for (const child of node.children || []) visit(child, depth + 1);
                    };
                    visit(document.body);
                    if (!component) throw new Error("Hubei public catalog component not found");
                    const total = Number(component.total || 0);
                    const pageCount = Math.min(
                        maxPages,
                        Math.max(1, Math.ceil(total / pageSize))
                    );
                    const pages = [];
                    const errors = [];
                    const keep = (row) => ({
                        productId: row.productId,
                        productNo: row.productNo,
                        productName: row.productName,
                        productDescription: row.productDescription,
                        productCategoryName: row.productCategoryName,
                        productCategoryType: row.productCategoryType,
                        productTypeName: row.productTypeName,
                        tradingOrganizationName: row.tradingOrganizationName,
                        tradingOrganizationId: row.tradingOrganizationId,
                        dealPackages: row.dealPackages,
                        sceneTypes: row.sceneTypes,
                        orderCount: row.orderCount,
                        deliveryType: row.deliveryType,
                        serviceTypeId: row.serviceTypeId,
                        createTime: row.createTime,
                        updateTime: row.updateTime,
                        productSource: row.productSource,
                        platforms: row.platforms,
                        productShowType: row.productShowType,
                        productStatus: row.productStatus,
                        productSellStatus: row.productSellStatus,
                        dtpProductMerchantTagEntity: row.dtpProductMerchantTagEntity,
                        authMethod: row.authMethod
                    });
                    for (let pageNum = 1; pageNum <= pageCount; pageNum += 1) {
                        const query = {
                            ...component.queryParams,
                            pageNum,
                            pageSize,
                            sceneTypes: component.queryParams.sceneType
                                ? [component.queryParams.sceneType] : [],
                            tradingOrganizationId:
                                component.$route.query.tradingOrgId || undefined
                        };
                        delete query.sceneType;
                        let response = null;
                        let lastError = "";
                        for (let attempt = 1; attempt <= 3; attempt += 1) {
                            try {
                                response = await Promise.race([
                                    component.$api.product.getHotListMore(query),
                                    new Promise((_, reject) => setTimeout(
                                        () => reject(new Error("official request timeout")),
                                        45000
                                    ))
                                ]);
                                if (response && Array.isArray(response.rows)) break;
                                throw new Error("official response has no rows");
                            } catch (error) {
                                lastError = String(error && error.message || error);
                                await new Promise(resolve => setTimeout(resolve, 500 * attempt));
                            }
                        }
                        if (!response || !Array.isArray(response.rows)) {
                            errors.push({page: pageNum, error: lastError});
                            continue;
                        }
                        pages.push({
                            page: pageNum,
                            pageSize,
                            rows: response.rows.map(keep)
                        });
                        if (response.rows.length < pageSize) break;
                    }
                    return {
                        total,
                        pages,
                        errors,
                        options: {
                            scene: component.options && component.options.scene || [],
                            delivery_type:
                                component.options && component.options.delivery_type || [],
                            product_show_type:
                                component.options && component.options.product_show_type || [],
                            product_sale_type:
                                component.options && component.options.product_sale_type || []
                        }
                    };
                }""",
                {"pageSize": page_size, "maxPages": max_pages},
            )
            options = captured.get("options") or {}
            for captured_page in captured.get("pages") or []:
                for row in captured_page.get("rows") or []:
                    record = _parse_hubei_vue_product(source, row, options)
                    if record:
                        records_by_id[record["external_id"]] = record
            final_url = page.url
            browser.close()
            body = json.dumps(
                {
                    "collection_mode": "official_frontend_structured_catalog",
                    "advertised_total": captured.get("total"),
                    "pages": captured.get("pages") or [],
                    "errors": captured.get("errors") or [],
                    "options": options,
                },
                ensure_ascii=False,
            ).encode("utf-8")
            return FetchResponse(
                url=final_url, status=200, content_type="application/json",
                body=body, fetched_at=datetime.now(timezone.utc).isoformat(),
            ), list(records_by_id.values()), {
                "pages_fetched": len(captured.get("pages") or []),
                "advertised_total": captured.get("total"),
                "page_errors": captured.get("errors") or [],
            }
        if parser_name == "snsldata_vue_products":
            page_size = max(9, min(int(config.get("page_size", 100)), 100))
            captured = page.evaluate(
                """async ({selector, pageSize, maxPages}) => {
                    const node = document.querySelector(selector);
                    let component = node && node.__vue__;
                    while (
                        component &&
                        !(
                            Array.isArray(component.resourceDataList) &&
                            component.pager &&
                            typeof component.search === "function"
                        )
                    ) {
                        component = component.$parent;
                    }
                    if (!component) {
                        throw new Error("Shaanxi public product-list component not found");
                    }
                    const total = Number(component.total || 0);
                    const pageCount = Math.min(
                        maxPages,
                        Math.max(1, Math.ceil(total / pageSize))
                    );
                    const keep = (row) => ({
                        productId: row.productId,
                        id: row.id,
                        productNickName: row.productNickName,
                        productName: row.productName,
                        productDescription: row.productDescription,
                        classificationName: row.classificationName,
                        productCategoryName: row.productCategoryName,
                        productTypeName: row.productTypeName,
                        productCategory: row.productCategory,
                        productType: row.productType,
                        deliveryType: row.deliveryType,
                        deliveryTypeName: row.deliveryTypeName,
                        tradingOrganizationName: row.tradingOrganizationName,
                        tradingOrganizationId: row.tradingOrganizationId,
                        evaluationScore: row.evaluationScore,
                        isPreProduct: row.isPreProduct,
                        preProductId: row.preProductId,
                        dealPackages: row.dealPackages,
                        sceneTypes: row.sceneTypes,
                        productClassification: row.productClassification,
                        freeUseCount: row.freeUseCount,
                        createTime: row.createTime,
                        updateTime: row.updateTime,
                        publishTime: row.publishTime
                    });
                    const pages = [];
                    const errors = [];
                    for (let pageNum = 1; pageNum <= pageCount; pageNum += 1) {
                        component.pager.pageNum = pageNum;
                        component.pager.pageSize = pageSize;
                        try {
                            await Promise.resolve(component.search());
                            await component.$nextTick();
                            const started = Date.now();
                            while (component.loading && Date.now() - started < 45000) {
                                await new Promise(resolve => setTimeout(resolve, 100));
                            }
                            const rows = Array.isArray(component.resourceDataList)
                                ? component.resourceDataList.map(keep) : [];
                            pages.push({page: pageNum, pageSize, rows});
                            if (rows.length < pageSize) break;
                        } catch (error) {
                            errors.push({
                                page: pageNum,
                                error: String(error && error.message || error)
                            });
                        }
                    }
                    return {total, pages, errors};
                }""",
                {"selector": selector, "pageSize": page_size, "maxPages": max_pages},
            )
            raw_items_seen = sum(
                len(captured_page.get("rows") or [])
                for captured_page in (captured.get("pages") or [])
            )
            for captured_page in captured.get("pages") or []:
                for row in captured_page.get("rows") or []:
                    record = _parse_snsldata_vue_product(source, row)
                    if record:
                        records_by_id[record["external_id"]] = record
            normalized_total = len(records_by_id)
            duplicate_rows = max(0, raw_items_seen - normalized_total)
            final_url = page.url
            browser.close()
            body = json.dumps(
                {
                    "collection_mode": "official_frontend_structured_catalog",
                    "advertised_total": captured.get("total"),
                    "raw_items_seen": raw_items_seen,
                    "normalized_total": normalized_total,
                    "duplicate_rows": duplicate_rows,
                    "pages": captured.get("pages") or [],
                    "errors": captured.get("errors") or [],
                },
                ensure_ascii=False,
            ).encode("utf-8")
            return FetchResponse(
                url=final_url, status=200, content_type="application/json",
                body=body, fetched_at=datetime.now(timezone.utc).isoformat(),
            ), list(records_by_id.values()), {
                "pages_fetched": len(captured.get("pages") or []),
                "advertised_total": captured.get("total"),
                "raw_items_seen": raw_items_seen,
                "normalized_total": normalized_total,
                "duplicate_rows": duplicate_rows,
                "page_errors": captured.get("errors") or [],
            }
        total_match = re.search(r"共\s*([\d,]+)\s*条", page.locator("body").inner_text())
        if total_match:
            advertised_total = int(total_match.group(1).replace(",", ""))
        for page_number in range(1, max_pages + 1):
            card_locator = page.locator(selector)
            cards = card_locator.all_inner_texts()
            hrefs = card_locator.evaluate_all(
                "(nodes) => nodes.map((node) => node.getAttribute('href') || '')"
            )
            captured_pages.append({"page": page_number, "cards": cards, "hrefs": hrefs})
            for index, raw_text in enumerate(cards):
                if parser_name == "hubei_product_links":
                    record = _parse_hubei_rendered_product_link(
                        source,
                        raw_text,
                        hrefs[index] if index < len(hrefs) else "",
                    )
                else:
                    record = _parse_rendered_product_card(source, raw_text, page.url)
                if record:
                    records_by_id[record["external_id"]] = record
            if page_number >= max_pages:
                break
            next_button = page.locator("button.btn-next").first
            if next_button.count() == 0 or next_button.is_disabled():
                break
            previous_first = cards[0] if cards else ""
            next_button.click()
            try:
                page.wait_for_function(
                    """([selector, previous]) => {
                        const card=document.querySelector(selector);
                        return card && (card.innerText||'').trim() !== previous.trim();
                    }""",
                    [selector, previous_first],
                    timeout=max(
                        8_000,
                        min(int(config.get("page_change_timeout_ms", 8_000)), 60_000),
                    ),
                )
            except Exception:
                page.wait_for_timeout(
                    max(900, min(int(config.get("page_change_fallback_ms", 900)), 10_000))
                )
                current_first = (
                    page.locator(selector).first.inner_text()
                    if page.locator(selector).count()
                    else ""
                )
                if current_first.strip() == previous_first.strip():
                    break
        final_url = page.url
        browser.close()
    body = json.dumps(
        {"collection_mode": "official_browser_rendered_catalog", "pages": captured_pages},
        ensure_ascii=False,
    ).encode("utf-8")
    return FetchResponse(
        url=final_url, status=200, content_type="application/json",
        body=body, fetched_at=datetime.now(timezone.utc).isoformat(),
    ), list(records_by_id.values()), {
        "pages_fetched": len(captured_pages),
        "advertised_total": advertised_total,
    }


def collect_legacy_exchange(source: dict, db_path: str) -> tuple[FetchResponse, list[dict]]:
    """Bridge existing exchange scrapers into the persistent intelligence model.

    The snapshot contains their normalized records (including raw_json when the
    adapter provides it), because the legacy scraper classes own their HTTP
    requests internally.
    """
    from scraper import SCRAPER_REGISTRY

    config = source.get("config", {})
    exchange_id = config.get("exchange_id")
    scraper_class = SCRAPER_REGISTRY.get(exchange_id)
    if scraper_class is None:
        raise RuntimeError(f"legacy exchange scraper unavailable: {exchange_id}")
    scraper = scraper_class(db_path)
    items = scraper.list_products(
        keyword=config.get("keyword", "医疗"),
        max_pages=int(config.get("max_pages", 5)),
    )
    saved = scraper.save(items)
    scraper.log("intelligence", "success" if saved else "empty", saved)
    serialized = [asdict(item) for item in items]
    body = json.dumps(serialized, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    fetched_at = datetime.now(timezone.utc).isoformat()
    response = FetchResponse(
        url=source.get("url") or f"exchange://{exchange_id}",
        status=200,
        content_type="application/json; snapshot-kind=normalized-legacy-records",
        body=body,
        fetched_at=fetched_at,
    )
    records = []
    for item in items:
        tags = [value for value in [item.category, item.subcategory, item.price_type] if value]
        metadata = {
            "price_type": item.price_type,
            "price_value": item.price_value,
            "price_unit": item.price_unit,
            "price_raw": item.price_raw,
            "data_count": item.data_count,
            "storage_size": item.storage_size,
            "update_frequency": item.update_frequency,
            "application": item.application,
            "contact_phone": item.contact_phone,
            "contact_email": item.contact_email,
            "confidence": item.confidence,
            "snapshot_kind": "normalized_legacy_records",
            "evidence_level": "official_listing",
        }
        records.append({
            "record_type": "dataset",
            "external_id": item.product_id,
            "title": item.title,
            "provider": item.provider,
            "description": item.description,
            "url": item.source_url or source.get("url") or "",
            "category": config.get("category", "数据交易产品"),
            "region": "CN",
            "language": "zh-CN",
            "license": "",
            "tags": tags,
            "published_at": _normal_date(item.release_date),
            "source_updated_at": _normal_date(item.release_date),
            "metadata": metadata,
        })
    return response, records


def _json(body: bytes) -> Any:
    return json.loads(body.decode("utf-8-sig", errors="replace"))


def _clean_text(value: Any, limit: int = 20_000) -> str:
    if value is None:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(value))
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _normal_date(value: Any, assume_timezone: str = "UTC") -> str | None:
    if not value:
        return None
    text = str(value).strip()
    if re.fullmatch(r"\d{10,13}", text):
        try:
            stamp = int(text)
            if len(text) == 13:
                stamp /= 1000
            return datetime.fromtimestamp(stamp, tz=timezone.utc).isoformat()
        except (ValueError, OSError, OverflowError):
            pass
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(assume_timezone))
        return dt.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError):
        pass
    compact = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z?", text)
    if compact:
        dt = datetime.strptime("".join(compact.groups()), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
        return dt.isoformat()
    try:
        normalized = text.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(assume_timezone))
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def _parse_modelscope(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("data", {}).get("datasets", []) if isinstance(payload, dict) else []
    category = source.get("config", {}).get("category", "AI数据集")
    items = []
    for row in rows:
        external_id = str(row.get("id") or "").strip()
        if not external_id:
            continue
        tags = row.get("tags") or []
        metadata = {
            "file_size": row.get("file_size"),
            "downloads": row.get("downloads"),
            "likes": row.get("likes"),
            "private": row.get("private"),
            "gated": row.get("gated"),
            "login_required": row.get("login_required"),
        }
        items.append({
            "record_type": "dataset",
            "external_id": external_id,
            "title": row.get("display_name") or external_id,
            "provider": external_id.split("/", 1)[0],
            "description": row.get("description") or "",
            "url": f"https://modelscope.cn/datasets/{external_id}",
            "category": category,
            "region": source.get("region", "CN"),
            "language": "zh-CN",
            "license": row.get("license") or "",
            "tags": tags,
            "published_at": _normal_date(row.get("created_at")),
            "source_updated_at": _normal_date(row.get("last_modified")),
            "metadata": metadata,
        })
    return items


def _parse_huggingface(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload if isinstance(payload, list) else []
    category = source.get("config", {}).get("category", "AI数据集")
    items = []
    for row in rows:
        external_id = str(row.get("id") or row.get("_id") or "").strip()
        if not external_id:
            continue
        card = row.get("cardData") if isinstance(row.get("cardData"), dict) else {}
        items.append({
            "record_type": "dataset",
            "external_id": external_id,
            "title": external_id.split("/")[-1],
            "provider": row.get("author") or external_id.split("/", 1)[0],
            "description": card.get("pretty_name") or card.get("description") or "",
            "url": f"https://huggingface.co/datasets/{external_id}",
            "category": category,
            "region": source.get("region", "GLOBAL"),
            "language": _first_value(card.get("language")),
            "license": _first_value(card.get("license")),
            "tags": row.get("tags") or [],
            "published_at": _normal_date(row.get("createdAt")),
            "source_updated_at": _normal_date(row.get("lastModified")),
            "metadata": {"downloads": row.get("downloads"), "likes": row.get("likes"), "gated": row.get("gated")},
        })
    return items


def _first_value(value: Any) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value or "")


def _parse_ckan(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("result", {}).get("results", []) if isinstance(payload, dict) else []
    config = source.get("config", {})
    portal = config.get("portal", "").rstrip("/")
    items = []
    for row in rows:
        external_id = str(row.get("id") or row.get("name") or "").strip()
        if not external_id:
            continue
        organization = row.get("organization") if isinstance(row.get("organization"), dict) else {}
        tags = [t.get("display_name") or t.get("name") for t in (row.get("tags") or []) if isinstance(t, dict)]
        dataset_url = row.get("url") or f"{portal}/dataset/{row.get('name') or external_id}"
        resources = row.get("resources") or []
        formats = sorted({str(r.get("format") or "").upper() for r in resources if isinstance(r, dict) and r.get("format")})
        items.append({
            "record_type": "dataset",
            "external_id": external_id,
            "title": row.get("title") or row.get("name") or external_id,
            "provider": organization.get("title") or organization.get("name") or row.get("author") or "",
            "description": row.get("notes") or "",
            "url": dataset_url,
            "category": config.get("category", "开放数据"),
            "region": source.get("region", "GLOBAL"),
            "language": row.get("language") or "",
            "license": row.get("license_title") or row.get("license_id") or "",
            "tags": [x for x in tags if x],
            "published_at": _normal_date(row.get("metadata_created")),
            "source_updated_at": _normal_date(row.get("metadata_modified")),
            "metadata": {"resource_count": len(resources), "formats": formats, "version": row.get("version")},
        })
    return items


def _dataset_record(
    source: dict,
    external_id: Any,
    title: Any,
    provider: Any = "",
    description: Any = "",
    url: str = "",
    tags: list[Any] | None = None,
    published_at: Any = None,
    updated_at: Any = None,
    metadata: dict | None = None,
) -> dict:
    metadata = dict(metadata or {})
    metadata.setdefault("date_confidence", "authoritative" if (published_at or updated_at) else "unknown")
    return {
        "record_type": "dataset",
        "external_id": str(external_id),
        "title": _clean_text(title),
        "provider": _clean_text(provider),
        "description": _clean_text(description),
        "url": url or source.get("url", ""),
        "category": source.get("config", {}).get("category", "医疗数据产品"),
        "region": "CN",
        "language": "zh-CN",
        "license": "",
        "tags": [_clean_text(tag, 120) for tag in (tags or []) if tag],
        "published_at": _normal_date(published_at, "Asia/Shanghai"),
        "source_updated_at": _normal_date(updated_at or published_at, "Asia/Shanghai"),
        "metadata": metadata,
    }


def _parse_beijing_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("list", []) if isinstance(data, dict) else []
    items = []
    for row in rows:
        external_id, title = row.get("id"), row.get("productName")
        if external_id is None or not title:
            continue
        price = row.get("unitPrice")
        if price in (None, ""):
            price = row.get("setracemoneyName")
        items.append(_dataset_record(
            source, external_id, title, row.get("orgName"),
            row.get("productIntroduction") or row.get("detailedIntroduction"),
            "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail"
            f"?id={urllib.parse.quote(str(external_id))}",
            [
                row.get("productTypeName"), row.get("industry"), row.get("territory"),
                *(row.get("productKeywords") or []),
            ],
            None, None,
            {
                "price": price, "price_type": row.get("setracemoneyName"),
                "product_type": row.get("productTypeName"), "data_scale": row.get("dataScale"),
                "restrictions_on_use": _clean_text(row.get("restrictionsOnUse"), 3000),
                "transaction_status": row.get("transactionStatus"),
                "data_source_rating": row.get("dataSourceRating"),
                "total": data.get("pageInfo", {}).get("total"),
                "detail_page_id": str(external_id),
                "detail_page_verified": True,
                "evidence_level": "official_listing",
            },
        ))
    return items


def enrich_beijing_product_record(record: dict, body: bytes) -> dict:
    """Merge fields from the public single-product detail API."""
    payload = _json(body)
    detail = payload.get("data", {}) if isinstance(payload, dict) else {}
    if not isinstance(detail, dict) or str(detail.get("id") or "") != str(record.get("external_id") or ""):
        raise ValueError("Beijing detail response does not match the requested product")
    metadata = dict(record.get("metadata") or {})
    phone = str(detail.get("phone") or "").strip()
    metadata.update({
        "detail_page_verified": True,
        "detail_page_id": str(detail.get("id")),
        "product_code": detail.get("productCode"),
        "product_status": detail.get("productStatus"),
        "transaction_status": detail.get("transactionStatus"),
        "data_scale": detail.get("dataScale"),
        "data_product_sources": detail.get("dataProductSources"),
        "restrictions_on_use": _clean_text(detail.get("restrictionsOnUse"), 5000),
        "contact_name": _clean_text(detail.get("contacts"), 200),
        "contact_email": _clean_text(detail.get("email"), 300),
        "sample_available": bool(detail.get("productExample")),
        "compliance_commitment_available": bool(detail.get("dataProductRegistrationCommitmentLetter")),
        "authorization_document_available": bool(detail.get("authorizationForDataUse")),
        "quality_report_available": bool(detail.get("thirdPartyDataQualityAssessmentReport")),
    })
    if re.fullmatch(r"[0-9+()\-\s]{7,30}", phone):
        metadata["contact_phone"] = phone
    if (
        metadata.get("contact_name")
        and (metadata.get("contact_phone") or metadata.get("contact_email"))
    ):
        metadata["contact_role"] = "seller"
    record["provider"] = _clean_text(detail.get("orgName") or record.get("provider"))
    record["description"] = _clean_text(
        detail.get("detailedIntroduction") or detail.get("productIntroduction") or record.get("description"),
        20_000,
    )
    record["metadata"] = metadata
    return record


def enrich_zhejiang_product_record(record: dict, body: bytes) -> dict:
    """Verify a Zhejiang listing against its public product-detail API."""
    payload = _json(body)
    detail = payload.get("data", {}) if isinstance(payload, dict) else {}
    external_id = str(record.get("external_id") or "")
    product_id = str(detail.get("productId") or "")
    if payload.get("code") != "SUCCESS" or not isinstance(detail, dict) or product_id != external_id:
        raise ValueError("Zhejiang detail response does not match the requested product")
    product_type = detail.get("productType")
    if product_type is None:
        raise ValueError("Zhejiang detail response is missing productType")
    metadata = dict(record.get("metadata") or {})
    metadata.update({
        "detail_page_verified": True,
        "detail_page_id": product_id,
        "detail_product_type": product_type,
        "detail_product_name": _clean_text(detail.get("productName"), 500),
        "detail_checked_at": datetime.now(timezone.utc).isoformat(),
        "product_class": detail.get("productClass") or metadata.get("product_class"),
        "product_type": detail.get("productTypeName") or metadata.get("product_type"),
        "price": detail.get("displayPrice") or metadata.get("price"),
        "visit_count": detail.get("visitCount"),
    })
    record["url"] = (
        "https://ditm.zjdex.com/data-service/product-details"
        f"?id={urllib.parse.quote(product_id)}&productType={urllib.parse.quote(str(product_type))}"
    )
    record["title"] = _clean_text(detail.get("productName") or record.get("title"), 1000)
    record["provider"] = _clean_text(detail.get("companyName") or record.get("provider"), 1000)
    record["description"] = _clean_text(detail.get("productDesc") or record.get("description"), 20_000)
    record["metadata"] = metadata
    return record


def enrich_beibu_product_record(record: dict, body: bytes) -> dict:
    """Merge the public North Bay exchange product-detail response."""
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    info = data.get("productInfo", {}) if isinstance(data, dict) else {}
    if not isinstance(info, dict):
        info = {}
    external_id = str(record.get("external_id") or "")
    detail_id = str(data.get("id") or "")
    if payload.get("code") not in (0, 200) or detail_id != external_id:
        raise ValueError("North Bay detail response does not match the requested product")
    if not info and not data.get("detailIntroduction"):
        raise ValueError("North Bay detail response is missing product information")
    metadata = dict(record.get("metadata") or {})
    metadata.update({
        "detail_page_verified": True,
        "detail_page_id": detail_id,
        "detail_checked_at": datetime.now(timezone.utc).isoformat(),
        "product_registration_id": info.get("id"),
        "product_registration_no": info.get("productRegistrationNo"),
        "product_no": info.get("productNo") or info.get("productCode"),
        "product_type": info.get("productTypeName") or info.get("productType"),
        "product_status": info.get("productStatus"),
        "industry": info.get("industryName") or info.get("industry"),
        "update_frequency": info.get("updateCycleName") or info.get("updateCycle"),
        "data_source": info.get("dataSource"),
        "data_coverage": info.get("dataCoverage"),
        "data_size": info.get("dataSize"),
        "record_count": info.get("recordCount"),
        "usage_scenario": info.get("usageScenario"),
        "delivery_content": info.get("deliveryContent"),
        "quality_description": info.get("qualityDescription") or info.get("dataQuality"),
        "compliance_description": info.get("complianceDescription") or info.get("compliance"),
        "registration_date": info.get("registrationDate"),
        "publicity_date": info.get("publicityDate"),
    })
    metadata.update(_public_contact_metadata(info))
    record["title"] = _clean_text(
        data.get("goodsName") or info.get("productName") or record.get("title"), 1000,
    )
    record["provider"] = _clean_text(
        data.get("supplierName")
        or info.get("companyCn")
        or info.get("companyName")
        or record.get("provider"),
        1000,
    )
    record["description"] = _clean_text(
        data.get("detailIntroduction")
        or info.get("productIntroduction")
        or info.get("productDescription")
        or record.get("description"),
        20_000,
    )
    record["published_at"] = _normal_date(
        info.get("registrationDate") or data.get("createTime"), "Asia/Shanghai",
    ) or record.get("published_at")
    record["source_updated_at"] = _normal_date(
        data.get("updateTime") or info.get("publicityStartDate"), "Asia/Shanghai",
    ) or record.get("source_updated_at")
    record["metadata"] = metadata
    return record


def _public_contact_metadata(row: dict) -> dict:
    """Keep contact fields only when the official public response exposes them."""
    aliases = {
        "contact_name": (
            "contactName", "contact_name", "contactPerson", "linkman", "lxr", "LXR",
        ),
        "contact_phone": (
            "contactPhone", "contact_phone", "phone", "mobile", "telephone",
            "servicePhone", "linkPhone", "lxdh", "LXDH",
        ),
        "contact_email": (
            "contactEmail", "contact_email", "email", "mail", "serviceEmail",
        ),
    }
    contact: dict[str, str] = {}
    for output_key, keys in aliases.items():
        value = next((row.get(key) for key in keys if row.get(key) not in (None, "")), None)
        if value is not None:
            contact[output_key] = _clean_text(value, 300)
    if contact.get("contact_name") and (
        contact.get("contact_phone") or contact.get("contact_email")
    ):
        contact["contact_role"] = "seller"
    return contact


def _parse_hangzhou_mall(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    entity = payload.get("data", {}).get("entities", {}) if isinstance(payload, dict) else {}
    rows = entity.get("data", []) if isinstance(entity, dict) else []
    items = []
    for row in rows:
        external_id = row.get("id") or row.get("itemCode")
        if not external_id or not row.get("name"):
            continue
        extra = row.get("extra") if isinstance(row.get("extra"), dict) else {}
        items.append(_dataset_record(
            source, external_id, row.get("name"), row.get("agencyName") or row.get("shopName"),
            row.get("desc") or extra.get("desc"),
            f"https://mall.hzdex.cn/data-exchange/{urllib.parse.quote(str(external_id))}",
            [row.get("frontCategoryName"), extra.get("certificate_code"), extra.get("frequency")],
            row.get("createTime"), row.get("updateTime"),
            {
                "item_code": row.get("itemCode"), "price": row.get("viewPrice"),
                "low_price": row.get("lowPrice"), "fee_type": row.get("feeType"),
                "certificate_code": extra.get("certificate_code"),
                "total_data_volume": extra.get("totalDataVolume"),
                "data_scope": extra.get("dataScopeValue"), "total": entity.get("total"),
                **_public_contact_metadata(row),
                "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_chinadep_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("list", []) if isinstance(data, dict) else []
    items = []
    for row in rows:
        external_id = row.get("id") or row.get("sysId") or row.get("registCode")
        if not external_id or not row.get("dataName"):
            continue
        content_description = row.get("contentDescription")
        if isinstance(content_description, str) and content_description.lstrip().startswith("{"):
            try:
                content_description = json.loads(content_description)
            except json.JSONDecodeError:
                pass
        if isinstance(content_description, dict):
            content_description = (
                content_description.get("overall_description")
                or content_description.get("description")
                or content_description.get("desc")
            )
        tags = [
            row.get("appSector"), row.get("appSectorLevel1"), row.get("appSectorLevel2"),
            row.get("serviceType"), row.get("productType"),
            source.get("config", {}).get("keyword"),
        ]
        for field in ("aiTag", "sectorName", "zoneName"):
            value = row.get(field)
            if isinstance(value, list):
                tags.extend(value)
            elif value:
                tags.append(value)
        keywords = row.get("keyWord")
        if isinstance(keywords, str):
            tags.extend(re.split(r"[,，;；\s]+", keywords))
        detail_url = row.get("sourceUrl")
        if not detail_url and row.get("operationSubject"):
            detail_url = (
                "https://nidts.chinadep.com/trading-market/product/detail"
                f"?id={urllib.parse.quote(str(external_id))}"
                "&type=2&from=admin&productType=2"
            )
        items.append(_dataset_record(
            source, external_id, row.get("dataName"),
            row.get("supplierCompanyName") or row.get("supCompanyName"),
            row.get("dataContent") or content_description or row.get("listedDesc") or row.get("userCase"),
            detail_url or "https://nidts.chinadep.com/trading-market/product",
            tags,
            row.get("supplierProductReleaseTime") or row.get("listDate") or row.get("createTime"),
            row.get("updateTime") or row.get("supplierProductReleaseTime"),
            {
                "sys_id": row.get("sysId"), "registration_code": row.get("registCode"),
                "listed_product_code": row.get("listedProductCode"), "price": row.get("price"),
                "zone": row.get("zoneName") or row.get("zone"),
                "listed_status": row.get("serviceType") or row.get("listedStatus"),
                "data_topic": row.get("dataTopic"),
                "listed_system": row.get("operationSubject") or row.get("listedSys"),
                "operation_subject": row.get("operationSubject"),
                "data_type": row.get("dataType"),
                "composition_type": row.get("compositionType"),
                "official_query_total": data.get("total"),
                "total": data.get("total"),
                **_public_contact_metadata(row),
                "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_shandong_registry(source: dict, body: bytes, final_url: str) -> list[dict]:
    parser = _LinkParser()
    parser.feed(_decode_html(body))
    seen: set[str] = set()
    items = []
    for href, title in parser.links:
        if "regDetails" not in href or not title:
            continue
        url = urllib.parse.urljoin(final_url, href)
        if url in seen:
            continue
        seen.add(url)
        external_id = href.rstrip("/").split("/")[-1]
        items.append(_dataset_record(
            source, external_id, title, "", "", url, ["数据登记", "山东"],
            metadata={"evidence_level": "official_registration"},
        ))
    return items


def _parse_shenzhen_registry(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("rows", []) if isinstance(data, dict) else []
    items = []
    for row in rows:
        external_id = row.get("id") or row.get("registerNo")
        if not external_id or not row.get("dataName"):
            continue
        items.append(_dataset_record(
            source, external_id, row.get("dataName"), row.get("companyName"), row.get("dataDescription"),
            f"https://datareg.szdex.com/trade-frame-reg/#/trade-regportal/registration/detail?id={external_id}",
            [row.get("registerObjState"), row.get("registerObjType"), row.get("territorialScope")],
            row.get("firstPubTime") or row.get("registerTime"), row.get("updateTime") or row.get("registerTime"),
            {
                "registration_no": row.get("registerNo"), "data_ipr_type": row.get("dataIprType"),
                "data_form": row.get("dataForm"), "data_scale": row.get("dataScale"),
                "update_frequency": row.get("updateFrequency"), "total": data.get("totalCount"),
                **_public_contact_metadata(row),
                "evidence_level": "official_registration",
            },
        ))
    return items


def _parse_guangzhou_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("data", []) if isinstance(payload, dict) else []
    items = []
    for row in rows:
        external_id = row.get("ID") or row.get("CPBH")
        if not external_id or not row.get("CPMC"):
            continue
        items.append(_dataset_record(
            source, external_id, row.get("CPMC"), row.get("KHQC"), row.get("CPMS"),
            f"https://www.cantonde.com/sjjy.html#/detail?id={external_id}",
            [row.get("YYCJMC"), row.get("FCLASSMC"), row.get("FSUBCLASSMC"), row.get("GXPLMC")],
            row.get("SJSJ"), row.get("SJSJ"),
            {
                "product_code": row.get("CPBH"), "price": row.get("CPJG") or row.get("CPJGWB"),
                "update_frequency": row.get("GXPLMC"), "application_scene": row.get("YYCJMC"),
                "listed_status": row.get("CPZT"), "views": row.get("WGCS"),
                "total": (payload.get("extra") or {}).get("total") if isinstance(payload.get("extra"), dict) else None,
                "date_confidence": "declared",
                "source_date_field": "SJSJ",
                **_public_contact_metadata(row),
                "evidence_level": "official_listing",
            },
        ))
    return items


def _decode_obfuscated_json(payload: dict) -> dict:
    """Decode the explicit base64-json-v1 wrapper used by a public catalog."""
    if not isinstance(payload, dict):
        return {}
    if payload.get("encoding") != "base64-json-v1" or not payload.get("payload"):
        return payload
    try:
        decoded = base64.b64decode(str(payload["payload"]))
        value = json.loads(decoded.decode("utf-8"))
        return value if isinstance(value, dict) else {}
    except (ValueError, TypeError, json.JSONDecodeError):
        return {}


def _parse_anhui_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("data", []) if isinstance(payload, dict) else []
    if isinstance(rows, dict):
        rows = rows.get("records") or rows.get("list") or []
    items = []
    for row in rows if isinstance(rows, list) else []:
        external_id = row.get("proResourceId")
        title = row.get("proResourceName")
        if not external_id or not title:
            continue
        tags = row.get("productTag")
        tags = re.split(r"[,，;；]+", tags) if isinstance(tags, str) else []
        items.append(_dataset_record(
            source, external_id, title, row.get("companyName"), row.get("proResourceDesc"),
            f"https://www.ahdexc.com/productDetail?id={urllib.parse.quote(str(external_id))}",
            [*tags, row.get("proResourceType")], row.get("launchDate"), row.get("launchDate"),
            {
                "price": row.get("itemPrice"), "views": row.get("views"),
                "pay_count": row.get("payNum"), "product_type": row.get("proResourceType"),
                **_public_contact_metadata(row),
                "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_changchun_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("object", {}) if isinstance(payload, dict) else {}
    rows = data.get("records", []) if isinstance(data, dict) else []
    items = []
    for row in rows:
        external_id, title = row.get("id"), row.get("goodsName")
        if not external_id or not title:
            continue
        items.append(_dataset_record(
            source, external_id, title, row.get("traderName"),
            row.get("specDescribe") or row.get("keyword"),
            f"https://www.dbdatacloud.com/detail/{urllib.parse.quote(str(external_id))}",
            [row.get("keyword"), row.get("specName")], row.get("createtime"), row.get("createtime"),
            {
                "price": row.get("salePrice"), "original_price": row.get("originalPrice"),
                "price_unit": row.get("unit"), "goods_type_id": row.get("goodsTypeId"),
                **_public_contact_metadata(row),
                "total": data.get("total"), "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_deyang_services(source: dict, body: bytes) -> list[dict]:
    payload = _decode_obfuscated_json(_json(body))
    rows = payload.get("data", []) if isinstance(payload, dict) else []
    items = []
    for row in rows:
        external_id, title = row.get("id"), row.get("service_name")
        if external_id is None or not title:
            continue
        items.append(_dataset_record(
            source, external_id, title, row.get("provider"), row.get("data_source"),
            row.get("redirect_url") if str(row.get("redirect_url") or "").startswith("http") else "http://www.dysdsj.com/high-data",
            [row.get("type"), *(row.get("tags") or [])], row.get("created_at"), row.get("updated_at"),
            {
                "view_count": row.get("view_count"), "download_count": row.get("download_count"),
                "data_source": row.get("data_source"), "total": payload.get("meta", {}).get("total"),
                **_public_contact_metadata(row),
                "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_fujian_applications(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload if isinstance(payload, list) else []
    items = []
    for row in rows:
        external_id, title = row.get("contentId"), row.get("title")
        if external_id is None or not title:
            continue
        items.append(_dataset_record(
            source, external_id, f"{title}数据应用目录", "福建大数据交易所", row.get("detail"),
            row.get("externalLink") or "https://www.fjbdex.com/#/home",
            [title, "行业目录", "创新应用"], None, None,
            {
                "catalog_scope": True, "sort": row.get("sort"),
                "evidence_level": "official_catalog_scope",
                "date_confidence": "unknown",
            },
        ))
    return items


def _parse_zhejiang_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("list", []) if isinstance(data, dict) else []
    items = []
    for row in rows:
        external_id, title = row.get("id"), row.get("name")
        if not external_id or not title:
            continue
        labels = row.get("labelList") if isinstance(row.get("labelList"), list) else []
        label_names = [label.get("name") for label in labels if isinstance(label, dict)]
        product_type = row.get("productType")
        items.append(_dataset_record(
            source, external_id, title, row.get("providerCompanyName"), row.get("description"),
            (
                "https://ditm.zjdex.com/data-service/product-details"
                f"?id={urllib.parse.quote(str(external_id))}"
                f"&productType={urllib.parse.quote(str(product_type))}"
            ),
            [row.get("productClassName"), row.get("productTypeName"), row.get("productCategoryName"), *label_names],
            row.get("releaseTime"), row.get("releaseTime"),
            {
                "price": row.get("displayPrice"), "product_class": row.get("productClass"),
                "product_type": row.get("productTypeName"), "product_type_code": product_type,
                "visit_count": row.get("visitCount"),
                "high_quality_claimed": "高质量数据集专区" in label_names,
                **_public_contact_metadata(row),
                "total": data.get("total"), "evidence_level": "official_listing",
            },
        ))
    return items


def _beibu_price_terms(row: dict) -> list[dict]:
    terms: list[dict] = []
    for key, dimension in (("numberList", "quantity"), ("timeList", "duration")):
        values = row.get(key)
        if not isinstance(values, list):
            continue
        for value in values:
            if not isinstance(value, dict):
                continue
            term = {
                "dimension": dimension,
                "price": value.get("price") or value.get("amount"),
                "unit": value.get("unit") or value.get("unitName"),
                "minimum": value.get("min") or value.get("minValue"),
                "maximum": value.get("max") or value.get("maxValue"),
                "quantity": value.get("numberCalls") or value.get("quantity"),
                "duration_days": value.get("limitDays") or value.get("time") or value.get("days"),
            }
            if any(item not in (None, "") for item in term.values()):
                terms.append(term)
    return terms


def _parse_beibu_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("rows", []) if isinstance(payload, dict) else []
    total = payload.get("total") if isinstance(payload, dict) else None
    items = []
    for row in rows if isinstance(rows, list) else []:
        external_id = row.get("id")
        title = row.get("goodsName") or row.get("productName")
        if external_id in (None, "") or not title:
            continue
        goods_code = str(row.get("goodsCode") or "")
        query = urllib.parse.urlencode({
            "id": str(external_id),
            "goodsCode": goods_code,
            "zoneNo": "",
            "title": str(title),
            "zoneName": str(row.get("zoneName") or ""),
        })
        price_terms = _beibu_price_terms(row)
        raw_price = row.get("price")
        negotiable = (
            not price_terms
            and (
                str(row.get("faceFlag") or "").upper() in {"Y", "1", "TRUE"}
                or str(raw_price or "").strip() in {"", "0", "0.00"}
            )
        )
        if price_terms:
            parts = []
            for term in price_terms[:4]:
                basis = (
                    f"{term.get('duration_days')}天"
                    if term.get("duration_days")
                    else f"{term.get('quantity')}次"
                    if term.get("quantity")
                    else "计价口径未公开"
                )
                parts.append(f"{term.get('price')}/{basis}")
            display_price = "套餐原值 " + "；".join(parts) + "（货币单位待交易所确认）"
            price_type = "public_package_raw"
        else:
            display_price = "面议" if negotiable else raw_price
            price_type = "negotiable" if negotiable else "public"
        items.append(_dataset_record(
            source,
            external_id,
            title,
            row.get("supplierName"),
            row.get("productIntroduction"),
            f"https://www.bbgdex.com:9003/newDataMall/product/detail/?{query}",
            [
                row.get("productTypeName") or row.get("productType"),
                row.get("productIndustryName"),
                row.get("marketName"),
                row.get("zoneName"),
            ],
            row.get("createTime"),
            row.get("updateTime"),
            {
                "product_code": row.get("productCode"),
                "goods_code": goods_code,
                "supplier_code": row.get("supplierCode"),
                "product_type": row.get("productTypeName") or row.get("productType"),
                "listed_status": row.get("status"),
                "listed_on_mall": row.get("upAmallFlag"),
                "charge_method": row.get("chargeMethod"),
                "price": display_price,
                "price_type": price_type,
                "price_terms": price_terms,
                "price_unit_status": "unverified_api_unit" if price_terms else None,
                "benchmark_eligible": False,
                "detail_page_id": str(external_id),
                "detail_page_verified": True,
                "exchange_contact_phone": source.get("config", {}).get("exchange_contact_phone"),
                "exchange_contact_email": source.get("config", {}).get("exchange_contact_email"),
                "total": total,
                "evidence_level": "official_listing",
            },
        ))
    return items


def _parse_jiangsu_products(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    data = payload.get("data", {}) if isinstance(payload, dict) else {}
    rows = data.get("pageData", []) if isinstance(data, dict) else []
    items = []
    for row in rows if isinstance(rows, list) else []:
        external_id = row.get("id")
        title = row.get("componentName")
        if external_id in (None, "") or not title:
            continue
        category_names = row.get("categoryNames")
        if isinstance(category_names, str):
            category_names = re.split(r"[,，;；/]+", category_names)
        elif not isinstance(category_names, list):
            category_names = []
        labels = row.get("categoryLabels")
        if isinstance(labels, str):
            labels = re.split(r"[,，;；/]+", labels)
        elif not isinstance(labels, list):
            labels = []
        items.append(_dataset_record(
            source,
            external_id,
            title,
            row.get("companyName"),
            row.get("description"),
            (
                "https://exchange.jsdataex.com/trade-home/#/project/tradingMarket/"
                f"productDetail?productId={urllib.parse.quote(str(external_id))}"
            ),
            [
                row.get("dataProductClassification"),
                row.get("categoryName"),
                row.get("keyword"),
                *category_names,
                *labels,
            ],
            row.get("createTime"),
            row.get("updateTime"),
            {
                "product_code": row.get("componentCode"),
                "merchant_id": row.get("merchantId"),
                "product_type": row.get("dataProductClassification"),
                "update_frequency": row.get("dataFrequency"),
                "service_type": row.get("serviceType"),
                "application_type": row.get("applicationType"),
                "identification_status": row.get("identificationStatus"),
                "listed_status": row.get("status"),
                "price": "面议",
                "price_type": "negotiable",
                "detail_page_id": str(external_id),
                "detail_page_verified": False,
                "detail_access": "login_required",
                "exchange_contact_phone": source.get("config", {}).get("exchange_contact_phone"),
                "exchange_contact_email": source.get("config", {}).get("exchange_contact_email"),
                "total": data.get("totalCount"),
                "evidence_level": "official_index_listing",
            },
        ))
    return items


class _CatalogSignalParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.entries: list[tuple[str, str]] = []
        self.headings: list[str] = []
        self._href: str | None = None
        self._text: list[str] = []
        self._heading_tag: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []
        elif tag in {"h1", "h2", "h3", "h4"}:
            self._heading_tag, self._text = tag, []

    def handle_data(self, data: str) -> None:
        if self._href is not None or self._heading_tag is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "a" and self._href is not None:
            self.entries.append((self._href, _clean_text(" ".join(self._text))))
            self._href, self._text = None, []
        elif self._heading_tag == tag:
            title = _clean_text(" ".join(self._text))
            if title:
                self.headings.append(title)
            self._heading_tag, self._text = None, []


def _parse_official_exchange_links(source: dict, body: bytes, final_url: str) -> list[dict]:
    parser = _CatalogSignalParser()
    parser.feed(_decode_html(body))
    config = source.get("config", {})
    keywords = [str(term) for term in config.get("keywords", [])]
    candidates = [(href, title) for href, title in parser.entries]
    candidates.extend(("", title) for title in parser.headings)
    items, seen = [], set()
    for href, title in candidates:
        if len(title) < 5 or not any(term.casefold() in title.casefold() for term in keywords):
            continue
        url = urllib.parse.urljoin(final_url, href) if href else final_url
        dedupe_key = f"{title}|{url}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        external_id = hashlib.sha256(dedupe_key.encode("utf-8")).hexdigest()[:24]
        items.append(_dataset_record(
            source, external_id, title, config.get("publisher", source["name"]),
            "官方公开页面中的数据交易业务或产品信号；具体价格、口径和在售状态需进入原文核验。",
            url, ["官方业务信号"], None, None,
            {"catalog_scope": True, "evidence_level": "official_public_signal", "date_confidence": "unknown"},
        ))
    return items


def _parse_rendered_product_card(source: dict, raw_text: str, url: str) -> dict | None:
    lines = [_clean_text(line) for line in str(raw_text or "").splitlines() if _clean_text(line)]
    if not lines:
        return None
    title = lines[0]
    description = lines[1] if len(lines) > 1 and "：" not in lines[1] else ""
    provider = ""
    delivery = ""
    contact: dict[str, str] = {}
    tags: list[str] = []
    for line in lines[1:]:
        if line.startswith("供应商："):
            provider = line.split("：", 1)[1].strip()
        elif line.startswith("交付方式："):
            delivery = line.split("：", 1)[1].strip()
        elif line.startswith(("联系人：", "联系人员：")):
            contact["contact_name"] = line.split("：", 1)[1].strip()
        elif line.startswith(("联系电话：", "联系方式：", "电话：")):
            contact["contact_phone"] = line.split("：", 1)[1].strip()
        elif line.startswith(("联系邮箱：", "邮箱：")):
            contact["contact_email"] = line.split("：", 1)[1].strip()
        elif line.startswith("数据要素×："):
            tags.extend(re.split(r"[,，;；]+", line.split("：", 1)[1]))
    external_id = hashlib.sha256(f"{title}|{provider}".encode("utf-8")).hexdigest()[:24]
    if contact.get("contact_name") and (
        contact.get("contact_phone") or contact.get("contact_email")
    ):
        contact["contact_role"] = "seller"
    return _dataset_record(
        source, external_id, title, provider, description, url,
        [*tags, delivery, lines[-1] if lines else ""], None, None,
        {
            "delivery_method": delivery, **contact,
            "evidence_level": "official_rendered_listing",
            "date_confidence": "unknown",
        },
    )


def _parse_hubei_rendered_product_link(
    source: dict, raw_text: str, href: str,
) -> dict | None:
    """Normalize one public Hubei market card and its official detail route."""
    match = re.fullmatch(r"/product/detail/([a-zA-Z0-9-]+)", str(href or "").strip())
    if not match:
        return None
    lines = [
        _clean_text(line, 1000)
        for line in re.split(r"[\r\n]+", str(raw_text or ""))
        if _clean_text(line, 1000)
    ]
    if not lines:
        return None
    badge_terms = {"安全可信", "合规高效", "可交易", "合规认证"}
    content = [line for line in lines if line not in badge_terms]
    title = next((
        line for line in content
        if not line.startswith(("交付方式：", "应用场景：", "登记场所：", "￥"))
        and line not in {"面议", "互联互通"}
    ), "")
    if not title:
        return None
    price = next((
        line for line in reversed(content)
        if line == "面议" or "元/起" in line or line.startswith("￥")
    ), "")
    provider = ""
    if price in content:
        price_index = content.index(price)
        if price_index > 0:
            provider = content[price_index - 1]
    if not provider:
        candidates = [
            line for line in content
            if line != title
            and not line.startswith(("交付方式：", "应用场景：", "登记场所：", "￥"))
            and line not in {"面议", "互联互通"}
        ]
        provider = candidates[-1] if candidates else ""
    delivery = next((
        line.partition("：")[2] for line in content if line.startswith("交付方式：")
    ), "")
    scene = next((
        line.partition("：")[2] for line in content if line.startswith("应用场景：")
    ), "")
    registration_place = next((
        line.partition("：")[2] for line in content if line.startswith("登记场所：")
    ), "")
    tags = [
        *[line for line in lines if line in badge_terms or line == "互联互通"],
        *re.split(r"[,，、]+", scene),
    ]
    external_id = match.group(1)
    description = "；".join(
        line for line in content
        if line.startswith(("交付方式：", "应用场景：", "登记场所："))
    )
    return _dataset_record(
        source,
        external_id,
        title,
        provider,
        description,
        f"https://dex.hubei-data.com/product/detail/{external_id}",
        tags,
        None,
        None,
        {
            "price": price or "未公开",
            "price_type": "negotiable" if price == "面议" else "public_listing",
            "delivery_method": delivery,
            "application_scene": scene,
            "registration_place": registration_place,
            "compliance_certified": "合规认证" in lines,
            "safe_trusted_claimed": "安全可信" in lines,
            "compliance_efficient_claimed": "合规高效" in lines,
            "listed_status": "可交易" if "可交易" in lines else "",
            "detail_page_id": external_id,
            "detail_page_verified": True,
            "evidence_level": "official_rendered_listing",
        },
    )


def _parse_snsldata_vue_product(source: dict, row: dict) -> dict | None:
    """Normalize one product exposed by Shaanxi's public Vue catalog."""
    external_id = str(row.get("productId") or row.get("id") or "").strip()
    title = _clean_text(row.get("productNickName") or row.get("productName"))
    if not external_id or not title:
        return None

    is_presale = str(row.get("isPreProduct") or "").strip().casefold() in {
        "1", "true", "yes",
    }
    if is_presale:
        detail_id = urllib.parse.quote(str(row.get("id") or external_id))
        presale_id = urllib.parse.quote(str(row.get("preProductId") or external_id))
        detail_url = (
            "https://www.snsldata.com/product/presellDetail"
            f"?id={detail_id}&preProductId={presale_id}"
        )
    else:
        detail_url = (
            "https://www.snsldata.com/product/detail?id="
            f"{urllib.parse.quote(external_id)}"
        )

    scenes = row.get("sceneTypes") or []
    if isinstance(scenes, str):
        scenes = [value.strip() for value in scenes.split(",") if value.strip()]
    elif isinstance(scenes, list):
        scenes = [
            (
                value.get("sceneName")
                or value.get("name")
                or value.get("label")
                or value.get("value")
                if isinstance(value, dict)
                else value
            )
            for value in scenes
        ]
    else:
        scenes = []

    packages = [
        package for package in (row.get("dealPackages") or [])
        if isinstance(package, dict)
    ]
    tags = [
        row.get("classificationName"),
        row.get("productCategoryName"),
        row.get("productTypeName"),
        row.get("deliveryTypeName"),
        *scenes,
        "预售" if is_presale else "挂牌",
    ]
    return _dataset_record(
        source,
        external_id,
        title,
        row.get("tradingOrganizationName"),
        row.get("productDescription"),
        detail_url,
        tags,
        row.get("publishTime") or row.get("createTime"),
        row.get("updateTime") or row.get("publishTime"),
        {
            "classification_name": row.get("classificationName"),
            "product_category": (
                row.get("productCategoryName") or row.get("productCategory")
            ),
            "product_type": row.get("productTypeName") or row.get("productType"),
            "delivery_type": row.get("deliveryTypeName") or row.get("deliveryType"),
            "application_scenes": scenes,
            "price_terms": packages,
            "evaluation_score": row.get("evaluationScore"),
            "free_use_count": row.get("freeUseCount"),
            "trading_organization_id": row.get("tradingOrganizationId"),
            "product_classification": row.get("productClassification"),
            "is_presale": is_presale,
            "pre_product_id": row.get("preProductId"),
            "detail_page_id": external_id,
            "detail_page_verified": True,
            "detail_verification_method": "official_vue_detail_route",
            "evidence_level": "official_structured_listing",
        },
    )


def _parse_hubei_vue_product(
    source: dict, row: dict, options: dict | None = None,
) -> dict | None:
    """Normalize one structured row exposed by Hubei's public catalog frontend."""
    external_id = str(row.get("productId") or "").strip()
    title = _clean_text(row.get("productName"))
    if not external_id or not title:
        return None

    options = options or {}
    scene_labels = {
        str(item.get("id")): _clean_text(item.get("label"), 120)
        for item in (options.get("scene") or [])
        if isinstance(item, dict) and item.get("id") is not None
    }
    scene_ids = [
        value.strip()
        for value in str(row.get("sceneTypes") or "").split(",")
        if value.strip()
    ]
    scenes = [scene_labels.get(value, value) for value in scene_ids]
    delivery_map = {
        0: "API接口",
        1: "下载地址",
        2: "线下交付",
    }
    delivery = delivery_map.get(row.get("deliveryType"), str(row.get("deliveryType") or ""))

    packages = [
        package for package in (row.get("dealPackages") or [])
        if isinstance(package, dict)
    ]
    public_packages = [
        package for package in packages
        if package.get("price") not in (None, "")
    ]
    negotiable = any(
        "面议" in _clean_text(package.get("name"), 120)
        for package in packages
    ) or (bool(packages) and not public_packages)
    if public_packages:
        price_parts = []
        for package in public_packages:
            name = _clean_text(package.get("name"), 120) or "套餐"
            price_parts.append(f"{name}：{package.get('price')}（计价单位待交易所确认）")
        price = "；".join(price_parts)
        price_type = "public_package_raw"
    elif negotiable:
        price = "面议"
        price_type = "negotiable"
    else:
        price = "未公开"
        price_type = "not_disclosed"

    merchant_tags = []
    for tag in row.get("dtpProductMerchantTagEntity") or []:
        if isinstance(tag, dict):
            value = tag.get("tagName") or tag.get("name") or tag.get("label")
        else:
            value = tag
        if value:
            merchant_tags.append(value)
    sell_status = row.get("productSellStatus")
    status_map = {1: "未确认可交易", 2: "可交易", 3: "预售"}
    listed_status = status_map.get(
        sell_status,
        str(sell_status or ""),
    )
    strict_listing = sell_status == 2
    tags = [
        row.get("productCategoryName"),
        row.get("productTypeName"),
        *scenes,
        *merchant_tags,
        listed_status,
    ]
    return _dataset_record(
        source,
        external_id,
        title,
        row.get("tradingOrganizationName"),
        row.get("productDescription"),
        f"https://dex.hubei-data.com/product/detail/{external_id}",
        tags,
        row.get("createTime"),
        row.get("updateTime"),
        {
            "product_no": row.get("productNo"),
            "price": price,
            "price_type": price_type,
            "price_terms": packages,
            "price_unit_status": "unverified_api_unit" if public_packages else None,
            "benchmark_eligible": False,
            "benchmark_note": "未提供可验证的每例/每条计价单位，不作为单例市场价直接换算。",
            "delivery_method": delivery,
            "application_scenes": scenes,
            "registration_place": row.get("platforms"),
            "listed_status": listed_status,
            "product_status": row.get("productStatus"),
            "product_show_type": row.get("productShowType"),
            "order_count": row.get("orderCount"),
            "trading_organization_id": row.get("tradingOrganizationId"),
            "detail_page_id": external_id,
            "detail_page_verified": strict_listing,
            "detail_verification_method": "official_active_index_product_route",
            "evidence_level": (
                "official_structured_listing"
                if strict_listing
                else "official_index_listing"
            ),
        },
    )


class _ProcurementListParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.entries: list[tuple[str, str, str]] = []
        self._li_depth = 0
        self._li_text: list[str] = []
        self._href = ""
        self._anchor_text: list[str] = []
        self._title = ""
        self._in_anchor = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "li":
            self._li_depth += 1
            if self._li_depth == 1:
                self._li_text, self._anchor_text = [], []
                self._href, self._title = "", ""
        elif tag == "a" and self._li_depth:
            href = dict(attrs).get("href") or ""
            if "/cggg/" in href or href.endswith((".htm", ".html")):
                self._href, self._anchor_text, self._in_anchor = href, [], True

    def handle_data(self, data: str) -> None:
        if self._li_depth:
            self._li_text.append(data)
            if self._in_anchor:
                self._anchor_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "a" and self._in_anchor:
            self._title, self._in_anchor = _clean_text(" ".join(self._anchor_text)), False
        elif tag == "li" and self._li_depth:
            self._li_depth -= 1
            if self._li_depth == 0 and self._href:
                self.entries.append((self._href, self._title, _clean_text(" ".join(self._li_text))))


def _parse_ccgp_procurement(source: dict, body: bytes, final_url: str) -> list[dict]:
    parser = _ProcurementListParser()
    parser.feed(_decode_html(body))
    config = source.get("config", {})
    medical_terms = config.get("medical_terms", ["医院", "医疗", "医学", "卫生", "疾控", "健康", "药品", "医用"])
    target_terms = config.get("target_terms", ["数据", "信息", "系统", "平台", "软件", "人工智能", "影像", "云", "运维", "科研"])
    items, seen = [], set()
    for href, title, context in parser.entries:
        url = urllib.parse.urljoin(final_url, href)
        if not title or url in seen:
            continue
        text = f"{title} {context}"
        medical_matches = [term for term in medical_terms if term.casefold() in text.casefold()]
        target_matches = [term for term in target_terms if term.casefold() in text.casefold()]
        if not medical_matches or not target_matches:
            continue
        seen.add(url)
        published = re.search(r"发布时间[：:]?\s*(\d{4}-\d{1,2}-\d{1,2}(?:\s+\d{1,2}:\d{2})?)", context)
        region = re.search(r"地域[：:]?\s*([^\s]+)", context)
        buyer = re.search(r"采购人[：:]?\s*(.+?)(?=\s+(?:发布时间|地域)[：:]|$)", context)
        external_id = re.sub(r"\W+", "", url.rsplit("/", 1)[-1].split(".", 1)[0]) or url
        items.append({
            "record_type": "procurement", "external_id": external_id, "title": title,
            "summary": context, "url": url,
            "publisher": buyer.group(1).strip() if buyer else "中国政府采购网",
            "region": region.group(1).strip() if region else "CN", "language": "zh-CN",
            "topic": "医疗采购需求", "tags": list(dict.fromkeys([*medical_matches, *target_matches, "政府采购"])),
            "published_at": _normal_date(published.group(1), "Asia/Shanghai") if published else None,
            "source_updated_at": _normal_date(published.group(1), "Asia/Shanghai") if published else None,
            "relevance_score": min(100.0, 45 + len(medical_matches) * 8 + len(target_matches) * 7),
            "metadata": {"buyer": buyer.group(1).strip() if buyer else "", "notice_type": config.get("notice_type", "采购公告"),
                         "evidence_level": "official_listing", "date_confidence": "authoritative" if published else "unknown",
                         "source_authority": "财政部中国政府采购网"},
        })
    return items


def enrich_procurement_record(record: dict, body: bytes) -> dict:
    text = _clean_text(_decode_html(body), 80_000)
    metadata = dict(record.get("metadata") or {})
    patterns = {
        "project_id": [r"项目编号[：:]\s*([^\s，,；;]+)"],
        "budget_raw": [r"预算金额[^：:]{0,20}[：:]\s*([^\s，,；;。]+(?:万元|元)?)", r"最高限价[^：:]{0,20}[：:]\s*([^\s，,；;。]+(?:万元|元)?)"],
        "deadline_raw": [r"(?:提交|递交)(?:投标|响应)文件[^。]{0,80}?于?\s*(\d{4}年\d{1,2}月\d{1,2}日\s*\d{1,2}[时:]\d{2}分?)", r"(?:投标|响应)截止时间[：:]\s*([^。；;]+)"],
        "contact_name": [r"项目联系人[：:]\s*([^\s，,；;]+)"],
        "contact_phone": [r"项目联系电话[：:]\s*([0-9+()\-\s]{7,25})", r"联系方式[：:]\s*([0-9+()\-\s]{7,25})"],
    }
    for field, candidates in patterns.items():
        for pattern in candidates:
            match = re.search(pattern, text)
            if match:
                metadata[field] = _clean_text(match.group(1), 200)
                break
    raw_budget = str(metadata.get("budget_raw") or "")
    amount = re.search(r"([0-9][0-9,]*(?:\.\d+)?)", raw_budget)
    if amount:
        value = float(amount.group(1).replace(",", ""))
        metadata["budget_amount"] = value * 10_000 if "万" in raw_budget else value
        metadata["budget_currency"] = "CNY"
    metadata.update({"evidence_level": "official_detail", "detail_verified": True})
    record["metadata"], record["summary"] = metadata, text[:3000]
    return record


def _parse_rss(source: dict, body: bytes) -> list[dict]:
    root = ET.fromstring(body)
    config = source.get("config", {})
    items = []
    nodes = root.findall(".//item")
    if not nodes:
        nodes = root.findall(".//{http://www.w3.org/2005/Atom}entry")
    for node in nodes:
        title = _xml_text(node, ["title", "{http://www.w3.org/2005/Atom}title"])
        url = _xml_text(node, ["link"])
        if not url:
            atom_link = node.find("{http://www.w3.org/2005/Atom}link")
            if atom_link is not None:
                url = atom_link.attrib.get("href", "")
        guid = _xml_text(node, ["guid", "id", "{http://www.w3.org/2005/Atom}id"])
        description = _xml_text(node, ["description", "summary", "{http://www.w3.org/2005/Atom}summary"])
        published = _xml_text(node, ["pubDate", "published", "updated", "{http://www.w3.org/2005/Atom}published", "{http://www.w3.org/2005/Atom}updated"])
        source_name = _xml_text(node, ["source", "author", "{http://www.w3.org/2005/Atom}author"])
        if not title or not url:
            continue
        tags, score = _match_keywords(title + " " + description, config.get("keywords", []))
        items.append({
            "record_type": "news",
            "external_id": guid or url,
            "title": title,
            "summary": description,
            "url": url,
            "publisher": source_name or source["name"],
            "region": source.get("region", "GLOBAL"),
            "language": config.get("language", ""),
            "topic": config.get("topic", "产业资讯"),
            "tags": tags,
            "published_at": _normal_date(published),
            "source_updated_at": _normal_date(published),
            "relevance_score": score,
            "metadata": {},
        })
    return items


def _xml_text(node: ET.Element, names: list[str]) -> str:
    for name in names:
        child = node.find(name)
        if child is not None:
            value = "".join(child.itertext()).strip()
            if value:
                return _clean_text(value)
    return ""


def _parse_gdelt(source: dict, body: bytes) -> list[dict]:
    payload = _json(body)
    rows = payload.get("articles", []) if isinstance(payload, dict) else []
    config = source.get("config", {})
    items = []
    for row in rows:
        title = _clean_text(row.get("title"))
        url = str(row.get("url") or "")
        if not title or not url:
            continue
        tags, score = _match_keywords(title, config.get("keywords", []))
        items.append({
            "record_type": "news",
            "external_id": url,
            "title": title,
            "summary": "",
            "url": url,
            "publisher": row.get("domain") or "GDELT",
            "region": row.get("sourcecountry") or source.get("region", "GLOBAL"),
            "language": row.get("language") or config.get("language", "multi"),
            "topic": config.get("topic", "全球产业资讯"),
            "tags": tags,
            "published_at": _normal_date(row.get("seendate")),
            "source_updated_at": _normal_date(row.get("seendate")),
            "relevance_score": score,
            "metadata": {"social_image": row.get("socialimage"), "source_country": row.get("sourcecountry")},
        })
    return items


class _LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, _clean_text(" ".join(self._text))))
            self._href = None
            self._text = []


def _parse_html_links(source: dict, body: bytes, final_url: str) -> list[dict]:
    text = _decode_html(body)
    parser = _LinkParser()
    parser.feed(text)
    config = source.get("config", {})
    keywords = config.get("keywords", [])
    min_length = int(config.get("min_title_length", 8))
    seen: set[str] = set()
    items = []
    for href, title in parser.links:
        if len(title) < min_length or href.startswith(("javascript:", "#")):
            continue
        url = urllib.parse.urljoin(final_url, href)
        if url in seen:
            continue
        tags, score = _match_keywords(title, keywords)
        if keywords and not tags:
            continue
        seen.add(url)
        published_at = _infer_html_link_date(url, title, config)
        items.append({
            "record_type": "news",
            "external_id": url,
            "title": title,
            "summary": "",
            "url": url,
            "publisher": config.get("publisher") or source["name"],
            "region": source.get("region", "GLOBAL"),
            "language": config.get("language", ""),
            "topic": config.get("topic", "产业资讯"),
            "tags": tags,
            "published_at": published_at,
            "source_updated_at": None,
            "relevance_score": score,
            "metadata": {
                "date_confidence": "inferred_from_official_url" if published_at else "unknown",
            },
        })
    return items[:100]


def _infer_html_link_date(url: str, title: str, config: dict) -> str | None:
    """Infer a publication date only from an explicitly configured official URL."""
    if not config.get("date_from_url"):
        return None
    matches = re.findall(r"(?<!\d)(20\d{2})[/-]?(\d{2})[/-]?(\d{2})", url)
    for year, month, day in reversed(matches):
        try:
            return datetime(int(year), int(month), int(day), tzinfo=ZoneInfo("Asia/Shanghai")).isoformat()
        except ValueError:
            continue
    return None


def _decode_html(body: bytes) -> str:
    head = body[:2048].decode("ascii", errors="ignore")
    match = re.search(r"charset\s*=\s*['\"]?([A-Za-z0-9_-]+)", head, re.I)
    encodings = [match.group(1)] if match else []
    encodings.extend(["utf-8", "gb18030"])
    for encoding in encodings:
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", errors="replace")


def _match_keywords(text: str, keywords: list[str]) -> tuple[list[str], float]:
    lowered = text.casefold()
    matched = [keyword for keyword in keywords if keyword.casefold() in lowered]
    score = min(100.0, 20.0 + len(matched) * 15.0) if matched else 10.0
    return matched, score
