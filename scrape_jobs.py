"""
CEDARS NETjobs Scraper (Concurrent Edition)
Scrapes job descriptions from https://web2.cedars.hku.hk/jobs/
Uses Playwright + asyncio.Semaphore for concurrent scraping.
"""

import json
import asyncio
import time
from pathlib import Path
from playwright.async_api import async_playwright

COOKIES_FILE = Path(__file__).parent / "cookies.json"
BASE_URL = "https://web2.cedars.hku.hk/jobs"
LOGIN_URL = f"{BASE_URL}/login.php?action=login"
SEARCH_URL = f"{BASE_URL}/search.php"
OUTPUT_FILE = Path(__file__).parent / "job_descriptions_stemN.json"
CONCURRENCY = 8  # number of parallel browser tabs


async def save_cookies(context):
    cookies = await context.cookies()
    COOKIES_FILE.write_text(json.dumps(cookies, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✅ Cookies saved ({len(cookies)} cookies)")


async def load_cookies(context):
    if COOKIES_FILE.exists():
        cookies = json.loads(COOKIES_FILE.read_text(encoding="utf-8"))
        await context.add_cookies(cookies)
        print(f"🍪 Loaded {len(cookies)} cookies")
        return True
    return False


async def check_login(page):
    try:
        logout = await page.query_selector('a[href*="logout"]')
        return logout is not None
    except Exception:
        return False


async def login_interactive(page, context):
    print("\n🔐 请在浏览器中登录 HKU Portal / Microsoft 账号...")
    print("   登录完成后，脚本会自动检测并继续。\n")
    await page.goto(LOGIN_URL, wait_until="domcontentloaded")
    # Poll for login success by checking for logout link or /jobs/ in URL
    deadline = time.time() + 300  # 5 min
    while time.time() < deadline:
        if await check_login(page):
            print("✅ 登录成功！(检测到 logout 链接)")
            break
        if "/jobs/" in page.url and "login" not in page.url.lower():
            print(f"✅ 已跳转回 jobs 页面: {page.url}")
            break
        await asyncio.sleep(2)
    else:
        print(f"⚠️  登录超时，当前URL: {page.url}")
    await save_cookies(context)


async def get_total_pages(page):
    """Extract total pages from pagination links like 'page=22'."""
    pagination = await page.query_selector_all('a[href*="page="]')
    max_page = 1
    for link in pagination:
        href = await link.get_attribute("href")
        if href and "page=" in href:
            try:
                num = int(href.split("page=")[-1].split("&")[0].split('"')[0])
                max_page = max(max_page, num)
            except ValueError:
                pass
    return max_page


async def get_job_links(page):
    """Get unique job_detail.php links from the search results table."""
    links = await page.eval_on_selector_all(
        'a[href*="job_detail.php"]',
        "els => [...new Set(els.map(e => e.href))]"  # deduplicate
    )
    return links


async def scrape_job_detail(context, url, sem, results, idx, total):
    """Scrape a single job detail page using a dedicated tab, controlled by semaphore."""
    async with sem:
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(800)

            fields = await page.evaluate("""() => {
                const rows = document.querySelectorAll('.crow');
                const data = {};
                rows.forEach(row => {
                    const label = row.querySelector('.field');
                    const value = row.querySelector('.value');
                    if (label && value) {
                        const key = label.textContent.trim().replace(/:$/, '');
                        const descBody = value.querySelector('.mce-content-body');
                        const val = descBody ? descBody.innerHTML.trim() : value.textContent.trim();
                        if (key && val) {
                            if (data[key]) {
                                data[key] += '\\n' + val;
                            } else {
                                data[key] = val;
                            }
                        }
                    }
                });
                return data;
            }""")

            job_id = url.split("job_id=")[-1].split("&")[0] if "job_id=" in url else ""
            result = {"url": url, "job_id": job_id, "fields": fields}
            results[idx] = result
            print(f"  ✅ [{idx+1}/{total}] {job_id} done")
        except Exception as e:
            print(f"  ❌ [{idx+1}/{total}] {url.split('job_id=')[-1].split('&')[0]} error: {e}")
            results[idx] = {"url": url, "error": str(e)}
        finally:
            await page.close()


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # Load cookies if available
        await load_cookies(context)

        # Navigate to internship search (STEM=No)
        target_url = f"{SEARCH_URL}?job_type=Internship&stem=N"
        print(f"\n🌐 正在访问 {target_url} ...")
        await page.goto(target_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)

        # Check login
        if not await check_login(page):
            await login_interactive(page, context)
            await page.goto(target_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)

        print("\n📋 已登录，开始抓取 Internship 职位列表...\n")

        # Get total pages
        total_pages = await get_total_pages(page)
        print(f"📄 共 {total_pages} 页\n")

        # Collect all unique job links across all pages
        all_job_links = []
        seen = set()
        for pg in range(1, total_pages + 1):
            page_url = f"{SEARCH_URL}?job_type=Internship&stem=N&page={pg}"
            print(f"  📖 扫描第 {pg}/{total_pages} 页...")
            await page.goto(page_url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)

            links = await get_job_links(page)
            new_count = 0
            for link in links:
                if link not in seen:
                    seen.add(link)
                    all_job_links.append(link)
                    new_count += 1
            print(f"     发现 {len(links)} 个链接，新增 {new_count} 个")

        print(f"\n🔗 共 {len(all_job_links)} 个唯一职位需要抓取 (并发数: {CONCURRENCY})\n")

        # Concurrent scraping with semaphore
        sem = asyncio.Semaphore(CONCURRENCY)
        results = [None] * len(all_job_links)
        start_time = time.time()

        tasks = [
            scrape_job_detail(context, url, sem, results, i, len(all_job_links))
            for i, url in enumerate(all_job_links)
        ]

        # Run all tasks concurrently, save progress periodically via a watcher
        async def progress_saver():
            """Periodically save partial results while scraping is in progress."""
            while not all(r is not None for r in results):
                await asyncio.sleep(15)
                done = sum(1 for r in results if r is not None)
                if done > 0:
                    partial = [r for r in results if r is not None]
                    OUTPUT_FILE.write_text(
                        json.dumps(partial, indent=2, ensure_ascii=False),
                        encoding="utf-8"
                    )
                    elapsed = time.time() - start_time
                    speed = done / elapsed if elapsed > 0 else 0
                    eta = (len(all_job_links) - done) / speed if speed > 0 else 0
                    print(f"  💾 进度: {done}/{len(all_job_links)} | 速度: {speed:.1f}/s | ETA: {eta:.0f}s")

        await asyncio.gather(
            asyncio.gather(*tasks),
            progress_saver(),
        )

        elapsed = time.time() - start_time
        all_jobs = [r for r in results if r is not None]

        # Final save
        OUTPUT_FILE.write_text(
            json.dumps(all_jobs, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        print(f"\n✅ 完成！共抓取 {len(all_jobs)} 个职位，耗时 {elapsed:.1f}s ({len(all_jobs)/elapsed:.1f}/s)")
        print(f"   已保存到 {OUTPUT_FILE}")

        await save_cookies(context)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
