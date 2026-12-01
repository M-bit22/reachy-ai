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


def _relevance_score(title, summary):
    """0-60 points: keyword hits in title count double."""
    text = f"{title or ''} {summary or ''}".lower()
    title_text = (title or "").lower()
    score = 0
    for keyword in RELEVANCE_KEYWORDS:
        if keyword in title_text:
            score += 8
        elif keyword in text:
            score += 4
    return min(60, score)


def score_trend(trend):
    """Attach relevance/freshness scores. Returns the same dict."""
    published = _parse_date(trend.get("published_date") or trend.get("date"))
    relevance = _relevance_score(trend.get("title", ""), trend.get("summary", ""))
    freshness = _freshness_score(published)
    trend["published_date"] = published.isoformat() if published else None
    trend["relevance_score"] = relevance
    trend["freshness_score"] = freshness
    trend["score"] = relevance + freshness
    return trend


def rank_trends(trends):
    """Score every trend and sort best first. Pure function, testable."""
    scored = [score_trend(dict(t)) for t in trends]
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
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    trends = []
    for result in data.get("results", []):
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


def get_today_trends(demo=False, api_key=None):
    """Get today's trends, ranked. Demo mode or no key -> sample trends."""
    if demo or not api_key:
        return load_sample_trends()
    # A different query set each weekday, so tomorrow's trends are
    # not a copy of today's even when Tavily is sticky.
    queries = QUERY_SETS[date.today().weekday()]
    trends = []
    for query in queries:
        try:
            trends.extend(search_tavily(query, api_key, max_results=3))
        except Exception as error:  # noqa: BLE001 - live search must not crash the run
            print(f"Tavily search failed for '{query}': {error}")
    if not trends:
        print("No live results. Using sample trends instead.")
        return load_sample_trends()
    # Dedupe by URL, keep the best 6.
    seen_urls = set()
    unique = []
    for trend in rank_trends(trends):
        url = (trend.get("sources") or [{}])[0].get("url", "")
        if url and url in seen_urls:
            continue
        seen_urls.add(url)
        unique.append(trend)
    return unique[:6]
