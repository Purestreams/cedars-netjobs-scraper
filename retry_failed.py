"""
Retry failed jobs with lower concurrency to avoid server rate limiting.
Reads existing job_descriptions.json, finds errors, and retries them.
"""

import json
import asyncio
import time
from pathlib import Path
from playwright.async_api import async_playwright

COOKIES_FILE = Path(__file__).parent / "cookies.json"
OUTPUT_FILE = Path(__file__).parent / "job_descriptions.json"
RETRY_CONCURRENCY = 3  # lower concurrency for retries


async def scrape_job_detail(context, url, sem, idx, total):
    """Scrape a single job detail page."""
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
            print(f"  ✅ [{idx+1}/{total}] {job_id} retried OK")
            return {"url": url, "job_id": job_id, "fields": fields}
        except Exception as e:
            job_id = url.split("job_id=")[-1].split("&")[0] if "job_id=" in url else ""
            print(f"  ❌ [{idx+1}/{total}] {job_id} still failed: {e}")
            return {"url": url, "error": str(e)}
        finally:
            await page.close()


async def main():
    # Load existing results
    if not OUTPUT_FILE.exists():
        print("❌ No job_descriptions.json found. Run scrape_jobs.py first.")
        return

    existing = json.loads(OUTPUT_FILE.read_text(encoding="utf-8"))
    failed = [j for j in existing if j.get("error")]
    ok = [j for j in existing if not j.get("error")]

    print(f"📊 Total: {len(existing)} | Successful: {len(ok)} | Failed: {len(failed)}")

    if not failed:
        print("✅ No failed jobs to retry!")
        return

    failed_urls = [j["url"] for j in failed]
    print(f"\n🔄 Retrying {len(failed_urls)} failed jobs with concurrency={RETRY_CONCURRENCY}...\n")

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
            print(f"🍪 Loaded {len(cookies)} cookies")

        sem = asyncio.Semaphore(RETRY_CONCURRENCY)
        start_time = time.time()

        tasks = [
            scrape_job_detail(context, url, sem, i, len(failed_urls))
            for i, url in enumerate(failed_urls)
        ]

        retried = await asyncio.gather(*tasks)

        elapsed = time.time() - start_time
        retried_ok = [r for r in retried if not r.get("error")]
        retried_fail = [r for r in retried if r.get("error")]

        print(f"\n📊 Retry results: {len(retried_ok)} recovered, {len(retried_fail)} still failed ({elapsed:.0f}s)")

        # Merge: successful originals + successful retries
        final = ok + [r for r in retried if not r.get("error")]
        # Keep still-failed ones too
        final += [r for r in retried if r.get("error")]

        OUTPUT_FILE.write_text(
            json.dumps(final, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
        total_ok = len([j for j in final if not j.get("error")])
        total_fail = len([j for j in final if j.get("error")])
        print(f"\n✅ Final: {total_ok} successful / {total_fail} failed out of {len(final)} total")
        print(f"   Saved to {OUTPUT_FILE}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
