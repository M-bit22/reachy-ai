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
import threading
import time
import uuid
from datetime import date
from urllib.parse import urlparse

try:
    import requests
except ImportError:  # demo mode uses sample jobs, no requests needed
    requests = None

from agent.cache import (
    get_last_refresh,
    is_fresh,
    mark_refreshed,
    remember_seen_urls,
    seen_urls,
)
from agent.store import DATA_DIR, _load_json, _save_json, resolve_file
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


def _jobs_file():
    """jobs.json for the current request — the logged-in user's own
    folder, or the shared file in legacy mode (tests monkeypatch
    JOBS_FILE, which still works because resolve_file falls back
    to it)."""
    return resolve_file("jobs.json", JOBS_FILE)

JOB_QUERIES = [
    "Junior AI Engineer jobs Pakistan",
    "Junior AI Agent Builder remote",
    "AI Engineer internship Pakistan",
    "Junior ML Engineer Lahore",
    "AI Engineer remote Pakistan",
]

# Base points every category gets: junior / internship / remote /
# Lahore / Pakistan. A hardware or software job must not score 0
# just because it does not mention RAG — the user's own skills are
# AI-focused, but the base points keep other CS jobs visible.
BASE_KEYWORDS = [
    ("junior", 12, "Junior role"),
    ("internship", 12, "Internship"),
    ("entry level", 10, "Entry level"),
    ("trainee", 8, "Trainee role"),
    ("remote", 8, "Remote"),
    ("lahore", 8, "Lahore"),
    ("pakistan", 5, "Pakistan"),
    ("fresh graduate", 8, "Fresh graduate"),
]

# Each category: its own Tavily queries and its own scoring keywords.
# "ai" keeps the original AI keywords. "all" searches AI + Software +
# Hardware and scores with every category's keywords.
JOB_CATEGORIES = {
    "ai": {
        "label": "AI & ML",
        "queries": JOB_QUERIES,
        "keywords": [
            ("python", 20, "Mentions Python"),
            ("rag", 15, "Mentions RAG"),
            ("ai agent", 15, "Mentions AI agents"),
            ("llm", 10, "Mentions LLMs"),
            ("langchain", 10, "Mentions LangChain"),
            ("machine learning", 8, "Mentions machine learning"),
            ("n8n", 8, "Mentions n8n"),
            ("flask", 5, "Mentions Flask"),
            ("scikit-learn", 5, "Mentions Scikit-learn"),
            ("gemini", 5, "Mentions Gemini"),
            ("docker", 3, "Mentions Docker"),
        ],
    },
    "software": {
        "label": "Software",
        "queries": [
            "Junior software engineer jobs Pakistan",
            "Junior backend developer remote Pakistan",
            "Junior full stack developer Lahore",
            "Software engineer internship Pakistan",
        ],
        "keywords": [
            ("python", 15, "Mentions Python"),
            ("javascript", 12, "Mentions JavaScript"),
            ("typescript", 10, "Mentions TypeScript"),
            ("react", 10, "Mentions React"),
            ("node.js", 10, "Mentions Node.js"),
            ("backend", 10, "Mentions backend"),
            ("full-stack", 10, "Mentions full-stack"),
            ("full stack", 10, "Mentions full-stack"),
            ("java", 8, "Mentions Java"),
            ("api", 8, "Mentions APIs"),
            ("git", 5, "Mentions Git"),
            ("docker", 5, "Mentions Docker"),
        ],
    },
    "hardware": {
        "label": "Hardware & Embedded",
        "queries": [
            "Junior embedded engineer jobs Pakistan",
            "Hardware engineer internship Pakistan",
            "IoT engineer jobs Lahore",
            "Junior electronics engineer Pakistan",
        ],
        "keywords": [
            ("embedded", 20, "Mentions embedded"),
            ("iot", 15, "Mentions IoT"),
            ("firmware", 15, "Mentions firmware"),
            ("microcontroller", 15, "Mentions microcontroller"),
            ("pcb", 12, "Mentions PCB"),
            ("verilog", 12, "Mentions Verilog"),
            ("fpga", 12, "Mentions FPGA"),
            ("robotics", 12, "Mentions robotics"),
            ("electronics", 10, "Mentions electronics"),
            ("hardware", 10, "Mentions hardware"),
            ("c++", 8, "Mentions C++"),
            ("sensor", 8, "Mentions sensors"),
        ],
    },
    "data": {
        "label": "Data",
        "queries": [
            "Junior data analyst jobs Pakistan",
            "Data engineer internship Lahore",
            "Junior data scientist jobs Pakistan",
        ],
        "keywords": [
            ("sql", 15, "Mentions SQL"),
            ("data analyst", 15, "Mentions data analysis"),
            ("data engineer", 15, "Mentions data engineering"),
            ("python", 12, "Mentions Python"),
            ("power bi", 12, "Mentions Power BI"),
            ("etl", 10, "Mentions ETL"),
            ("excel", 8, "Mentions Excel"),
            ("machine learning", 8, "Mentions machine learning"),
            ("statistics", 8, "Mentions statistics"),
        ],
    },
    "web": {
        "label": "Web & Mobile",
        "queries": [
            "Junior web developer jobs Pakistan",
            "Junior Flutter developer Lahore",
            "Junior Android developer Pakistan",
            "Junior mobile app developer remote",
        ],
        "keywords": [
            ("flutter", 15, "Mentions Flutter"),
            ("android", 15, "Mentions Android"),
            ("ios", 12, "Mentions iOS"),
            ("react", 12, "Mentions React"),
            ("javascript", 12, "Mentions JavaScript"),
            ("web developer", 12, "Mentions web development"),
            ("mobile", 10, "Mentions mobile"),
            ("html", 8, "Mentions HTML/CSS"),
            ("css", 8, "Mentions HTML/CSS"),
        ],
    },
    "devops": {
        "label": "DevOps & Cloud",
        "queries": [
            "Junior DevOps engineer jobs Pakistan",
            "Cloud engineer internship Lahore",
            "Junior site reliability engineer remote",
        ],
        "keywords": [
            ("aws", 15, "Mentions AWS"),
            ("kubernetes", 15, "Mentions Kubernetes"),
            ("docker", 12, "Mentions Docker"),
            ("ci/cd", 12, "Mentions CI/CD"),
            ("linux", 10, "Mentions Linux"),
            ("cloud", 10, "Mentions cloud"),
            ("devops", 12, "Mentions DevOps"),
            ("terraform", 10, "Mentions Terraform"),
        ],
    },
    "cybersecurity": {
        "label": "Cybersecurity",
        "queries": [
            "Junior cybersecurity jobs Pakistan",
            "Security analyst internship Lahore",
            "Junior penetration tester remote",
        ],
        "keywords": [
            ("cybersecurity", 20, "Mentions cybersecurity"),
            ("security analyst", 15, "Mentions security analysis"),
            ("penetration testing", 15, "Mentions penetration testing"),
            ("soc", 12, "Mentions SOC"),
            ("network security", 12, "Mentions network security"),
            ("ethical hacking", 12, "Mentions ethical hacking"),
            ("linux", 8, "Mentions Linux"),
            ("python", 8, "Mentions Python"),
        ],
    },
}

# Backwards-compatible name: the AI category's keywords.
MATCH_KEYWORDS = BASE_KEYWORDS + JOB_CATEGORIES["ai"]["keywords"]

CATEGORY_LABELS = {"all": "All categories", **{k: v["label"] for k, v in JOB_CATEGORIES.items()}}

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


# --- Junk-result filter (Piece C) -------------------------------------
# Tavily returns whatever the web search finds, including Instagram
# posts, Facebook posts, and job-board SEARCH pages ("17 IoT Engineer
# Jobs - 30 November, 2026") instead of single job postings. Those are
# dropped BEFORE scoring, so they never reach the Job Radar page.

# Social / video posts are never a job posting. Note: linkedin.com/jobs
# (single postings) is FINE — only linkedin.com/posts and /feed are junk.
_SOCIAL_JOB_DOMAINS = (
    "instagram.com",
    "facebook.com",
    "tiktok.com",
    "youtube.com",
    "x.com",
    "twitter.com",
    "linkedin.com/posts",
    "linkedin.com/feed",
    "linkedin.com/pulse",
)

# A search-results / listing page, not one job: "17 IoT Engineer Jobs",
# "25+ Entry Level Data Analyst Jobs", "jobs in Lahore", "job search".
# The count pattern allows words between the number and "Jobs"
# ("17 IoT Engineer Jobs"), which a plain "\d+ jobs" would miss.
_LISTING_TITLE = re.compile(
    r"(\b\d+\+?\s+[\w\s\-/]{0,50}?\bjobs\b"
    r"|\bjobs?\s+in\b|\bjob\s+search\b|\bbrowse\s+jobs\b|\bfind\s+jobs\b"
    r"|\bjob\s+listings?\b|\bsearch\s+results\b"
    # "Flexible Junior Cybersecurity Remote Jobs" — a listing page,
    # not one job. A real posting title never ends with "Jobs".
    r"|\bremote\s+jobs\b|\bjobs\s*$)",
    re.IGNORECASE,
)
_LISTING_URL = re.compile(
    r"(/jobs\?|/jobs\?q=|/search|/jobs-in-|/job-search|/browse-jobs|\?q=)",
    re.IGNORECASE,
)

# A job in another country is NOT dropped (remote worldwide roles are
# fine) — it just loses 15 points, so it sorts below Pakistan/remote
# roles instead of looking like a top match.
OTHER_COUNTRIES = (
    "japan", "usa", "united states", "america", "uk", "united kingdom",
    "canada", "germany", "france", "india", "uae", "united arab emirates",
    "australia", "netherlands", "singapore", "saudi arabia", "qatar",
    "south africa", "bangladesh", "sri lanka", "nepal", "china", "korea",
)
_LOCAL_MARKERS = ("pakistan", "lahore", "karachi", "islamabad", "remote")


def _is_junk_job(result):
    """True when a Tavily result is not a single job posting.

    Drops social-media posts, job-board listing/search pages, and
    results with no real title. A single posting ON Indeed / Rozee /
    Glassdoor / LinkedIn Jobs is kept — only the search pages go.
    """
    title = (result.get("title") or "").strip()
    url = (result.get("url") or "").strip()
    parsed = urlparse(url) if url else None
    host = parsed.netloc.lower().replace("www.", "") if parsed else ""
    path = (parsed.path or "").lower() if parsed else ""
    if not title or len(title) < 8:
        return True
    if title.lower() == host or title.lower().rstrip("/") == host:
        return True  # title is just a domain, not a job
    if any(domain in (host + path) for domain in _SOCIAL_JOB_DOMAINS):
        return True
    if _LISTING_URL.search(url):
        return True
    if _LISTING_TITLE.search(title):
        return True
    return False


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


def _keywords_for_category(category):
    """Scoring keywords for one category; 'all' uses every category."""
    if category == "all":
        seen = {}
        for cat in JOB_CATEGORIES.values():
            for keyword, points, reason in cat["keywords"]:
                if keyword not in seen or points > seen[keyword][0]:
                    seen[keyword] = (points, reason)
        return BASE_KEYWORDS + [(k, v[0], v[1]) for k, v in seen.items()]
    cat = JOB_CATEGORIES.get(category or "ai", JOB_CATEGORIES["ai"])
    return BASE_KEYWORDS + cat["keywords"]


def score_job(title, summary, category="ai"):
    """Score 0-100 and list short match reasons. Pure function, testable."""
    text = f"{title or ''} {summary or ''}".lower()
    score = 0
    reasons = []
    for keyword, points, reason in _keywords_for_category(category):
        if keyword in text:
            score += points
            reasons.append(reason)
    for pattern, penalty, reason in SENIOR_PENALTIES:
        if re.search(pattern, text):
            score -= penalty
            reasons.append(reason)
    # Another country and no Pakistan/remote marker: penalise, do not drop.
    # Word boundaries matter: "usa" must not match "usable".
    if any(re.search(r"\b" + re.escape(country) + r"\b", text) for country in OTHER_COUNTRIES) and not any(
        marker in text for marker in _LOCAL_MARKERS
    ):
        score -= 15
        reasons.append("Check location — may not be Pakistan/remote")
    return max(0, min(100, score)), reasons


def parse_job_result(result, category="ai"):
    """Turn one Tavily result into a job dict (unscored fields filled in)."""
    title = result.get("title", "") or ""
    url = result.get("url", "") or ""
    summary = (result.get("content", "") or "")[:400]
    text = f"{title} {summary}"
    score, reasons = score_job(title, summary, category)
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
        "category": category,
    }


def rank_jobs(jobs, category="ai"):
    """Re-score every job and sort best first. Pure function, testable."""
    ranked = []
    for job in jobs:
        job = dict(job)
        score, reasons = score_job(
            job.get("title", ""), job.get("summary", ""), job.get("category", category)
        )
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


def load_sample_jobs(category="ai"):
    """Return the 3 sample jobs, scored and sorted, labelled SAMPLE.

    The samples are AI jobs, so they only appear for the AI and All
    categories — other categories in demo mode return no jobs.
    """
    if category not in ("ai", "all"):
        return []
    data = _load_json(SAMPLE_JOBS_FILE, {"jobs": []})
    jobs = []
    for item in data.get("jobs", []):
        job = dict(item)
        job["sample"] = True
        job.setdefault("status", "new")
        job.setdefault("found_date", str(date.today()))
        job.setdefault("category", "ai")
        jobs.append(job)
    return rank_jobs(jobs, "ai")


def load_jobs(category="ai"):
    """Saved (live) jobs from jobs.json, best first, filtered by category."""
    jobs = _load_json(_jobs_file(), [])
    if category and category != "all":
        jobs = [j for j in jobs if j.get("category", "ai") == category]
    return rank_jobs(jobs, category or "ai")


def save_jobs(jobs):
    _save_json(_jobs_file(), jobs)


def get_job(job_id):
    for job in load_jobs("all"):
        if job.get("id") == job_id:
            return job
    for job in load_sample_jobs("all"):
        if job.get("id") == job_id:
            return job
    return None


def update_job_status(job_id, status):
    """Set a job's status (new / saved / applied / closed). Returns job or None."""
    if status not in JOB_STATUSES:
        raise ValueError(f"status must be one of {sorted(JOB_STATUSES)}")
    jobs = _load_json(_jobs_file(), [])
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


def search_tavily_jobs(api_key, max_results=10, category="ai"):
    """Search Tavily for jobs in one category. Raises on error (caller decides).

    max_results=10 per query: a Tavily basic search costs 1 credit
    per API call NO MATTER what max_results is, so asking for 10
    results instead of 5 costs no extra credits — it just returns
    more jobs per call. 5 queries x 10 = up to 50 raw results per
    category (before the junk filter and the best-30 cap).

    "all" searches AI + Software + Hardware (3 queries each, 9 calls)
    so one refresh covers the whole CS field.
    """
    if requests is None:
        raise ImportError("requests is not installed - run: pip install -r requirements.txt")
    if category == "all":
        queries = []
        for cat in ("ai", "software", "hardware"):
            queries.extend(
                (q, cat) for q in JOB_CATEGORIES[cat]["queries"][:3]
            )
    else:
        cat = JOB_CATEGORIES.get(category or "ai", JOB_CATEGORIES["ai"])
        queries = [(q, category or "ai") for q in cat["queries"]]
    jobs = []
    # Run the Tavily queries in PARALLEL, not one by one. Before this
    # fix they ran sequentially with a 30s timeout each, so the first
    # search in a new category (e.g. Hardware) could take 2-3 minutes
    # after a cold backend start — while the page showed grey boxes
    # that looked like endless loading. 4 workers, 15s per query.
    from concurrent.futures import ThreadPoolExecutor

    def _search_one(query_cat):
        query, query_category = query_cat
        try:
            response = requests.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "search_depth": "basic",
                    "time_range": "month",
                    "max_results": max_results,
                },
                timeout=15,
            )
            response.raise_for_status()
            raw = response.json().get("results", [])
            # Drop junk BEFORE scoring: Instagram/Facebook posts and
            # job-board listing pages are not job postings.
            kept = [r for r in raw if not _is_junk_job(r)]
            dropped = len(raw) - len(kept)
            if dropped:
                print(f"Tavily job search '{query}': dropped {dropped} junk result(s).")
            parsed = [parse_job_result(r, query_category) for r in kept]
            if not parsed and raw:
                # Never return empty just because the filter was strict:
                # keep the single best-scored raw result as a fallback.
                best = max(
                    (parse_job_result(r, query_category) for r in raw),
                    key=lambda j: j["match_score"],
                )
                print(f"Tavily job search '{query}': filter left nothing, kept best raw result.")
                parsed = [best]
            return parsed
        except Exception as error:  # noqa: BLE001 - one bad query must not kill the run
            print(f"Tavily job search failed for '{query}': {error}")
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        for found in pool.map(_search_one, queries):
            jobs.extend(found)
    return rank_jobs(dedupe_jobs(jobs), category or "ai")


def refresh_jobs(api_key, category="ai", force=False):
    """Run a live Tavily search and merge new jobs into jobs.json (dedupe by URL).

    Cached for 6 hours (see agent/cache.py): inside that window a
    refresh returns the SAVED jobs WITHOUT calling Tavily at all
    (cached=True, new_count=0), so hammering Refresh no longer burns
    Tavily credits for the same answers. Pass force=True ("Refresh
    anyway") to search live anyway.

    Returns {"jobs", "cached", "new_count", "last_refresh",
    "refreshed_at"}. new_count counts only genuinely new URLs — a
    job that fell out of the best-30 cap is not "new" again when
    Tavily returns it later, because its URL is in the seen memory.
    """
    category = category or "ai"
    if not force and is_fresh("jobs", category):
        last = get_last_refresh("jobs", category)
        return {
            "jobs": load_jobs(category),
            "cached": True,
            "new_count": 0,
            "last_refresh": last,
            "refreshed_at": last,
        }
    fresh = search_tavily_jobs(api_key, category=category)
    existing = _load_json(_jobs_file(), [])
    by_url = {_normalize_url(j.get("url", "")): j for j in existing if j.get("url")}
    # Genuinely new = URL never seen before (not just "not in the
    # current jobs.json", which only keeps the best 30).
    seen = seen_urls("jobs", category)
    fresh_keys = [_normalize_url(j.get("url", "")) for j in fresh]
    new_count = sum(1 for key in fresh_keys if key and key not in seen)
    for job in fresh:
        key = _normalize_url(job.get("url", ""))
        if key in by_url:
            # Keep the user's status; refresh the score and summary.
            kept = by_url[key]
            kept["match_score"] = job["match_score"]
            kept["match_reasons"] = job["match_reasons"]
            kept["summary"] = job["summary"] or kept.get("summary", "")
            kept["salary"] = job["salary"] or kept.get("salary", "")
            kept["category"] = job.get("category", kept.get("category", "ai"))
        else:
            existing.append(job)
    # "All" refreshes can find many jobs — keep the file to the best 30.
    existing = rank_jobs(existing, category or "ai")[:30]
    save_jobs(existing)
    # Remember every URL seen, including ones already saved (their
    # first refresh predates the cache, so they may not be in memory yet).
    remember_seen_urls(
        "jobs",
        category,
        fresh_keys + [_normalize_url(j.get("url", "")) for j in existing],
    )
    last = mark_refreshed("jobs", category)
    return {
        "jobs": load_jobs(category),
        "cached": False,
        "new_count": new_count,
        "last_refresh": last,
        "refreshed_at": last,
    }


def get_jobs(demo=False, api_key=None, refresh=False, category="ai"):
    """Jobs for the frontend. Demo / no key -> sample jobs, never live-looking."""
    if demo or not api_key:
        return load_sample_jobs(category or "ai"), True
    if refresh:
        result = refresh_jobs(api_key, category or "ai")
        return result["jobs"], False
    return load_jobs(category or "ai"), False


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


def _call_with_timeout(fn, timeout_seconds):
    """Run fn() in a thread and wait at most timeout_seconds for it.

    google-genai's generate_content has no reliable per-call timeout
    in the installed version, and a 503/overload can make one call
    hang for minutes — that was the "Writing…" for 5 minutes, then a
    generic backend error. The thread is a daemon, so a hung call
    cannot block the server; the caller just moves on to the template.
    Returns (True, result) or (False, error).
    """
    box = {}

    def _run():
        try:
            box["result"] = fn()
        except Exception as error:  # noqa: BLE001 - reported to the caller
            box["error"] = error

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    thread.join(timeout_seconds)
    if thread.is_alive():
        return False, TimeoutError(f"Gemini call timed out after {timeout_seconds}s")
    if "error" in box:
        return False, box["error"]
    return True, box.get("result")


# One Gemini model gets 20 seconds; the whole cover letter gets 45.
# After that the offline template answers — a slow AI must never
# leave the user staring at "Writing…" for 5 minutes.
GEMINI_CALL_TIMEOUT_SECONDS = 20
GEMINI_TOTAL_TIMEOUT_SECONDS = 45
GEMINI_MAX_MODELS = 2


def generate_cover_letter(job, profile, api_key=None, model=None):
    """Generate a tailored cover-letter draft for one job.

    Tries at most 2 Gemini models, 20 seconds each, 45 seconds total.
    If Gemini is slow or fails, the offline template is returned as a
    SUCCESSFUL result (model "offline-template"), never as an error.
    Returns (letter_text, model_used).
    """
    first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
    models_to_try = models_to_try[:GEMINI_MAX_MODELS]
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
            "My education: I recently COMPLETED my B.S. in Computer Science, "
            "University of the Punjab, Lahore, 2022-2026. "
            "Do NOT say I am currently pursuing or studying — I have completed my degree. "
            "My skills: Python, RAG, LLM backends, LangChain, Gemini, Flask, Scikit-learn, n8n, CrewAI, Docker, Git.\n"
            "End with these exact lines:\n"
            "Portfolio: https://muhammad-ali-ai.vercel.app/\n"
            "GitHub: https://github.com/M-bit22\n"
            "LinkedIn: https://www.linkedin.com/in/muhammad-ali-1ba826348/\n"
            "Best regards,\nMuhammad Ali Waqas\nmuhammadali.work2314@gmail.com | Lahore, Pakistan"
        )
        deadline = time.monotonic() + GEMINI_TOTAL_TIMEOUT_SECONDS
        last_error = None
        for try_model in models_to_try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            call_timeout = min(GEMINI_CALL_TIMEOUT_SECONDS, remaining)
            ok, result = _call_with_timeout(
                lambda m=try_model: client.models.generate_content(
                    model=m, contents=prompt
                ),
                call_timeout,
            )
            if not ok:
                last_error = result
                print(f"Gemini cover letter {try_model} failed: {result}")
                continue
            text = (result.text or "").strip()
            if text:
                if try_model != first_model:
                    print(f"Gemini: {first_model} was busy, used {try_model} instead.")
                return text, try_model
        print(f"Gemini cover letter failed on all models, using offline template: {last_error}")
        return _template_cover_letter(job, profile), "offline-template"
    except Exception as error:  # noqa: BLE001 - fall back to the safe template
        print(f"Gemini cover letter failed, using offline template: {error}")
        return _template_cover_letter(job, profile), "offline-template"
