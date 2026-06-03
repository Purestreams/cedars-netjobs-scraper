"""Debug: dump a job detail page."""
import asyncio, json
from pathlib import Path
from playwright.async_api import async_playwright

COOKIES_FILE = Path(__file__).parent / "cookies.json"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context()
        if COOKIES_FILE.exists():
            await context.add_cookies(json.loads(COOKIES_FILE.read_text(encoding="utf-8")))
        page = await context.new_page()
        url = "https://web2.cedars.hku.hk/jobs/job_detail.php?job_id=G2503163"
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        html = await page.content()
        Path("debug_detail.html").write_text(html, encoding="utf-8")
        print(f"Saved {len(html)} chars to debug_detail.html")
        await browser.close()

asyncio.run(main())
