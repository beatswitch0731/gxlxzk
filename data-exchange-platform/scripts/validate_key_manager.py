"""Browser smoke test for the masked DeepSeek key list."""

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

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(channel="msedge", headless=True)
        page = await browser.new_page(viewport={"width": 1180, "height": 900})
        page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
        page.on(
            "console",
            lambda message: errors.append(f"console: {message.text}")
            if message.type == "error" else None,
        )
        response = await page.goto(f"{base_url}/agent", wait_until="networkidle")
        await page.locator("#settings-btn").click()
        await page.wait_for_selector("#api-key-list .api-key-item")

        before = await page.evaluate(
            """() => ({
                itemCount: document.querySelectorAll('#api-key-list .api-key-item').length,
                activeCount: document.querySelectorAll('#api-key-list .api-key-item.active').length,
                countLabel: document.querySelector('#api-key-count')?.textContent,
                maskedOnly: [...document.querySelectorAll('.api-key-title strong')]
                    .every(node => node.textContent.startsWith('sk-') && node.textContent.includes('•')),
                fullSecretVisible: document.body.textContent.includes('sk-ui-'),
                horizontalOverflow: document.documentElement.scrollWidth >
                    document.documentElement.clientWidth
            })"""
        )

        activate = page.locator('[data-key-action="activate"]').first
        if await activate.count():
            target_id = await activate.get_attribute("data-key-id")
            await activate.click()
            await page.wait_for_function(
                """targetId => document.querySelector(
                    `.api-key-item[data-key-id="${targetId}"]`
                )?.classList.contains('active')""",
                arg=target_id,
            )

        after = await page.evaluate(
            """() => ({
                activeCount: document.querySelectorAll('#api-key-list .api-key-item.active').length,
                message: document.querySelector('#settings-message')?.textContent
            })"""
        )
        await page.screenshot(path=str(output / "agent-key-list.png"), full_page=True)
        await browser.close()

    print(json.dumps({
        "http_status": response.status if response else None,
        "before": before,
        "after": after,
        "errors": errors,
    }, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
