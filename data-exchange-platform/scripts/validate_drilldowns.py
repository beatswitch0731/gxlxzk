"""Browser regression for dashboard drill-downs and opportunity rankings."""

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
    output = ROOT / "output" / "playwright"
    output.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    report: dict = {}

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1440, "height": 1000})
        page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
        page.on(
            "console",
            lambda message: errors.append(f"console: {message.text}")
            if message.type == "error" else None,
        )

        response = await page.goto(f"{base_url}/intelligence", wait_until="networkidle")
        await page.wait_for_selector("#metrics button.metric")
        report["overview"] = await page.evaluate(
            """() => ({
                httpStatus: document.readyState === 'complete',
                metricButtons: document.querySelectorAll('#metrics button.metric').length,
                networkClickable: document.querySelector('.realtime-panel')?.getAttribute('role'),
                horizontalOverflow: document.documentElement.scrollWidth >
                    document.documentElement.clientWidth
            })"""
        )

        await page.locator("#metrics button.metric").first.click()
        await page.wait_for_selector("#detail-dialog[open] .detail-item")
        report["catalog_drilldown"] = await page.evaluate(
            """() => ({
                rows: document.querySelectorAll('#detail-dialog .detail-item').length,
                directLinks: document.querySelectorAll('#detail-dialog .detail-item a[href^="http"]').length,
                quarantinedMetric: document.querySelector('#detail-dialog-toolbar')?.textContent.includes('隔离'),
                pager: document.querySelector('#detail-dialog-pager')?.textContent.trim()
            })"""
        )
        await page.locator("#detail-dialog .dialog-head button").click()

        await page.locator(".realtime-panel").click()
        await page.wait_for_selector("#detail-dialog[open] .exchange-item")
        await page.evaluate(
            """() => {
                const source=lastExchangeSources[0];
                exchangeTestResults[source.source_id]={
                    status:'failed', error:'HTTP 404 Not Found',
                    attempts:[{attempt:1},{attempt:2},{attempt:3}],
                    tested_at:new Date().toISOString()
                };
                renderExchangeStatus();
            }"""
        )
        report["exchange_status"] = await page.evaluate(
            """() => ({
                exchanges: document.querySelectorAll('#detail-dialog .exchange-item').length,
                links: document.querySelectorAll('#detail-dialog .exchange-item a[href^="http"]').length,
                retryButtons: [...document.querySelectorAll('#detail-dialog .exchange-item button')]
                    .filter(button => button.textContent.includes('自动重连')).length,
                remediationPanels: document.querySelectorAll(
                    '#detail-dialog .exchange-test-result'
                ).length,
                remediationActions: document.querySelector(
                    '#detail-dialog .exchange-test-result'
                )?.textContent.includes('查看错误与配置'),
                liveBadges: document.querySelectorAll('#detail-dialog .exchange-item .badge.fresh').length,
                qingdaoEntry: [...document.querySelectorAll('#detail-dialog .exchange-item')]
                    .some(row => row.textContent.includes('青岛市公共数据运营平台'))
            })"""
        )
        await page.locator("#detail-dialog .dialog-head button").click()

        await page.locator("#nav-discovery").click()
        await page.locator("#tab-catalog").click()
        await page.wait_for_selector("#catalog-records .catalog-record")
        initial_catalog_rows = await page.locator("#catalog-records .catalog-record").count()
        await page.evaluate("() => loadMoreCatalog()")
        await page.wait_for_function(
            "(count) => document.querySelectorAll('#catalog-records .catalog-record').length > count",
            arg=initial_catalog_rows,
        )
        report["catalog_continuous"] = await page.evaluate(
            """() => ({
                rows: document.querySelectorAll('#catalog-records .catalog-record').length,
                progress: document.querySelector('#catalog-loaded-count')?.textContent,
                hasSentinel: Boolean(document.querySelector('#catalog-scroll-sentinel')),
                visibleQuarantined: document.querySelectorAll(
                    '#catalog-records .catalog-record.quarantined'
                ).length,
                visibleUnknown: [...document.querySelectorAll('#catalog-records .catalog-record')]
                    .filter(row => /unknown|产品_\\d+/.test(row.textContent)).length,
                totals: document.querySelector('.catalog-toolbar .record-meta')?.textContent
            })"""
        )
        await page.locator(".catalog-toolbar input[type=checkbox]").check()
        await page.wait_for_selector("#catalog-records .catalog-record.quarantined")
        report["catalog_audit"] = await page.evaluate(
            """() => ({
                quarantined: document.querySelectorAll(
                    '#catalog-records .catalog-record.quarantined'
                ).length,
                invalidDirectLinks: document.querySelectorAll(
                    '#catalog-records .catalog-record.quarantined a.record-title'
                ).length,
                hasReasons: [...document.querySelectorAll(
                    '#catalog-records .catalog-record.quarantined'
                )].some(row => row.textContent.includes('已隔离'))
            })"""
        )

        await page.locator("#nav-industry").click()
        await page.wait_for_selector("#intel-stream-window .intel-news-item")
        stream = page.locator("#intel-stream-window")
        await stream.scroll_into_view_if_needed()
        await page.mouse.move(1420, 20)
        auto_state = await stream.evaluate(
            """node => ({
                reduced: matchMedia('(prefers-reduced-motion: reduce)').matches,
                hovered: node.matches(':hover'),
                focused: node.matches(':focus-within'),
                paused: node.classList.contains('is-paused')
            })"""
        )
        auto_before = await stream.evaluate("(node) => node.scrollTop")
        await page.wait_for_timeout(1600)
        auto_after = await stream.evaluate("(node) => node.scrollTop")
        box = await stream.bounding_box()
        before_scroll = await stream.evaluate("(node) => node.scrollTop")
        if box:
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await page.mouse.wheel(0, 560)
        await page.wait_for_timeout(300)
        report["industry_scroll"] = await stream.evaluate(
            """(node, before) => ({
                before,
                after: node.scrollTop,
                scrollable: node.scrollHeight > node.clientHeight,
                overflowY: getComputedStyle(node).overflowY,
                liveRefreshButton: [...document.querySelectorAll(
                    '.intel-stream-state button'
                )].some(button => button.textContent.includes('实时抓取资讯')),
                manualButtons: [...document.querySelectorAll(
                    '.intel-stream-state button'
                )].filter(button => /上一组|下一组/.test(button.textContent)).length,
                reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
                hovered: node.matches(':hover')
            })""",
            before_scroll,
        )
        report["industry_scroll"]["autoBefore"] = auto_before
        report["industry_scroll"]["autoAfter"] = auto_after
        report["industry_scroll"]["autoState"] = auto_state

        await page.locator("#nav-business").click()
        await page.wait_for_selector(".opportunity-search .rank-tabs button")
        await page.locator("#content table tbody tr").first.wait_for(state="visible")
        initial_rows = await page.locator("#opportunity-rows tr").count()
        await page.evaluate("() => loadMoreOpportunities()")
        if initial_rows < 200:
            await page.wait_for_function(
                "(count) => document.querySelectorAll('#opportunity-rows tr').length > count",
                arg=initial_rows,
            )
        report["opportunity_rankings"] = await page.evaluate(
            """() => ({
                dimensions: document.querySelectorAll('.rank-tabs button').length,
                rows: document.querySelectorAll('#opportunity-rows tr').length,
                loadedState: document.querySelector('#opportunity-loaded-count')?.textContent,
                canReachPoolEnd: Boolean(document.querySelector('#opportunity-scroll-sentinel')),
                semanticInput: Boolean(document.querySelector('#opportunity-query')),
                noiseRows: [...document.querySelectorAll('#opportunity-rows tr')]
                    .filter(row => /防水工程|保洁服务|物业服务|食堂|屋面工程/.test(row.textContent)).length
            })"""
        )
        await page.locator("#opportunity-include-raw").check()
        await page.wait_for_function(
            "() => document.querySelector('.opportunity-search p.muted')?.textContent.includes('当前包含')"
        )
        report["opportunity_raw_audit"] = await page.evaluate(
            """() => ({
                enabled: document.querySelector('#opportunity-include-raw')?.checked,
                loadedState: document.querySelector('#opportunity-loaded-count')?.textContent,
                explanation: document.querySelector('.opportunity-search p.muted')?.textContent
            })"""
        )
        await page.screenshot(
            path=str(output / "drilldown-opportunity-rankings.png"),
            full_page=False,
        )

        await page.goto(f"{base_url}/price-intelligence?embedded=1", wait_until="networkidle")
        await page.wait_for_selector("#metrics button.metric")
        await page.locator("#metrics button.metric").first.click()
        await page.wait_for_selector("#evidence-dialog[open] tbody tr")
        report["price_evidence"] = await page.evaluate(
            """() => ({
                metricButtons: document.querySelectorAll('#metrics button.metric').length,
                pageRows: document.querySelectorAll('#evidence-dialog tbody tr').length,
                detailLinks: document.querySelectorAll(
                    '#evidence-dialog a.source-proof[href^="http"]'
                ).length,
                pendingLinks: document.querySelectorAll(
                    '#evidence-dialog .source-proof.pending'
                ).length,
                pager: document.querySelector('#evidence-dialog-footer')?.textContent.trim()
            })"""
        )
        await page.locator("#evidence-dialog .record-button").first.click()
        await page.wait_for_selector("#evidence-dialog .evidence-detail-grid")
        report["price_record"] = await page.evaluate(
            """() => ({
                fields: document.querySelectorAll('.evidence-detail-grid > div').length,
                hasSourceProof: Boolean(document.querySelector(
                    '#evidence-dialog .source-proof'
                ))
            })"""
        )
        await page.screenshot(
            path=str(output / "drilldown-price-evidence.png"),
            full_page=False,
        )
        await browser.close()

    report["http_status"] = response.status if response else None
    report["errors"] = errors
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
