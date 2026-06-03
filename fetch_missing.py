"""
Fetch missing jobs: compare collected job_ids against the full list from all pages.
Then scrape only the missing ones.
"""

import json
import asyncio
import time
from pathlib import Path
from playwright.async_api import async_playwright

COOKIES_FILE = Path(__file__).parent / "cookies.json"
OUTPUT_FILE = Path(__file__).parent / "job_descriptions.json"
BASE_URL = "https://web2.cedars.hku.hk/jobs"
SEARCH_URL = f"{BASE_URL}/search.php"
CONCURRENCY = 4  # moderate concurrency


async def get_job_links(page):
    links = await page.eval_on_selector_all(
        'a[href*="job_detail.php"]',
        "els => [...new Set(els.map(e => e.href))]"
    )
    return links


async def scrape_job(context, url, sem, idx, total):
    async with sem:
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(1000)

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
            print(f"  [{idx+1}/{total}] {job_id} OK")
            return {"url": url, "job_id": job_id, "fields": fields}
        except Exception as e:
            job_id = url.split("job_id=")[-1].split("&")[0] if "job_id=" in url else ""
            print(f"  [{idx+1}/{total}] {job_id} FAIL: {e}")
            return {"url": url, "job_id": job_id, "error": str(e)}
        finally:
            await page.close()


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

        # Load existing data
        existing = []
        if OUTPUT_FILE.exists():
            existing = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
        existing_ids = {j.get("job_id") for j in existing if j.get("job_id")}
        print(f"Already have {len(existing_ids)} unique job_ids")

        # Scan all pages to get full list
        target_url = f"{SEARCH_URL}?job_type=Internship"
        await page.goto(target_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)

        # Get total pages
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
        print(f"Total pages: {max_page}")

        # Collect all job links
        all_links = set()
        for pg in range(1, max_page + 1):
            url = f"{SEARCH_URL}?job_type=Internship&page={pg}"
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_timeout(1000)
            links = await get_job_links(page)
            all_links.update(links)
            print(f"  Page {pg}: {len(links)} links")

        print(f"\nTotal unique links: {len(all_links)}")

        # Find missing
        missing = []
        for link in all_links:
            jid = link.split("job_id=")[-1].split("&")[0] if "job_id=" in link else ""
            if jid and jid not in existing_ids:
                missing.append(link)

        print(f"Missing: {len(missing)} jobs to scrape")

        if not missing:
            print("Nothing missing!")
            await browser.close()
            return

        # Scrape missing
        sem = asyncio.Semaphore(CONCURRENCY)
        start = time.time()
        tasks = [scrape_job(context, url, sem, i, len(missing)) for i, url in enumerate(missing)]
        results = await asyncio.gather(*tasks)
        elapsed = time.time() - start

        ok = [r for r in results if not r.get("error")]
        fail = [r for r in results if r.get("error")]
        print(f"\nScraped: {len(ok)} OK, {len(fail)} failed in {elapsed:.0f}s")

        # Merge
        final = existing + ok
        if fail:
            final += fail

        OUTPUT_FILE.write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8")
        total_ok = sum(1 for j in final if j.get("fields"))
        total_fail = sum(1 for j in final if j.get("error"))
        print(f"\nFinal: {len(final)} total | {total_ok} successful | {total_fail} failed")
        print(f"Saved to {OUTPUT_FILE}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
