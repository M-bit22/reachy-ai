"""Researcher: find live AI trends with Tavily (Phase 1).

Live mode: calls https://api.tavily.com/search with TAVILY_API_KEY.
Demo mode (no key, or demo=True): returns the SAMPLE trends in
data/sample_trends.json, clearly labelled SAMPLE. No fake news is
presented as real.

Ranking: each trend gets a relevance + freshness score (0-100).
Relevance = keyword overlap with AI-engineering topics.
Freshness = how recent the published date is (sample trends use the
date in sample_trends.json). Source URLs and published dates are
always preserved on the trend dict.
"""
import json
import os
import re
from datetime import date, datetime
from urllib.parse import urlparse

try:
    import requests
except ImportError:  # demo mode uses sample trends, no requests needed
    requests = None

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Same cloud-deploy fix as agent/store.py: locally data/ is at the
# repo root, on FastAPI Cloud the deploy root IS backend/, so the
# repo-root path would become "/data" and fail. Use backend/data
# when the repo-root data folder is not there.
for _candidate in (
    os.path.join(ROOT, "data"),
    os.path.join(_BACKEND_DIR, "data"),
):
    if os.path.exists(os.path.join(_candidate, "sample_trends.json")):
        SAMPLE_FILE = os.path.join(_candidate, "sample_trends.json")
        break
else:
    SAMPLE_FILE = os.path.join(_BACKEND_DIR, "data", "sample_trends.json")

DEFAULT_QUERIES = [
    "AI agents production evals 2026",
    "Model Context Protocol MCP adoption",
    "RAG citations trust AI answers",
]

# One query set per weekday, so each day asks Tavily different
# questions. Before this fix there were only 3 fixed queries and no
# date limit, so Tavily returned the same 6 best articles every day
# (GKAI 58, Benchmarks 46, MCP 42, ...) from 30 Nov to 1 Dec.
# Rotating queries + a 7-day limit is what makes trends actually new.
QUERY_SETS = [
    # Monday
    ["AI agents production evals 2026", "Model Context Protocol MCP adoption", "RAG citations trust AI answers"],
    # Tuesday
    ["AI agent testing evaluation news", "LLM applications production deployment", "retrieval augmented generation 2026"],
    # Wednesday
    ["AI coding agents tools developers", "MCP servers AI tools integration", "AI agent frameworks LangChain CrewAI"],
    # Thursday
    ["generative AI enterprise adoption", "LLM evaluation benchmarks 2026", "AI assistants workplace automation"],
    # Friday
    ["open source AI models news", "AI agent security guardrails", "vector databases embeddings search"],
    # Saturday
    ["AI engineering career skills", "prompt engineering best practices", "AI product launch news"],
    # Sunday
    ["AI research breakthroughs week", "small language models edge AI", "AI automation workflows n8n"],
]

# Topics that make a trend relevant to Muhammad Ali's LinkedIn audience.
RELEVANCE_KEYWORDS = [
    "ai agent", "agent", "eval", "evaluation", "production", "rag",
    "mcp", "model context protocol", "llm", "gemini", "langchain",
    "vector", "embedding", "testing", "citation", "trust", "automation",
    "n8n", "crewai", "prompt", "fine-tun", "openai", "anthropic",
]

# Trend categories. "ai" keeps the original query sets and keywords.
# Each category has 3 rotating query sets (weekday % 3), so each day
# asks different questions. "all" mixes AI + Software + Hardware.
TREND_CATEGORIES = {
    "ai": {
        "label": "AI",
        "keywords": RELEVANCE_KEYWORDS,
        "query_sets": QUERY_SETS,
    },
    "software": {
        "label": "Software",
        "keywords": [
            "software", "javascript", "typescript", "react", "node",
            "backend", "full-stack", "web", "api", "database", "git",
            "developer", "programming", "code", "framework",
        ],
        "query_sets": [
            ["software engineering best practices 2026", "JavaScript TypeScript frameworks news", "backend development APIs news"],
            ["web development trends 2026", "React Node.js developer tools", "open source software projects"],
            ["software architecture design patterns", "developer productivity tools AI", "programming languages news"],
        ],
    },
    "hardware": {
        "label": "Hardware",
        "keywords": [
            "hardware", "embedded", "iot", "firmware", "microcontroller",
            "pcb", "fpga", "robotics", "electronics", "chip", "sensor",
            "raspberry pi", "arduino", "verilog",
        ],
        "query_sets": [
            ["embedded systems IoT news", "hardware engineering trends 2026", "microcontroller firmware development"],
            ["robotics news 2026", "FPGA Verilog hardware design", "IoT devices smart hardware"],
            ["electronics PCB design news", "Raspberry Pi Arduino projects", "chip semiconductor news"],
        ],
    },
}

TREND_CATEGORY_LABELS = {"all": "All", **{k: v["label"] for k, v in TREND_CATEGORIES.items()}}


def _parse_date(value):
    """Parse an ISO date string (YYYY-MM-DD or full timestamp) to a date."""
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    text = str(value)[:10]
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def _freshness_score(published):
    """0-40 points: today = 40, each day older loses 2, floor 0."""
    if not published:
        return 10  # unknown date: neutral, not zero
    age_days = (date.today() - published).days
    if age_days < 0:
        age_days = 0
    return max(0, 40 - 2 * age_days)


def _relevance_score(title, summary, keywords=None):
    """0-60 points: keyword hits in title count double."""
    keywords = keywords or RELEVANCE_KEYWORDS
    text = f"{title or ''} {summary or ''}".lower()
    title_text = (title or "").lower()
    score = 0
    for keyword in keywords:
        if keyword in title_text:
            score += 8
        elif keyword in text:
            score += 4
    return min(60, score)


def score_trend(trend, category="ai"):
    """Attach relevance/freshness scores. Returns the same dict."""
    if category == "all":
        keywords = (
            TREND_CATEGORIES["ai"]["keywords"]
            + TREND_CATEGORIES["software"]["keywords"]
            + TREND_CATEGORIES["hardware"]["keywords"]
        )
    else:
        cat = TREND_CATEGORIES.get(category or "ai", TREND_CATEGORIES["ai"])
        keywords = cat["keywords"]
    published = _parse_date(trend.get("published_date") or trend.get("date"))
    relevance = _relevance_score(trend.get("title", ""), trend.get("summary", ""), keywords)
    freshness = _freshness_score(published)
    trend["published_date"] = published.isoformat() if published else None
    trend["relevance_score"] = relevance
    trend["freshness_score"] = freshness
    trend["score"] = relevance + freshness
    return trend


def rank_trends(trends, category="ai"):
    """Score every trend and sort best first. Pure function, testable."""
    scored = [score_trend(dict(t), category) for t in trends]
    scored.sort(key=lambda t: t["score"], reverse=True)
    return scored


def load_sample_trends():
    """Return the sample trends from data/sample_trends.json."""
    with open(SAMPLE_FILE, encoding="utf-8") as f:
        data = json.load(f)
    default_date = data.get("date", "2026-11-30")
    trends = []
    for item in data.get("trends", []):
        trends.append(
            {
                "title": item["title"],
                "summary": item["summary"],
                "sources": item.get("sources", []),
                "published_date": item.get("published_date", default_date),
                "sample": True,
            }
        )
    return rank_trends(trends)


# Domains that are never a trend article: social posts, videos, code hosting.
_SOCIAL_TREND_DOMAINS = (
    "instagram.com",
    "facebook.com",
    "tiktok.com",
    "youtube.com",
    "x.com",
    "twitter.com",
    "linkedin.com/posts",
    "linkedin.com/feed",
)

# Job boards are never a trend article: anything from them is a job
# ad or a listing page, not news. (A single posting ON a job board
# is still a valid JOB — this list is only for trends.)
_JOB_BOARD_DOMAINS = (
    "shecodes.io",
    "indeed.com",
    "rozee.pk",
    "glassdoor.com",
    "ziprecruiter.com",
    "bayt.com",
    "bebee.com",
    "himalayas.app",
    "dailyremote.com",
    "naukri.com",
    "linkedin.com/jobs",
    "theladders.com",
    "jobgether.com",
    "instahyre.com",
    "internearn.com",
    "jobleads.com",
)

# A trend must look like an article / guide / news, not a job ad or a
# listing page. Tavily sometimes returns those for "career" queries.
_JOB_LISTING_TITLE = re.compile(
    r"(\b\d+\+?\s+[\w\s\-/]{0,50}?\bjobs\b"
    r"|\bjobs?\s+in\b|\bjob\s+search\b|\bbrowse\s+jobs\b|\bfind\s+jobs\b"
    r"|\bdeveloper\b.*\b\d+\s*(to|-)\s*\d+\s*years?\b.*\bexperience\b"
    r"|\b\d+\s*(to|-)\s*\d+\s*years?\s+of\s+experience\b"
    r"|\bhiring\b.*\bdeveloper\b.*\bexperience\b"
    # "Full Stack Developer (node.js) at Delta Capita (Remote)" — a job
    # ad in the form "<Role> at <Company> (Remote/Hybrid/Full-time)".
    # A real article never looks like that.
    r"|\b(developer|engineer|designer|analyst|manager|intern|trainee|consultant|architect)\b.{0,60}\bat\b.{0,40}\((remote|hybrid|on-site|onsite|full-time|part-time)\)"
    r"|\((remote|hybrid|on-site|onsite)\)\s*$"
    r"|\bremote\s+job\b|\bfull[- ]time\s+job\b|\bapply\s+now\b|\bwe'?re\s+hiring\b"
    r"|\b\d+\s+remote\s+jobs\b)",
    re.IGNORECASE,
)
_LISTING_URL = re.compile(r"(/jobs\?|/search|/jobs-in-|/topics\b|/job-search)", re.IGNORECASE)


def _is_junk_trend(result):
    """True when a Tavily result is not a trend article at all.

    Drops social-media posts, job ads / listing pages ("Junior React
    Developer - 0 to 2 years of experience"), GitHub topics pages,
    and results with no real title. A real article or guide is kept.
    """
    title = (result.get("title") or "").strip()
    url = (result.get("url") or "").strip()
    host = urlparse(url).netloc.lower().replace("www.", "") if url else ""
    if not title or len(title) < 8:
        return True
    if title.lower() == host or title.lower().rstrip("/") == host:
        return True  # title is just a domain, not an article
    if any(domain in (host + urlparse(url).path.lower()) for domain in _SOCIAL_TREND_DOMAINS):
        return True
    if host == "github.com" and "/topics" in urlparse(url).path:
        return True
    if any(domain in (host + urlparse(url).path.lower()) for domain in _JOB_BOARD_DOMAINS):
        return True
    if _LISTING_URL.search(url):
        return True
    if _JOB_LISTING_TITLE.search(title):
        return True
    return False


def search_tavily(query, api_key, max_results=5):
    """Search Tavily and return a list of trend dicts. Raises on error."""
    if requests is None:
        raise ImportError("requests is not installed - run: pip install -r requirements.txt")
    response = requests.post(
        "https://api.tavily.com/search",
        json={
            "api_key": api_key,
            "query": query,
            "search_depth": "basic",
            # Only articles from the last 7 days — without this Tavily
            # returns the most relevant articles ever, not today's news.
            "time_range": "week",
            "max_results": max_results,
        },
        timeout=15,
    )
    response.raise_for_status()
    data = response.json()
    trends = []
    for result in data.get("results", []):
        if _is_junk_trend(result):
            continue
        trends.append(
            {
                "title": result.get("title", query),
                "summary": result.get("content", "")[:400],
                "sources": [
                    {
                        "title": result.get("title", ""),
                        "url": result.get("url", ""),
                    }
                ],
                # Tavily returns published_date when available.
                "published_date": result.get("published_date"),
                "sample": False,
            }
        )
    return trends


def _get_today_trends_cached(demo=False, api_key=None, category="ai", force=False):
    """Live search (or cache hit) for today's trends.

    Returns (trends, cached): cached=True means the trends came from
    trends_cache.json with NO Tavily call — the category was refreshed
    within the last 6 hours (see agent/cache.py). The stored trends
    are re-scored on load, so freshness reflects today, not the day
    they were fetched. Demo mode and the sample fallback are never
    cached as live trends.
    """
    if demo or not api_key:
        return load_sample_trends(), False
    category = category or "ai"
    if not force:
        from agent.cache import is_fresh, load_trends_cache

        if is_fresh("trends", category):
            entry = load_trends_cache(category)
            if entry:
                return rank_trends(entry["trends"], category)[:6], True
    if category == "all":
        query_sets = [
            QUERY_SETS[date.today().weekday()],
            TREND_CATEGORIES["software"]["query_sets"][date.today().weekday() % 3],
            TREND_CATEGORIES["hardware"]["query_sets"][date.today().weekday() % 3],
        ]
        queries = [q for qs in query_sets for q in qs[:2]]
    else:
        cat = TREND_CATEGORIES.get(category or "ai", TREND_CATEGORIES["ai"])
        queries = cat["query_sets"][date.today().weekday() % len(cat["query_sets"])]
        keywords = cat["keywords"]
    trends = []
    # Run the queries in PARALLEL with a 15s timeout each (see
    # search_tavily). Sequentially they could take 3 x 30s = 90s and
    # stall the whole /api/workflow request behind Tavily.
    from concurrent.futures import ThreadPoolExecutor

    def _search_one(query):
        try:
            return search_tavily(query, api_key, max_results=3)
        except Exception as error:  # noqa: BLE001 - live search must not crash the run
            print(f"Tavily search failed for '{query}': {error}")
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        for found in pool.map(_search_one, queries):
            trends.extend(found)
    if not trends:
        print("No live results. Using sample trends instead.")
        return load_sample_trends(), False
    # Dedupe by URL, keep the best 6.
    seen_urls = set()
    unique = []
    for trend in rank_trends(trends, category or "ai"):
        url = (trend.get("sources") or [{}])[0].get("url", "")
        if url and url in seen_urls:
            continue
        seen_urls.add(url)
        unique.append(trend)
    unique = unique[:6]
    # Remember this search for 6 hours: the next load / refresh in
    # that window returns these trends with no Tavily call.
    from agent.cache import mark_refreshed, save_trends_cache

    save_trends_cache(category, unique)
    mark_refreshed("trends", category)
    return unique, False


def get_today_trends(demo=False, api_key=None, category="ai", force=False):
    """Get today's trends, ranked. Demo mode or no key -> sample trends.

    Category picks the query sets: "ai" keeps the original 7 weekday
    sets; "software" and "hardware" rotate 3 sets by weekday % 3;
    "all" mixes one set from each category. force=True skips the
    6-hour cache and searches Tavily live.
    """
    trends, _cached = _get_today_trends_cached(
        demo=demo, api_key=api_key, category=category, force=force
    )
    return trends


def get_today_trends_result(demo=False, api_key=None, category="ai", force=False):
    """Same as get_today_trends, plus cached/last_refresh for the API.

    The frontend reads "cached" to say "Already fresh" instead of
    pretending a new search happened, and "last_refresh" to show
    when the trends were last fetched live.
    """
    from agent.cache import get_last_refresh

    trends, cached = _get_today_trends_cached(
        demo=demo, api_key=api_key, category=category, force=force
    )
    return {
        "trends": trends,
        "cached": cached,
        "last_refresh": get_last_refresh("trends", category or "ai"),
    }
