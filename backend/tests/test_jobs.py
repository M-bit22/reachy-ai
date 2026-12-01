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
