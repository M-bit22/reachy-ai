"""Shared refresh cache + seen-URL memory for CareerReach AI.

Why this exists: every Refresh click and every page load called
Tavily again, even minutes after the last one — and Tavily returned
the same answers. That burned Tavily credits for nothing, and it is
why the user kept seeing the same 9 jobs after every refresh.

Now each kind+category remembers two things:

- When it was last refreshed. Jobs and trends are "fresh" for 6
  hours after a live refresh. Inside that window a refresh returns
  the saved data with cached=True and makes NO Tavily call. A second
  click while fresh ("Refresh anyway") forces a live search.
- Which URLs it has already seen. seen_urls remembers every job URL
  ever returned, so new_count only counts genuinely new listings —
  a job that fell out of the best-30 cap is not "new" again when
  Tavily returns it later.

Storage: cache_meta.json (and trends_cache.json for the trend
payloads) live in the user's own data folder via resolve_file() —
the same per-user isolation as jobs.json, so one user's cache never
leaks into another's. The cache lives in the same ephemeral data
dir as jobs, so a FastAPI Cloud restart still wipes it; the next
refresh then just searches live once and rebuilds the cache.
"""
import os
from datetime import date, datetime, timezone

from agent.store import DATA_DIR, _load_json, _save_json, resolve_file

# Fresh for 6 hours after a live refresh. Easy to change here.
JOBS_CACHE_TTL_SECONDS = 6 * 60 * 60
TRENDS_CACHE_TTL_SECONDS = 6 * 60 * 60
CACHE_TTL_SECONDS = {"jobs": JOBS_CACHE_TTL_SECONDS, "trends": TRENDS_CACHE_TTL_SECONDS}

CACHE_META_FILE = os.path.join(DATA_DIR, "cache_meta.json")
TRENDS_CACHE_FILE = os.path.join(DATA_DIR, "trends_cache.json")


def _meta_file():
    """cache_meta.json for the current request (user folder, or the
    shared file in legacy mode — tests monkeypatch CACHE_META_FILE)."""
    return resolve_file("cache_meta.json", CACHE_META_FILE)


def _trends_cache_file():
    """trends_cache.json for the current request (same pattern)."""
    return resolve_file("trends_cache.json", TRENDS_CACHE_FILE)


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(value):
    """Parse an ISO timestamp; naive values are read as UTC. None when bad."""
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def load_meta():
    """Whole cache_meta.json: {kind: {category: {last_refresh, seen_urls}}}."""
    data = _load_json(_meta_file(), {})
    return data if isinstance(data, dict) else {}


def save_meta(meta):
    _save_json(_meta_file(), meta)


def get_record(kind, category):
    """The {last_refresh, seen_urls} record for one kind+category, or {}."""
    return load_meta().get(kind, {}).get(category or "ai", {})


def get_last_refresh(kind, category):
    """ISO timestamp of the last live refresh, or None when never refreshed."""
    return get_record(kind, category).get("last_refresh")


def is_fresh(kind, category, max_age_seconds=None):
    """True when a live refresh happened within the TTL (default 6h)."""
    if max_age_seconds is None:
        max_age_seconds = CACHE_TTL_SECONDS.get(kind, JOBS_CACHE_TTL_SECONDS)
    last = _parse_iso(get_last_refresh(kind, category))
    if last is None:
        return False
    age = (datetime.now(timezone.utc) - last).total_seconds()
    return 0 <= age < max_age_seconds


def mark_refreshed(kind, category):
    """Record a live refresh right now. Returns the ISO timestamp saved."""
    meta = load_meta()
    record = meta.setdefault(kind, {}).setdefault(category or "ai", {})
    record["last_refresh"] = _now_iso()
    record.setdefault("seen_urls", {})
    save_meta(meta)
    return record["last_refresh"]


def seen_urls(kind, category):
    """Normalized URLs this kind+category has ever seen (the memory)."""
    return set(get_record(kind, category).get("seen_urls", {}).keys())


def remember_seen_urls(kind, category, normalized_urls):
    """Record normalized URLs as seen, with today's date as first_seen.

    Returns how many of them were genuinely new (not in the memory
    before this call). Callers pass URLs already normalized with
    agent.jobs._normalize_url — this module stays a dumb store and
    does not import jobs (jobs imports this module).
    """
    meta = load_meta()
    record = meta.setdefault(kind, {}).setdefault(category or "ai", {})
    seen = record.setdefault("seen_urls", {})
    today = date.today().isoformat()
    new_count = 0
    for url in normalized_urls or []:
        if not url:
            continue
        if url not in seen:
            seen[url] = today
            new_count += 1
    save_meta(meta)
    return new_count


def load_trends_cache(category):
    """Stored trends for one category: {"refreshed_at", "trends"} or None."""
    data = _load_json(_trends_cache_file(), {})
    if not isinstance(data, dict):
        return None
    entry = data.get(category or "ai")
    if not entry or not entry.get("trends"):
        return None
    return entry


def save_trends_cache(category, trends):
    """Store computed trends for one category. Returns the entry saved."""
    data = _load_json(_trends_cache_file(), {})
    if not isinstance(data, dict):
        data = {}
    entry = {"refreshed_at": _now_iso(), "trends": trends}
    data[category or "ai"] = entry
    _save_json(_trends_cache_file(), data)
    return entry
