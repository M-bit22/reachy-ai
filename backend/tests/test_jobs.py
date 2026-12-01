"""Job Radar tests: match scoring, dedupe, status persistence, cover letter."""
import agent.jobs as jobs
from agent.jobs import (
    _template_cover_letter,
    dedupe_jobs,
    load_sample_jobs,
    score_job,
    update_job_status,
)

PROFILE = {
    "projects": [
        {"name": "CryptoInsight", "summary": "RAG chatbot over 827+ news articles."},
        {"name": "TruthLens", "summary": "Fake-news classifier, 98.7% accuracy on 7,765 articles."},
    ]
}


def test_junior_rag_job_scores_higher_than_senior_job():
    junior_score, junior_reasons = score_job(
        "Junior AI Engineer",
        "Junior role building RAG chatbots with Python and LangChain, remote, Lahore.",
    )
    senior_score, senior_reasons = score_job(
        "Senior AI Engineer",
        "Senior role, 5+ years experience required, Python and machine learning.",
    )
    assert junior_score > senior_score
    assert junior_score >= 50
    assert "Junior role" in junior_reasons
    assert "Mentions RAG" in junior_reasons
    assert any("5+ years" in r for r in senior_reasons)


def test_dedupe_by_url_ignores_tracking_params_and_slash():
    base = {
        "title": "Junior AI Engineer",
        "url": "https://example.com/jobs/123",
        "summary": "Python RAG junior role.",
        "match_score": 60,
    }
    duplicate = dict(base, url="https://example.com/jobs/123/?utm_source=rozee")
    other = dict(base, url="https://example.com/jobs/456", match_score=40)
    merged = dedupe_jobs([base, duplicate, other])
    assert len(merged) == 2
    urls = {j["url"] for j in merged}
    assert "https://example.com/jobs/123" in urls
    assert "https://example.com/jobs/456" in urls


def test_status_update_persists_to_jobs_file(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "JOBS_FILE", str(tmp_path / "jobs.json"))
    job = {
        "id": "abc123",
        "title": "Junior AI Engineer",
        "company": "Test Co",
        "url": "https://example.com/jobs/1",
        "summary": "Python junior role.",
        "match_score": 50,
        "match_reasons": [],
        "status": "new",
        "sample": False,
    }
    jobs.save_jobs([job])
    updated = update_job_status("abc123", "applied")
    assert updated is not None
    assert updated["status"] == "applied"
    # Read the file back: the status must have been saved, not just in memory.
    from agent.store import _load_json

    saved = _load_json(str(tmp_path / "jobs.json"), [])
    assert saved[0]["status"] == "applied"
    assert update_job_status("missing-id", "saved") is None


def test_sample_jobs_are_labelled_and_adaptive_first():
    sample = load_sample_jobs()
    assert len(sample) == 3
    assert all(j["sample"] is True for j in sample)
    assert sample[0]["company"] == "Adaptive Teams"
    assert sample[0]["match_score"] >= sample[-1]["match_score"]
    closed = next(j for j in sample if j["company"].startswith("Ad Astra"))
    assert closed["status"] == "closed"


def test_offline_cover_letter_names_job_and_real_project():
    job = {
        "title": "Junior AI Agent Builder",
        "company": "Adaptive Teams",
        "summary": "Build AI agents with Python and n8n.",
    }
    letter = _template_cover_letter(job, PROFILE)
    assert "Junior AI Agent Builder" in letter
    assert "Adaptive Teams" in letter
    assert "CryptoInsight" in letter
    assert "https://muhammad-ali-ai.vercel.app/" in letter
    assert "muhammadali.work2314@gmail.com" in letter
    # About 200 words — not a one-liner, not an essay.
    assert 120 <= len(letter.split()) <= 350


def test_hardware_job_scores_without_rag():
    # A hardware job must not score 0 just because it never mentions RAG.
    score, reasons = score_job(
        "Junior Embedded Engineer",
        "Junior role, embedded systems, firmware, microcontroller, IoT, Lahore.",
        category="hardware",
    )
    assert score >= 50
    assert "Mentions embedded" in reasons
    assert "Mentions firmware" in reasons


def test_software_job_scores_with_its_own_keywords():
    score, reasons = score_job(
        "Junior Software Engineer",
        "Junior full-stack developer, JavaScript, React, Node.js, remote.",
        category="software",
    )
    assert score >= 50
    assert "Mentions JavaScript" in reasons


def test_category_all_uses_every_category_keywords():
    hardware_score, _ = score_job(
        "Junior Embedded Engineer",
        "Junior embedded firmware IoT role, Lahore.",
        category="all",
    )
    assert hardware_score >= 50
    ai_score, _ = score_job(
        "Junior AI Engineer",
        "Junior RAG chatbot role with Python, remote.",
        category="all",
    )
    assert ai_score >= 50


def test_cover_letter_timeout_returns_template_fast():
    """A hanging Gemini call must not hang the request — the template answers."""
    import time

    from agent.jobs import _call_with_timeout, generate_cover_letter

    started = time.monotonic()
    ok, result = _call_with_timeout(lambda: time.sleep(5), 1)
    assert ok is False
    assert time.monotonic() - started < 3
    # No API key at all: the offline template answers immediately.
    letter, model = generate_cover_letter(
        {"title": "Junior AI Engineer", "company": "Test Co", "summary": "Python RAG role."},
        PROFILE,
        api_key=None,
    )
    assert model == "offline-template"
    assert "recently completed" in letter
    assert "currently pursuing" not in letter


# --- Junk-result filter (Piece C) ---------------------------------------

def test_instagram_job_result_is_junk():
    from agent.jobs import _is_junk_job

    assert _is_junk_job(
        {
            "title": "Human Capital HR Solutions on Instagram: \"WE'RE HIRING\"",
            "url": "https://www.instagram.com/p/abc123/",
        }
    )
    assert _is_junk_job(
        {
            "title": "Corvit Systems Lahore on Instagram: \"SOC Analyst training\"",
            "url": "https://instagram.com/corvit/p/xyz/",
        }
    )


def test_indeed_listing_page_is_junk():
    from agent.jobs import _is_junk_job

    assert _is_junk_job(
        {
            "title": "17 Iot Engineer Jobs - 30 November, 2026 | Indeed Pakistan",
            "url": "https://pk.indeed.com/jobs?q=iot+engineer",
        }
    )
    assert _is_junk_job(
        {
            "title": "25+ Entry Level Data Analyst Jobs, Employment in Lahore",
            "url": "https://www.indeed.com/jobs?q=data+analyst&l=Lahore",
        }
    )


def test_single_job_posting_is_kept_even_on_indeed_or_rozee():
    from agent.jobs import _is_junk_job

    # A single posting ON a job board is fine — only search pages are junk.
    assert not _is_junk_job(
        {
            "title": "Junior AI Engineer at Elexoft",
            "url": "https://www.indeed.com/viewjob?jk=abc123",
        }
    )
    assert not _is_junk_job(
        {
            "title": "Junior AI Agent Builder at Adaptive Teams",
            "url": "https://adaptiveteams.teamtailor.com/jobs/7361744-junior-ai-agent-builder",
        }
    )


def test_remote_jobs_listing_page_is_junk():
    from agent.jobs import _is_junk_job

    # Found live 2026-12-02 as the top Cybersecurity result: a listing
    # page, not one job. A real posting never ends with "Jobs".
    assert _is_junk_job(
        {
            "title": "Flexible Junior Cybersecurity Remote Jobs",
            "url": "https://example.com/jobs/cybersecurity",
        }
    )
    assert not _is_junk_job(
        {
            "title": "Junior Cybersecurity Analyst at SecureCo",
            "url": "https://example.com/jobs/soc-analyst",
        }
    )


def test_japan_job_is_penalised_but_kept():
    japan_score, japan_reasons = score_job(
        "Junior AI Engineer",
        "Junior AI engineer in Japan, Python, machine learning.",
    )
    remote_score, _ = score_job(
        "Junior AI Engineer",
        "Junior AI engineer, remote, Python, machine learning.",
    )
    assert japan_score < remote_score
    assert any("Check location" in r for r in japan_reasons)
    assert japan_score > 0  # penalised, not dropped


def test_search_tavily_jobs_filters_junk_results(monkeypatch):
    import agent.jobs as jobs

    class _FakeResponse:
        def __init__(self, results):
            self._results = results

        def raise_for_status(self):
            return None

        def json(self):
            return {"results": self._results}

    class _FakeRequests:
        def post(self, url, json=None, timeout=None):
            return _FakeResponse(
                [
                    {
                        "title": "Human Capital HR Solutions on Instagram: \"WE'RE HIRING\"",
                        "url": "https://www.instagram.com/p/abc/",
                        "content": "We are hiring!",
                    },
                    {
                        "title": "17 Iot Engineer Jobs - 30 November, 2026 | Indeed Pakistan",
                        "url": "https://pk.indeed.com/jobs?q=iot",
                        "content": "17 IoT Engineer Jobs in Pakistan.",
                    },
                    {
                        "title": "Junior Embedded Engineer at PiRails",
                        "url": "https://pirails.example.com/jobs/embedded-1",
                        "content": "Junior embedded engineer, firmware, microcontroller, IoT, Lahore.",
                    },
                ]
            )

    monkeypatch.setattr(jobs, "requests", _FakeRequests())
    found = jobs.search_tavily_jobs("fake-key", category="hardware")
    titles = [j["title"] for j in found]
    assert titles == ["Junior Embedded Engineer at PiRails"]
    assert all("instagram" not in j["url"] for j in found)
