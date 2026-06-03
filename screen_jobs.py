"""
LLM-based job screening script.
Reads filtered jobs and CV, uses LLM to assess fit and classify as graduate/intern.
"""

import json
import time
import re
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

API_URL = os.environ.get("API_URL", "https://api.openai.com/v1/chat/completions")
API_KEY = os.environ.get("API_KEY", "")
MAX_WORKERS = 6
INPUT_FILE = "job_descriptions_filtered.json"
CV_FILE = "personalinfo/zhu-yecheng-priority-fixed-v11.json"
OUTPUT_FILE = "job_screened.json"


def build_cv_summary(cv: dict) -> str:
    """Build a concise CV summary for the LLM."""
    basics = cv.get("basics", {})
    name = basics.get("name", "")
    headline = basics.get("headline", "")
    email = basics.get("email", "")

    summary_section = cv.get("summary", {}).get("content", "")
    # Strip HTML
    summary_text = re.sub(r"<[^>]+>", "", summary_section).strip()

    # Experience
    exp_items = cv.get("sections", {}).get("experience", {}).get("items", [])
    exp_lines = []
    for e in exp_items:
        desc = re.sub(r"<[^>]+>", " ", e.get("description", "")).strip()
        desc = re.sub(r"\s+", " ", desc)
        exp_lines.append(
            f"- {e.get('position', '')} @ {e.get('company', '')} ({e.get('period', '')}): {desc[:300]}"
        )

    # Education
    edu_items = cv.get("sections", {}).get("education", {}).get("items", [])
    edu_lines = [
        f"- {e.get('degree', '')} @ {e.get('school', '')} ({e.get('period', '')})"
        for e in edu_items
    ]

    # Skills
    skill_items = cv.get("sections", {}).get("skills", {}).get("items", [])
    skill_lines = [
        f"- {s.get('name', '')}: {', '.join(s.get('keywords', []))}"
        for s in skill_items
    ]

    # Projects
    proj_items = cv.get("sections", {}).get("projects", {}).get("items", [])
    proj_lines = []
    for p in proj_items:
        desc = re.sub(r"<[^>]+>", " ", p.get("description", "")).strip()
        desc = re.sub(r"\s+", " ", desc)
        proj_lines.append(f"- {p.get('name', '')} ({p.get('period', '')}): {desc[:200]}")

    # Languages
    lang_items = cv.get("sections", {}).get("languages", {}).get("items", [])
    lang_lines = [
        f"- {l.get('name', '')} ({l.get('description', '')})"
        for l in lang_items
    ]

    return f"""Name: {name}
Headline: {headline}
Email: {email}

Summary: {summary_text}

Education:
{chr(10).join(edu_lines)}

Experience:
{chr(10).join(exp_lines)}

Projects:
{chr(10).join(proj_lines)}

Skills:
{chr(10).join(skill_lines)}

Languages:
{chr(10).join(lang_lines)}"""


def screen_job(job: dict, cv_summary: str) -> dict:
    """Send a single job to the LLM for screening."""
    fields = job.get("fields", {})
    position = fields.get("Position Offered", "N/A")
    company = fields.get("Company Name (Eng)", "N/A")
    job_nature = fields.get("Job Nature", "N/A")
    emp_type = fields.get("Employment Type", "N/A")
    emp_mode = fields.get("Employment Mode", "N/A")
    desc_raw = fields.get("Job Description", "")
    desc_clean = re.sub(r"<[^>]+>", " ", desc_raw).strip()
    desc_clean = re.sub(r"\s+", " ", desc_clean)
    fields_of_study = fields.get("Fields of Study Required", "N/A")
    salary = fields.get("Basic Salary", "N/A")
    closing = fields.get("Closing Date for Application", "N/A")

    job_text = f"""Position: {position}
Company: {company}
Employment Type: {emp_type}
Employment Mode: {emp_mode}
Job Nature: {job_nature}
Fields of Study Required: {fields_of_study}
Salary: {salary}
Closing Date: {closing}
Job Description: {desc_clean[:3000]}"""

    prompt = f"""You are a job screening assistant. Based on the candidate's CV and the job posting below, provide:

1. **category**: "graduate" if the position targets fresh graduates or requires 0-2 years experience, "intern" if it is an internship position. Use the Employment Type field as primary indicator.

2. **fit_score**: A number from 0-10 indicating how well the candidate's skills and experience match the job requirements. 0=no match at all, 5=partial match, 10=perfect match.

3. **reason**: A brief 1-2 sentence explanation of the fit score.

4. **draft_email**: A short, professional application email in English (2-4 sentences). Start with "Dear [Hiring Manager/Contact Name]," if a contact name is provided, otherwise "Dear Hiring Manager,". First sentence: briefly introduce yourself as a Year 4 (final year) BSc Risk Management & Computer Science student at HKU, graduating in June 2026, seeking an internship. Second sentence: highlight 1-2 most relevant skills/experiences matching this specific job. Last sentence: express enthusiasm and mention you are actively seeking both internship and full-time opportunities starting June 2026 — phrase this naturally and professionally, e.g. "As a graduating student, I am actively seeking full-time opportunities starting June 2026 and would welcome the chance to discuss how I can contribute to [Company]." Keep it concise and genuine.

5. **subject**: A professional email subject line for the application email. Format: "Application for [Position Title] – Zhu Yecheng". Keep it concise and clear.

Respond in this exact JSON format only, no extra text:
{{"category": "graduate" or "intern", "fit_score": <number>, "reason": "<text>", "draft_email": "<text>", "subject": "<text>"}}

=== CANDIDATE CV ===
{cv_summary}

=== JOB POSTING ===
{job_text}"""

    try:
        payload = json.dumps({
            "model": "deepseek-v4-flash-260425",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 500,
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if API_KEY:
            headers["Authorization"] = f"Bearer {API_KEY}"
        req = urllib.request.Request(
            API_URL,
            data=payload,
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"].strip()
        # Extract JSON from response (handle markdown code blocks)
        # Try to find full JSON object with balanced braces
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
        if not json_match:
            json_match = re.search(r"(\{.*?\})", content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group(1))
        else:
            result = {"category": emp_type.lower(), "fit_score": 0, "reason": "Parse error", "draft_email": ""}
        return result
    except Exception as e:
        return {"category": emp_type.lower(), "fit_score": -1, "reason": f"Error: {str(e)[:100]}", "draft_email": ""}


def main():
    if not API_KEY:
        print("WARNING: No API key found. Set OPENAI_API_KEY or API_KEY environment variable.")
        print("  Example: $env:API_KEY='your-key'; uv run screen_jobs.py")
        print()
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        jobs = json.load(f)
    with open(CV_FILE, "r", encoding="utf-8") as f:
        cv = json.load(f)

    cv_summary = build_cv_summary(cv)
    print(f"CV summary built ({len(cv_summary)} chars)")
    print(f"Screening {len(jobs)} jobs with {MAX_WORKERS} threads...\n")

    results = [None] * len(jobs)
    completed = 0
    total = len(jobs)
    start_time = time.time()

    def process(idx, job):
        result = screen_job(job, cv_summary)
        return idx, result

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process, i, j): i for i, j in enumerate(jobs)}
        for future in as_completed(futures):
            idx, result = future.result()
            results[idx] = result
            completed += 1
            f = jobs[idx].get("fields", {})
            status = "✓" if result["fit_score"] >= 0 else "✗"
            print(
                f"  [{completed}/{total}] {status} {f.get('Position Offered','?')[:40]:40s} "
                f"| {result['category']:8s} | fit={result['fit_score']:2d} | {result['reason'][:50]}"
            )

    elapsed = time.time() - start_time
    print(f"\nDone in {elapsed:.1f}s")

    # Build output
    screened = []
    for job, result in zip(jobs, results):
        entry = {**job, "screening": result}
        screened.append(entry)

    # Sort by fit_score desc
    screened.sort(key=lambda x: x["screening"]["fit_score"], reverse=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(screened, f, ensure_ascii=False, indent=2)

    # Stats
    grad = sum(1 for s in screened if s["screening"]["category"] == "graduate")
    intern = sum(1 for s in screened if s["screening"]["category"] == "intern")
    errors = sum(1 for s in screened if s["screening"]["fit_score"] < 0)
    high_fit = sum(1 for s in screened if s["screening"]["fit_score"] >= 7)
    print(f"\nResults saved to {OUTPUT_FILE}")
    print(f"  Graduate: {grad}")
    print(f"  Intern:   {intern}")
    print(f"  High fit (>=7): {high_fit}")
    print(f"  Errors:   {errors}")


if __name__ == "__main__":
    main()
