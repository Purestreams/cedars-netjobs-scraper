import asyncio
from playwright.async_api import async_playwright
import json
from pathlib import Path

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context()
        cookies = json.loads(Path('cookies.json').read_text(encoding='utf-8'))
        await ctx.add_cookies(cookies)
        page = await ctx.new_page()
        await page.goto('https://web2.cedars.hku.hk/jobs/search.php?job_type=Internship&stem=N', wait_until='domcontentloaded')
        await page.wait_for_timeout(3000)
        
        # Get max page
        links = await page.query_selector_all('a[href*="page="]')
        max_p = 1
        for l in links:
            h = await l.get_attribute('href')
            if h and 'page=' in h:
                try:
                    n = int(h.split('page=')[-1].split('&')[0].split('"')[0])
                    max_p = max(max_p, n)
                except:
                    pass
        print(f'STEM=N pages: {max_p}')
        
        # Count jobs on first page
        job_links = await page.eval_on_selector_all('a[href*="job_detail.php"]', 'els => [...new Set(els.map(e => e.href))]')
        print(f'Jobs on page 1: {len(job_links)}')
        print(f'Estimated total: ~{max_p * len(job_links)}')
        
        await browser.close()

asyncio.run(main())
