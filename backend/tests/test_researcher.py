"""Researcher tests: junk-trend filter — a trend must be an article, not a job ad."""
import agent.researcher as researcher
from agent.researcher import _is_junk_trend, search_tavily


def test_job_listing_trend_is_junk():
    assert _is_junk_trend(
        {
            "title": "Junior React / Node.js Developer - 0 to 2 years of experience",
            "url": "https://example.com/jobs/react-dev",
        }
    )
    assert _is_junk_trend(
        {
            "title": "17 AI Jobs in Lahore - Apply Now",
            "url": "https://example.com/jobs",
        }
    )


def test_job_ad_at_company_remote_is_junk():
    # The exact case found live 2026-12-02: a SheCodes job ad topped
    # Software trends with score 70.
    assert _is_junk_trend(
        {
            "title": "Full Stack Developer (node.js) at Delta Capita (Remote)",
            "url": "https://shecodes.io/jobs/full-stack-developer",
        }
    )
    assert _is_junk_trend(
        {
            "title": "Junior AI Engineer at Acme (Hybrid)",
            "url": "https://example.com/careers/ai-engineer",
        }
    )
    # But a real article about remote work is kept.
    assert not _is_junk_trend(
        {
            "title": "How remote teams ship AI products in 2026",
            "url": "https://example.com/blog/remote-ai-teams",
        }
    )


def test_github_topics_page_is_junk():
    assert _is_junk_trend(
        {
            "title": "devtools · GitHub Topics · GitHub",
            "url": "https://github.com/topics/devtools",
        }
    )


def test_social_trend_is_junk():
    assert _is_junk_trend(
        {
            "title": "AI agents are the future!",
            "url": "https://www.instagram.com/p/abc123/",
        }
    )


def test_real_article_trend_is_kept():
    assert not _is_junk_trend(
        {
            "title": "Why Your AI Agent Passes Every Evaluation While Failing In Production",
            "url": "https://example.com/blog/ai-agent-evals",
        }
    )
    assert not _is_junk_trend(
        {
            "title": "Agentic RAG Explained: AI Agents Meet RAG in 2026",
            "url": "https://example.com/guides/agentic-rag",
        }
    )


def test_search_tavily_filters_junk_trends(monkeypatch):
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
                        "title": "Junior React / Node.js Developer - 0 to 2 years of experience",
                        "url": "https://example.com/jobs/react-dev",
                        "content": "We are hiring a junior React developer.",
                    },
                    {
                        "title": "devtools · GitHub Topics · GitHub",
                        "url": "https://github.com/topics/devtools",
                        "content": "A list of devtools repositories.",
                    },
                    {
                        "title": "How Embedded IoT Development Secures Devices",
                        "url": "https://example.com/blog/embedded-iot-security",
                        "content": "Embedded IoT devices need security by design.",
                    },
                ]
            )

    monkeypatch.setattr(researcher, "requests", _FakeRequests())
    trends = search_tavily("embedded systems IoT news", "fake-key")
    assert [t["title"] for t in trends] == ["How Embedded IoT Development Secures Devices"]
