"""Small browser smoke test for the unified intelligence workspace."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from playwright.async_api import async_playwright  # noqa: E402


async def main() -> None:
    base_url = os.environ.get("PLATFORM_BASE_URL", "http://127.0.0.1:8081").rstrip("/")
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    errors: list[str] = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
        page.on("console", lambda message: errors.append(f"console: {message.text}") if message.type == "error" else None)
        response = await page.goto(f"{base_url}/intelligence", wait_until="networkidle")
        await page.get_by_role("button", name="全国找数据").first.click()
        await page.wait_for_selector(".search-panel")
        intelligence_metrics = await page.evaluate(
            """() => ({
                width: document.documentElement.scrollWidth,
                viewport: document.documentElement.clientWidth,
                searchTitle: document.querySelector('.search-panel-heading strong')?.textContent,
                quickQueries: document.querySelectorAll('.query-chips button').length
            })"""
        )
        await page.locator("#exchange-query").fill("肝")
        await page.locator("#exchange-high-quality").uncheck()
        await page.locator("#exchange-force-refresh").uncheck()
        await page.get_by_role("button", name="实时检索").click()
        await page.wait_for_function(
            """() => {
                const button = document.querySelector('#exchange-search-button');
                const result = document.querySelector('#exchange-search-result');
                return button && !button.disabled && button.textContent.includes('实时检索')
                    && result && !result.querySelector('.loading-panel');
            }""",
            timeout=60000,
        )
        search_metrics = await page.evaluate(
            """() => ({
                completed: !document.querySelector('#exchange-search-result .loading-panel'),
                resultCards: document.querySelectorAll('#exchange-search-result .record').length,
                explicitNoResult: document.querySelector('#exchange-search-result')?.textContent
                    .includes('不能证明全国不存在') || false,
                failedClearly: Boolean(document.querySelector(
                    '#exchange-search-result .alert.critical'
                )),
                verifiedBadges: [...document.querySelectorAll('#exchange-search-result .badge')]
                    .filter(node => node.textContent.includes('单产品详情页')).length,
                sourceLinks: [...document.querySelectorAll('#exchange-search-result a')]
                    .filter(node => node.textContent.includes('单产品详情页')).length,
                contactBlocks: document.querySelectorAll('#exchange-search-result .contact-card').length,
                nonSellerLabels: [...document.querySelectorAll('#exchange-search-result .contact-card')]
                    .filter(node => node.textContent.includes('非卖家直线')).length,
                contactEvidenceLinks: [...document.querySelectorAll('#exchange-search-result .contact-card a')]
                    .filter(node => node.textContent.includes('联系方式证据')).length,
                verifiedContactDates: [...document.querySelectorAll('#exchange-search-result .contact-proof')]
                    .filter(node => node.textContent.includes('核验')).length,
                strictPolicyVisible: document.querySelector('#exchange-search-result')?.textContent.includes('详情页级严格口径')
            })"""
        )
        await page.screenshot(path=str(output / "intelligence-v2.png"), full_page=True)
        await page.get_by_role("button", name="数据运营").first.click()
        await page.wait_for_selector("#sources tr")
        operations_metrics = await page.evaluate(
            """() => ({
                sourceRows: document.querySelectorAll('#sources tr').length,
                structuredModeLabels: document.querySelectorAll('#sources .source-mode').length,
                portalOnlyLabels: [...document.querySelectorAll('#sources .source-mode')]
                    .filter(node => node.textContent.includes('仅监测')).length
            })"""
        )
        await page.get_by_role("button", name="价格决策").first.click()
        await page.wait_for_selector("#price-frame")
        frame = page.frame_locator("#price-frame")
        await frame.locator(".pricing-steps").wait_for()
        pricing_steps = await frame.locator(".pricing-steps > div").count()
        await page.screenshot(path=str(output / "pricing-v2.png"), full_page=True)
        await browser.close()
    print(json.dumps({
        "http_status": response.status if response else None,
        "intelligence": intelligence_metrics,
        "verified_search": search_metrics,
        "operations": operations_metrics,
        "pricing_steps": pricing_steps,
        "errors": errors,
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
