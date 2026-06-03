"""Debug script: dump the HTML of a search results page to understand its structure."""
import asyncio
from pathlib import Path
import json
from playwright.async_api import async_playwright

COOKIES_FILE = Path(__file__).parent / "cookies.json"

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        
        # Load cookies
        if COOKIES_FILE.exists():
            cookies = json.loads(COOKIES_FILE.read_text(encoding="utf-8"))
            await context.add_cookies(cookies)
            print(f"Loaded {len(cookies)} cookies")
        
        page = await context.new_page()
        
        # Go to search results page 1 (the one the user originally shared)
        url = "https://web2.cedars.hku.hk/jobs/search.php?job_type=Internship&page=1"
        print(f"Navigating to {url}")
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)
        
        # Save full HTML
        html = await page.content()
        debug_file = Path(__file__).parent / "debug_page.html"
        debug_file.write_text(html, encoding="utf-8")
        print(f"HTML saved to {debug_file} ({len(html)} chars)")
        
        # Also list all links on the page
        all_links = await page.eval_on_selector_all("a[href]", "els => els.map(e => ({href: e.href, text: e.textContent.trim().substring(0, 80)}))")
        links_file = Path(__file__).parent / "debug_links.json"
        links_file.write_text(json.dumps(all_links, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Found {len(all_links)} links total, saved to {links_file}")
        
        await browser.close()

asyncio.run(main())
