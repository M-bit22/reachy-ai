"""Workflow + API integration tests (Phases 3/5). Demo mode only -- no real APIs."""
import os

import agent.store as store
from agent.workflow import run_workflow

PROFILE = {
    "projects": [
        {"name": "CryptoInsight", "summary": "RAG chatbot over 827+ news articles."},
        {"name": "TruthLens", "summary": "Fake-news classifier, 98.7% accuracy on 7,765 articles."},
    ]
}
TREND = {
    "title": "AI agents are moving from demos to production evals",
    "summary": "More teams now judge an AI agent by its evals, error rate and cost.",
    "sources": [{"title": "MCP docs", "url": "https://modelcontextprotocol.io/"}],
    "sample": True,
    "score": 80,
}


def test_workflow_demo_mode_completes_all_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DRAFTS_FILE", str(tmp_path / "drafts.json"))
    result = run_workflow(dict(TREND), profile=PROFILE, demo=True)
    names = [s["name"] for s in result["steps"]]
    assert names == ["research", "write", "fact-check", "quality-eval", "revise", "ready"]
    assert result["check"]["passed"] is True
    assert result["quality"]["score"] >= 70
    assert result["draft"] is not None
    assert result["draft"]["status"] == "draft"


def test_workflow_refuses_duplicate_trend_same_day(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DRAFTS_FILE", str(tmp_path / "drafts.json"))
    first = run_workflow(dict(TREND), profile=PROFILE, demo=True)
    assert first["draft"] is not None
    second = run_workflow(dict(TREND), profile=PROFILE, demo=True)
    assert second["duplicate"] is True
    assert second["draft"] is None


def test_api_health_and_trends_demo():
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    assert client.get("/health").status_code == 200
    assert client.get("/api/trends").status_code == 401  # token required
    response = client.get("/api/trends?demo=true", headers={"X-Reach-Token": "dev-token-change-me"})
    assert response.status_code == 200
    body = response.json()
    assert body["demo"] is True
    assert body["sample"] is True
    assert len(body["trends"]) >= 1
    assert body["trends"][0]["sources"]
    assert "score" in body["trends"][0]
