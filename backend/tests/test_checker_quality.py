"""Checker + quality-eval tests (Phases 2/3)."""
from agent.checker import check_draft
from agent.quality import evaluate_draft

PROFILE = {
    "projects": [
        {"name": "CryptoInsight", "summary": "RAG chatbot over 827+ news articles."},
        {"name": "TruthLens", "summary": "Fake-news classifier, 98.7% accuracy on 7,765 articles."},
    ]
}
SOURCES = [{"title": "Guide", "url": "https://example.com/guide"}]

GOOD = (
    "Production evals matter more than demos. In CryptoInsight, a RAG chatbot "
    "over news articles, I learned that a demo that works once is not a product. "
    "Testing and clear sources are what make it real. "
    "How are you testing your AI agents before production?"
)


def test_checker_passes_real_draft():
    result = check_draft(GOOD, SOURCES, PROFILE)
    assert result["passed"] is True
    assert result["issues"] == []


def test_checker_flags_fake_employment():
    result = check_draft("I work at Google and my team at Google ships AI.", SOURCES, PROFILE)
    assert result["passed"] is False
    assert any("Fake employment" in i for i in result["issues"])


def test_checker_flags_unsourced_percentage():
    result = check_draft("Our accuracy grew by 99% last month, trust me.", SOURCES, PROFILE)
    assert result["passed"] is False
    assert any("99%" in i for i in result["issues"])


def test_checker_requires_sources():
    result = check_draft(GOOD, [], PROFILE)
    assert result["passed"] is False
    assert any("No sources" in i for i in result["issues"])


def test_quality_good_draft_scores_70_plus():
    result = evaluate_draft(GOOD, SOURCES, PROFILE)
    assert result["score"] >= 70
    assert result["grade"] == "good"
    assert result["breakdown"]["real_project"] == 20
    assert result["breakdown"]["question"] == 15


def test_quality_bad_draft_scores_below_70():
    result = evaluate_draft("AI is cool.", [], PROFILE)
    assert result["score"] < 70
    assert result["grade"] in ("needs_revision", "poor")
    assert result["issues"]
