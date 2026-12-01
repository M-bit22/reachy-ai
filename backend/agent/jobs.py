"""Recruiter Job Radar — find junior AI jobs, score the fit, draft a cover letter.

Live mode: searches Tavily (same TAVILY_API_KEY as the trend researcher)
for junior AI roles in Pakistan / remote, scores each job against
Muhammad Ali's real skills and projects, and saves them to data/jobs.json.
Demo mode (no key, or demo=True): returns the 3 SAMPLE jobs in
data/sample_jobs.json, clearly labelled SAMPLE — never presented as live.

Drafts only. Reachy NEVER applies for the user. It finds the job, scores
the fit, and writes a cover-letter draft. The user reads it, edits it,
and applies himself on the job site. Job listings can close without
warning — always check the Apply button on the site itself.

Match scoring is honest and simple: points for skills the user really
has (Python, RAG, LLM, LangChain, n8n, ...), for junior/internship
roles, and for remote / Lahore / Pakistan. Senior roles and jobs that
ask for 5+ years (or 1.5+ years) lose points. Company and salary are
best-effort: they come from the listing title / snippet / domain, and
are empty when the listing does not say.
"""
import json
import os
import re
import uuid
from datetime import date
from urllib.parse import urlparse

try:
    import requests
except ImportError:  # demo mode uses sample jobs, no requests needed
    requests = None

from agent.store import DATA_DIR, _load_json, _save_json
from agent.writer import FALLBACK_MODELS

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Same cloud-deploy fix as agent/store.py and agent/researcher.py:
# locally data/ is at the repo root, on FastAPI Cloud the deploy root
# IS backend/, so prefer repo-root data when it exists, else backend/data.
for _candidate in (
    os.path.join(ROOT, "data"),
    os.path.join(_BACKEND_DIR, "data"),
):
    if os.path.exists(os.path.join(_candidate, "sample_jobs.json")):
        SAMPLE_JOBS_FILE = os.path.join(_candidate, "sample_jobs.json")
        break
else:
    SAMPLE_JOBS_FILE = os.path.join(_BACKEND_DIR, "data", "sample_jobs.json")

JOBS_FILE = os.path.join(DATA_DIR, "jobs.json")

JOB_QUERIES = [
    "Junior AI Engineer jobs Pakistan",
    "Junior AI Agent Builder remote",
    "AI Engineer internship Pakistan",
    "Junior ML Engineer Lahore",
    "AI Engineer remote Pakistan",
]

# (keyword, points, reason shown on the job card)
MATCH_KEYWORDS = [
    ("python", 20, "Mentions Python"),
    ("rag", 15, "Mentions RAG"),
    ("ai agent", 15, "Mentions AI agents"),
    ("llm", 10, "Mentions LLMs"),
    ("langchain", 10, "Mentions LangChain"),
    ("machine learning", 8, "Mentions machine learning"),
    ("n8n", 8, "Mentions n8n"),
    ("junior", 12, "Junior role"),
    ("internship", 12, "Internship"),
    ("entry level", 10, "Entry level"),
    ("trainee", 8, "Trainee role"),
    ("remote", 8, "Remote"),
    ("lahore", 8, "Lahore"),
    ("pakistan", 5, "Pakistan"),
    ("flask", 5, "Mentions Flask"),
    ("scikit-learn", 5, "Mentions Scikit-learn"),
    ("gemini", 5, "Mentions Gemini"),
    ("docker", 3, "Mentions Docker"),
]

# (regex, points lost, reason shown on the job card)
SENIOR_PENALTIES = [
    (r"\bsenior\b", 25, "Senior role — may be a stretch"),
    (r"([5-9]|10)\+?\s*years", 20, "Asks for 5+ years experience"),
    (r"1\.5\+?\s*years", 8, "Asks for 1.5+ years experience"),
    (r"minimum\s+(of\s+)?(2|3|4)\+?\s*years", 10, "Asks for 2+ years experience"),
]

JOB_STATUSES = {"new", "saved", "applied", "closed"}

_KNOWN_SITES = {
    "rozee.pk": "Rozee",
    "glassdoor.com": "Glassdoor",
    "glassdoor.ca": "Glassdoor",
    "relomote.com": "Relomote",
    "linkedin.com": "LinkedIn",
    "indeed.com": "Indeed",
    "naukri.com": "Naukri",
}


def _normalize_url(url):
    """Lowercase, drop tracking params and a trailing slash — for dedup."""
    url = (url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    host = parsed.netloc.lower().replace("www.", "")
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme or 'https'}://{host}{path}"


def _extract_company(title, url):
    """Best-effort company name: 'at X' / '— X' in the title, else the site."""
    title = title or ""
    match = re.search(r"\bat\s+([^|–—-]+?)\s*(?:\||–|—|$)", title, re.IGNORECASE)
    if match and len(match.group(1).strip()) > 1:
        return match.group(1).strip()
    host = urlparse(url or "").netloc.lower().replace("www.", "")
    if host in _KNOWN_SITES:
        return _KNOWN_SITES[host]
    if host:
        base = host.split(".")[0]
        return base.capitalize()
    return ""


def _extract_location(text):
    """Best-effort location from the listing text."""
    text = (text or "").lower()
    for place in ("lahore", "karachi", "islamabad", "rawalpindi", "pakistan"):
        if place in text:
            return place.capitalize()
    if "remote" in text or "work from home" in text:
        return "Remote"
    return ""


def _extract_salary(text):
    """Salary only if the listing actually states one, else ''."""
    match = re.search(
        r"(?:PKR|Rs\.?|USD|\$)\s?[\d,]+(?:\s?(?:k|K|thousand|lakh))?"
        r"(?:\s*(?:-|to|–)\s*(?:PKR|Rs\.?|USD|\$)?\s?[\d,]+(?:\s?(?:k|K|thousand|lakh))?)?",
        text or "",
    )
    return match.group(0).strip() if match else ""


def score_job(title, summary):
    """Score 0-100 and list short match reasons. Pure function, testable."""
    text = f"{title or ''} {summary or ''}".lower()
    score = 0
    reasons = []
    for keyword, points, reason in MATCH_KEYWORDS:
        if keyword in text:
            score += points
            reasons.append(reason)
    for pattern, penalty, reason in SENIOR_PENALTIES:
        if re.search(pattern, text):
            score -= penalty
            reasons.append(reason)
    return max(0, min(100, score)), reasons


def parse_job_result(result):
    """Turn one Tavily result into a job dict (unscored fields filled in)."""
    title = result.get("title", "") or ""
    url = result.get("url", "") or ""
    summary = (result.get("content", "") or "")[:400]
    text = f"{title} {summary}"
    score, reasons = score_job(title, summary)
    return {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "company": _extract_company(title, url),
        "url": url,
        "source": urlparse(url).netloc.replace("www.", "") if url else "",
        "location": _extract_location(text),
        "salary": _extract_salary(text),
        "published_date": result.get("published_date") or "",
        "summary": summary,
        "found_date": str(date.today()),
        "match_score": score,
        "match_reasons": reasons,
        "status": "new",
        "sample": False,
    }


def rank_jobs(jobs):
    """Re-score every job and sort best first. Pure function, testable."""
    ranked = []
    for job in jobs:
        job = dict(job)
        score, reasons = score_job(job.get("title", ""), job.get("summary", ""))
        job["match_score"] = score
        job["match_reasons"] = reasons
        ranked.append(job)
    ranked.sort(key=lambda j: j["match_score"], reverse=True)
    return ranked


def dedupe_jobs(jobs):
    """Drop jobs with the same normalised URL, keeping the best-scored one."""
    best = {}
    for job in jobs:
        key = _normalize_url(job.get("url", "")) or job.get("title", "").lower()
        if key not in best or job.get("match_score", 0) > best[key].get("match_score", 0):
            best[key] = job
    return list(best.values())


def load_sample_jobs():
    """Return the 3 sample jobs, scored and sorted, labelled SAMPLE."""
    data = _load_json(SAMPLE_JOBS_FILE, {"jobs": []})
    jobs = []
    for item in data.get("jobs", []):
        job = dict(item)
        job["sample"] = True
        job.setdefault("status", "new")
        job.setdefault("found_date", str(date.today()))
        jobs.append(job)
    return rank_jobs(jobs)


def load_jobs():
    """Saved (live) jobs from jobs.json, best first."""
    return rank_jobs(_load_json(JOBS_FILE, []))


def save_jobs(jobs):
    _save_json(JOBS_FILE, jobs)


def get_job(job_id):
    for job in load_jobs():
        if job.get("id") == job_id:
            return job
    for job in load_sample_jobs():
        if job.get("id") == job_id:
            return job
    return None


def update_job_status(job_id, status):
    """Set a job's status (new / saved / applied / closed). Returns job or None."""
    if status not in JOB_STATUSES:
        raise ValueError(f"status must be one of {sorted(JOB_STATUSES)}")
    jobs = _load_json(JOBS_FILE, [])
    for job in jobs:
        if job.get("id") == job_id:
            job["status"] = status
            save_jobs(jobs)
            return job
    # Sample jobs are not saved in jobs.json — saving one marks it saved.
    for job in load_sample_jobs():
        if job.get("id") == job_id:
            job = dict(job)
            job["status"] = status
            job["sample"] = True
            jobs.append(job)
            save_jobs(jobs)
            return job
    return None


def search_tavily_jobs(api_key, max_results=5):
    """Search Tavily for junior AI jobs. Raises on error (caller decides)."""
    if requests is None:
        raise ImportError("requests is not installed - run: pip install -r requirements.txt")
    jobs = []
    for query in JOB_QUERIES:
        try:
            response = requests.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "search_depth": "basic",
                    "max_results": max_results,
                },
                timeout=30,
            )
            response.raise_for_status()
            for result in response.json().get("results", []):
                jobs.append(parse_job_result(result))
        except Exception as error:  # noqa: BLE001 - one bad query must not kill the run
            print(f"Tavily job search failed for '{query}': {error}")
    return rank_jobs(dedupe_jobs(jobs))


def refresh_jobs(api_key):
    """Run a live Tavily search and merge new jobs into jobs.json (dedupe by URL)."""
    fresh = search_tavily_jobs(api_key)
    existing = _load_json(JOBS_FILE, [])
    by_url = {_normalize_url(j.get("url", "")): j for j in existing if j.get("url")}
    for job in fresh:
        key = _normalize_url(job.get("url", ""))
        if key in by_url:
            # Keep the user's status; refresh the score and summary.
            kept = by_url[key]
            kept["match_score"] = job["match_score"]
            kept["match_reasons"] = job["match_reasons"]
            kept["summary"] = job["summary"] or kept.get("summary", "")
            kept["salary"] = job["salary"] or kept.get("salary", "")
        else:
            existing.append(job)
    save_jobs(existing)
    return rank_jobs(existing)


def get_jobs(demo=False, api_key=None, refresh=False):
    """Jobs for the frontend. Demo / no key -> sample jobs, never live-looking."""
    if demo or not api_key:
        return load_sample_jobs(), True
    if refresh:
        return refresh_jobs(api_key), False
    return load_jobs(), False


def _template_cover_letter(job, profile):
    """Offline cover letter. ~200 words, real projects only, no invented jobs."""
    projects = profile.get("projects", [])
    names = [p["name"] for p in projects]
    project_line = ", ".join(names[:4])
    company = job.get("company") or "your team"
    return (
        f"Dear {company} Hiring Team,\n\n"
        f"I am applying for the {job.get('title', 'AI Engineer')} role. "
        "I recently completed my B.S. in Computer Science from the University of "
        "the Punjab, Lahore (2022-2026), and I build AI agents and automation "
        "workflows that solve real problems — RAG chatbots, LLM backends, and voice AI.\n\n"
        "Your role asks for AI, Python, and practical problem solving. That is the "
        f"work I have already shipped: {project_line}. For example, in CryptoInsight "
        "(my final year project) I built the AI backend for a 4-person team — a RAG "
        "chatbot over 827+ news articles, using 3,072-dimensional Gemini embeddings "
        "and MongoDB Atlas Vector Search. University Policy Q&A answers from rulebook "
        "PDFs with page-level citations, and TruthLens is a fake-news classifier at "
        "98.7% accuracy on 7,765 unseen articles.\n\n"
        "I also work with REST APIs, Git, Docker, n8n, and CrewAI, and I enjoy building "
        "small solutions fast, testing them, and explaining them simply.\n\n"
        "I would love the chance to learn from your experienced engineers and contribute "
        f"to real AI work at {company}.\n\n"
        "Portfolio: https://muhammad-ali-ai.vercel.app/\n"
        "GitHub: https://github.com/M-bit22\n"
        "LinkedIn: https://www.linkedin.com/in/muhammad-ali-1ba826348/\n\n"
        "Thank you for your time and consideration.\n\n"
        "Best regards,\n"
        "Muhammad Ali Waqas\n"
        "muhammadali.work2314@gmail.com | Lahore, Pakistan"
    )


def generate_cover_letter(job, profile, api_key=None, model=None):
    """Generate a tailored cover-letter draft for one job.

    Tries Gemini (3.8-flash, then 3.5-flash-lite, then 3.6-flash, 3s
    apart) and falls back to the offline template when there is no key
    or Gemini fails. Returns (letter_text, model_used) where model_used
    is the Gemini model name or "offline-template".
    """
    import time

    first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
    if not api_key:
        return _template_cover_letter(job, profile), "offline-template"
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = (
            "Write a cover letter, about 200 words, in simple professional English, "
            "first-person, sounding like an AI engineer with 1-2 years of experience. "
            "Do NOT invent a company, a job, a salary, or a statistic. "
            "Only use these facts:\n"
            f"Job: {job.get('title', '')} at {job.get('company', '')}. "
            f"Job summary: {job.get('summary', '')[:500]}\n"
            f"My real projects: {profile.get('projects', [])}\n"
            "My education: B.S. Computer Science, University of the Punjab, Lahore, 2022-2026. "
            "My skills: Python, RAG, LLM backends, LangChain, Gemini, Flask, Scikit-learn, n8n, CrewAI, Docker, Git.\n"
            "End with these exact lines:\n"
            "Portfolio: https://muhammad-ali-ai.vercel.app/\n"
            "GitHub: https://github.com/M-bit22\n"
            "LinkedIn: https://www.linkedin.com/in/muhammad-ali-1ba826348/\n"
            "Best regards,\nMuhammad Ali Waqas\nmuhammadali.work2314@gmail.com | Lahore, Pakistan"
        )
        last_error = None
        for try_model in models_to_try:
            try:
                response = client.models.generate_content(model=try_model, contents=prompt)
                text = (response.text or "").strip()
                if text:
                    if try_model != first_model:
                        print(f"Gemini: {first_model} was busy, used {try_model} instead.")
                    return text, try_model
            except Exception as error:  # noqa: BLE001 - try the next model
                last_error = error
                print(f"Gemini cover letter {try_model} failed: {error}")
                time.sleep(3)
        print(f"Gemini cover letter failed on all models, using offline template: {last_error}")
        return _template_cover_letter(job, profile), "offline-template"
    except Exception as error:  # noqa: BLE001 - fall back to the safe template
        print(f"Gemini cover letter failed, using offline template: {error}")
        return _template_cover_letter(job, profile), "offline-template"
