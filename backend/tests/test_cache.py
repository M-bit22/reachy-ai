"""Cache + seen-URL memory tests: Refresh must not burn Tavily credits
for the same answers. All offline — Tavily is mocked, never called."""
import agent.cache as cache
import agent.jobs as jobs
import agent.researcher as researcher
from agent.jobs import parse_job_result, refresh_jobs
from agent.researcher import get_today_trends


def _fake_job(title, url):
    """A search_tavily_jobs-shaped job dict, built the same way as live code."""
    return parse_job_result(
        {"title": title, "url": url, "content": "Junior AI engineer, Python, RAG, remote, Lahore."},
        "ai",
    )


def _setup(tmp_path, monkeypatch):
    """Point jobs + cache files at a temp folder (same pattern as test_jobs.py)."""
    monkeypatch.setattr(jobs, "JOBS_FILE", str(tmp_path / "jobs.json"))
    monkeypatch.setattr(cache, "CACHE_META_FILE", str(tmp_path / "cache_meta.json"))
    monkeypatch.setattr(cache, "TRENDS_CACHE_FILE", str(tmp_path / "trends_cache.json"))


def _raise_if_called(*args, **kwargs):
    raise AssertionError("Tavily must NOT be called — the cache is fresh")


def test_fresh_cache_returns_saved_jobs_without_tavily(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    jobs.save_jobs([_fake_job("Junior AI Engineer at A", "https://example.com/jobs/1")])
    cache.mark_refreshed("jobs", "ai")
    monkeypatch.setattr(jobs, "search_tavily_jobs", _raise_if_called)

    result = refresh_jobs("fake-key", category="ai")

    assert result["cached"] is True
    assert result["new_count"] == 0
    assert result["last_refresh"] is not None
    assert [j["title"] for j in result["jobs"]] == ["Junior AI Engineer at A"]


def test_stale_cache_calls_tavily_and_counts_new_jobs(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    # Last refresh was 7 hours ago — older than the 6-hour cache.
    cache.save_meta(
        {"jobs": {"ai": {"last_refresh": "2026-01-01T00:00:00+00:00", "seen_urls": {}}}}
    )
    monkeypatch.setattr(
        jobs,
        "search_tavily_jobs",
        lambda api_key, category="ai": [_fake_job("Junior AI Engineer at B", "https://example.com/jobs/2")],
    )

    result = refresh_jobs("fake-key", category="ai")

    assert result["cached"] is False
    assert result["new_count"] == 1
    assert result["last_refresh"] is not None
    assert [j["title"] for j in result["jobs"]] == ["Junior AI Engineer at B"]


def test_force_bypasses_fresh_cache(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    cache.mark_refreshed("jobs", "ai")
    monkeypatch.setattr(
        jobs,
        "search_tavily_jobs",
        lambda api_key, category="ai": [_fake_job("Junior AI Engineer at C", "https://example.com/jobs/3")],
    )

    assert refresh_jobs("fake-key", category="ai")["cached"] is True
    forced = refresh_jobs("fake-key", category="ai", force=True)

    assert forced["cached"] is False
    assert forced["new_count"] == 1


def test_new_count_counts_only_unseen_urls_and_memory_survives(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    job_a = _fake_job("Junior AI Engineer at A", "https://example.com/jobs/1")
    job_b = _fake_job("Junior AI Engineer at B", "https://example.com/jobs/2")
    calls = {"search": lambda api_key, category="ai": [job_a]}
    monkeypatch.setattr(jobs, "search_tavily_jobs", lambda api_key, category="ai": calls["search"](api_key, category))

    first = refresh_jobs("fake-key", category="ai", force=True)
    assert first["new_count"] == 1

    # Second live search returns A again plus a new B: only B is new.
    calls["search"] = lambda api_key, category="ai": [job_a, job_b]
    second = refresh_jobs("fake-key", category="ai", force=True)
    assert second["new_count"] == 1
    assert {j["title"] for j in second["jobs"]} == {"Junior AI Engineer at A", "Junior AI Engineer at B"}

    # The seen memory survives across refreshes: a third search with
    # only A finds nothing new — A is not "new" again just because
    # it once fell out of the jobs file.
    calls["search"] = lambda api_key, category="ai": [job_a]
    third = refresh_jobs("fake-key", category="ai", force=True)
    assert third["new_count"] == 0
    seen = cache.seen_urls("jobs", "ai")
    assert "https://example.com/jobs/1" in seen
    assert "https://example.com/jobs/2" in seen


def test_is_fresh_uses_the_6_hour_ttl(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    assert cache.is_fresh("jobs", "ai") is False  # never refreshed
    cache.mark_refreshed("jobs", "ai")
    assert cache.is_fresh("jobs", "ai") is True
    assert cache.get_last_refresh("jobs", "ai") is not None
    # 7 hours ago is stale; 1 hour ago is fresh.
    cache.save_meta(
        {"jobs": {"ai": {"last_refresh": "2026-01-01T00:00:00+00:00", "seen_urls": {}}}}
    )
    assert cache.is_fresh("jobs", "ai") is False


def test_trends_cache_returns_stored_trends_without_tavily(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    stored = [
        {
            "title": "Cached trend: AI evals in production",
            "summary": "Stored yesterday, served from cache today.",
            "sources": [{"title": "Example", "url": "https://example.com/blog/ai-evals"}],
            "published_date": "2026-12-03",
            "sample": False,
        }
    ]
    cache.save_trends_cache("ai", stored)
    cache.mark_refreshed("trends", "ai")
    monkeypatch.setattr(researcher, "search_tavily", _raise_if_called)

    trends = get_today_trends(demo=False, api_key="fake-key", category="ai")

    assert [t["title"] for t in trends] == ["Cached trend: AI evals in production"]
    assert trends[0]["sample"] is False


def test_trends_stale_cache_calls_tavily_and_then_caches(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)

    class _FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "title": "Fresh trend: AI agents ship to production",
                        "url": "https://example.com/blog/ai-agents-prod",
                        "content": "AI agents are moving to production evals.",
                        "published_date": "2026-12-03",
                    }
                ]
            }

    class _FakeRequests:
        def post(self, url, json=None, timeout=None):
            return _FakeResponse()

    monkeypatch.setattr(researcher, "requests", _FakeRequests())

    # No cache yet: a live search happens and its result is stored.
    trends = get_today_trends(demo=False, api_key="fake-key", category="ai")
    assert [t["title"] for t in trends] == ["Fresh trend: AI agents ship to production"]
    assert cache.is_fresh("trends", "ai") is True
    assert cache.load_trends_cache("ai") is not None

    # Second call, same hour: Tavily must not be called again.
    monkeypatch.setattr(researcher, "search_tavily", _raise_if_called)
    again = get_today_trends(demo=False, api_key="fake-key", category="ai")
    assert [t["title"] for t in again] == ["Fresh trend: AI agents ship to production"]


def test_trends_force_bypasses_fresh_cache(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    cache.save_trends_cache(
        "ai",
        [
            {
                "title": "Old cached trend",
                "summary": "Stale.",
                "sources": [{"title": "Example", "url": "https://example.com/blog/old"}],
                "published_date": "2026-12-02",
                "sample": False,
            }
        ],
    )
    cache.mark_refreshed("trends", "ai")

    class _FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "title": "Brand new trend after force",
                        "url": "https://example.com/blog/brand-new",
                        "content": "Fresh AI news.",
                        "published_date": "2026-12-03",
                    }
                ]
            }

    class _FakeRequests:
        def post(self, url, json=None, timeout=None):
            return _FakeResponse()

    monkeypatch.setattr(researcher, "requests", _FakeRequests())

    cached = get_today_trends(demo=False, api_key="fake-key", category="ai")
    assert [t["title"] for t in cached] == ["Old cached trend"]
    forced = get_today_trends(demo=False, api_key="fake-key", category="ai", force=True)
    assert [t["title"] for t in forced] == ["Brand new trend after force"]
