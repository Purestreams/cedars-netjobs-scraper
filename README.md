# HKU CEDARS NETjobs Scraper & Screener

English | [中文](README_CN.md)

A toolkit for scraping, filtering, and screening internship/job listings from [HKU CEDARS NETjobs](https://web2.cedars.hku.hk/jobs/).

![Job Viewer Screenshot](docs/screenshot.png)

## Features

- **`scrape_jobs.py`** — Concurrent scraper using Playwright; collects all job listings with configurable search filters (job type, STEM, etc.)
- **`screen_jobs.py`** — LLM-powered job screener; compares scraped jobs against your CV and classifies fit
- **`fetch_missing.py`** — Fetches only jobs not yet in your local dataset
- **`retry_failed.py`** — Retries previously failed scrapes with lower concurrency
- **`job_viewer.html`** — Drag-and-drop dark-theme UI to browse and filter screened results

## Prerequisites

- Python 3.14+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- HKU Portal credentials (for CEDARS NETjobs login)

## Quick Start

```bash
# Clone
git clone https://github.com/<your-username>/cedarsJobs.git
cd cedarsJobs

# Install dependencies (uv)
uv sync

# Or with pip
pip install playwright
playwright install chromium

# Copy template files
cp cookies.json.template cookies.json
cp job_descriptions.json.template job_descriptions.json

# Run the scraper (will open a browser for HKU login)
python scrape_jobs.py
```

## Usage

### 1. Scrape Jobs

```bash
python scrape_jobs.py
```

On first run, a Chromium window will open for you to log in via HKU Portal. Cookies are saved locally for subsequent runs. The scraper:

1. Navigates to the CEDARS search page
2. Paginates through all result pages
3. Concurrently scrapes each job detail page (8 parallel tabs)
4. Saves results to `job_descriptions_stemN.json`

To change search filters (e.g. STEM status, job type), edit the constants at the top of `scrape_jobs.py`:

```python
OUTPUT_FILE = Path(__file__).parent / "job_descriptions_stemN.json"
```

And update the `target_url` search parameters.

### 2. Screen Jobs with LLM

```bash
# Set up API credentials
cp .env.template .env
# Edit .env with your actual API_URL and API_KEY

# Run screening
python screen_jobs.py
```

The screener reads your CV (JSON Resume format in `personalinfo/`) and sends each job to an LLM for fit assessment. Output includes match scores, category (graduate/intern), and reasoning.

### 3. Fetch Missing / Retry Failed

```bash
python fetch_missing.py   # only scrape jobs not yet collected
python retry_failed.py    # retry jobs that errored previously
```

### 4. View Results

Open `job_viewer.html` in your browser and drag in a `job_descriptions_*.json` or `job_screened.json` file. Features:

- Dark theme card grid
- Filter by status, score, search keywords
- Detailed modal view per job
- **✅ 已投递 / ⭐ 收藏** — check jobs as applied or favorited; tracking auto-saves to browser localStorage
- **💾 Save** — export tracking data as `job_tracking.json`
- **📂 Load** — import a previously saved tracking file
- Filter buttons: `Applied` / `Fav` to show only tracked jobs

## Project Structure

```
cedarsJobs/
├── scrape_jobs.py          # Main scraper
├── screen_jobs.py          # LLM job screener
├── fetch_missing.py        # Incremental scraper
├── retry_failed.py         # Retry failed jobs
├── check_stem.py           # Utility: check STEM field values
├── check_fields.py         # Utility: inspect job fields
├── job_viewer.html         # Browser-based job viewer UI
├── main.py                 # Entry point (placeholder)
├── pyproject.toml          # Project config & dependencies
├── cookies.json.template   # Template for session cookies
├── job_descriptions.json.template  # Template for scraped data
├── .env.template           # Template for API credentials
└── personalinfo/           # (gitignored) Your private data
    ├── cookies.json
    ├── job_descriptions*.json
    ├── job_screened.json
    └── *.json              # Your CV / resume
```

## Environment Variables

| Variable | Description | Used by |
|----------|-------------|---------|
| `API_URL` | LLM API endpoint | `screen_jobs.py` |
| `API_KEY` | LLM API key | `screen_jobs.py` |

## Notes

- **`personalinfo/`** is gitignored — your cookies, scraped data, and CV stay local.
- Template files (`.template`) show the expected format for each data file.
- The scraper uses `headless=True` by default. Set `headless=False` in `scrape_jobs.py` if you need to debug the browser.
- Session cookies expire periodically. Delete `cookies.json` and re-run to re-authenticate.

## License

MIT
