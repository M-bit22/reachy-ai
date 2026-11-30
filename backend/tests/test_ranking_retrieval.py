"""Ranking + retrieval + store-dedup tests (Phases 1/2)."""
from agent.researcher import rank_trends
from agent.retrieval import retrieve_projects
from agent.store import find_duplicate, save_draft

PROJECTS = [
    {"name": "CryptoInsight", "summary": "RAG chatbot over news articles, Gemini embeddings, MongoDB Atlas Vector Search."},
    {"name": "TruthLens", "summary": "Fake-news classifier, Scikit-learn, 98.7% accuracy."},
    {"name": "FinWise AI", "summary": "Finance assistant, 3-stage LLM pipeline."},
]


def test_ranking_orders_relevant_and_fresh_first():
    trends = [
        {"title": "Cats are cute", "summary": "Pets today.", "sources": [], "published_date": "2026-11-30"},
        {"title": "AI agents need production evals", "summary": "RAG and MCP testing in production.", "sources": [], "published_date": "2026-11-30"},
        {"title": "AI agents need production evals", "summary": "Old news.", "sources": [], "published_date": "2026-01-01"},
    ]
    ranked = rank_trends(trends)
    assert ranked[0]["title"] == "AI agents need production evals"
    assert ranked[0]["freshness_score"] > ranked[2]["freshness_score"]
    assert ranked[0]["score"] >= ranked[1]["score"]


def test_ranking_preserves_source_url_and_date():
    trends = [
        {
            "title": "RAG answers need citations",
            "summary": "Trust needs sources.",
            "sources": [{"title": "Docs", "url": "https://example.com/rag"}],
            "published_date": "2026-11-29",
        }
    ]
    ranked = rank_trends(trends)
    assert ranked[0]["sources"][0]["url"] == "https://example.com/rag"
    assert ranked[0]["published_date"] == "2026-11-29"


def test_retrieval_finds_rag_project_for_rag_query():
    results = retrieve_projects("RAG chatbot with vector search and citations", PROJECTS)
    assert results
    assert results[0]["project"]["name"] == "CryptoInsight"
    assert results[0]["method"] == "keyword-tfidf"


def test_retrieval_returns_empty_when_nothing_matches():
    results = retrieve_projects("underwater basket weaving", PROJECTS)
    assert results == []


def test_store_dedupe_same_trend_same_day(tmp_path, monkeypatch):
    import agent.store as store

    monkeypatch.setattr(store, "DRAFTS_FILE", str(tmp_path / "drafts.json"))
    draft = {"trend": "Test trend", "text": "Hello world, this is a test draft.", "date": "2026-11-30", "status": "draft"}
    saved, created = save_draft(draft)
    assert created is True
    saved2, created2 = save_draft(draft)
    assert created2 is False
    assert saved2["id"] == saved["id"]
    assert find_duplicate("Test trend", "2026-11-30") is not None
