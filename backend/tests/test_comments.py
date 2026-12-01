"""Comment Drafts tests: question detection, intent order, offline replies, timeout."""
import sys
import time
import types

from agent.comments import analyse_recruiter_post, generate_comments
from agent.writer import _call_with_timeout, generate_post

PROFILE = {
    "projects": [
        {"name": "CryptoInsight", "summary": "RAG chatbot over 827+ news articles."},
        {"name": "University Policy Q&A", "summary": "RAG over rulebook PDFs."},
    ]
}

QUESTION_POST = (
    "We are hiring junior AI engineers who can ship real products, not just demos. "
    "In our team, the first thing we check is whether the candidate has tested "
    "their work with real data. What do you think matters most when you are "
    "starting out in AI?"
)

NETSOL_POST = (
    "I have successfully completed my AI/ML Trainee program at NetSol "
    "Technologies Pakistan. I am grateful to HR Amir Raza for the opportunity, "
    "and to my mentors Sir Ali Raqib and Sir Haris Riaz for their guidance. "
    "I learned so much during this journey."
)


def test_question_post_is_detected_and_question_extracted():
    analysis = analyse_recruiter_post(QUESTION_POST)
    assert analysis["is_question"] is True
    assert "What do you think matters most" in analysis["question"]
    assert analysis["question"].endswith("?")
    assert "Answer the question directly" in analysis["suggested_approach"]


def test_non_question_post_is_not_a_question():
    analysis = analyse_recruiter_post(NETSOL_POST)
    assert analysis["is_question"] is False
    assert analysis["question"] == ""


def test_celebration_is_detected_before_advice():
    # The NetSol post contains "learn" (an ADVICE word) but it is a
    # celebration -- the old order labelled it "advice" and generated
    # demo/evals comments for it.
    analysis = analyse_recruiter_post(NETSOL_POST)
    assert analysis["intent"] == "celebration"


def test_generate_comments_with_only_post_text_returns_three():
    result = generate_comments(post_text=QUESTION_POST, profile=PROFILE)
    assert len(result["comments"]) == 3
    assert result["analysis"]["is_question"] is True
    # Offline replies ANSWER the question -- no congratulations, no generic line.
    assert "Congratulations" not in result["comments"][0]
    assert any(
        c.startswith("Good question") or c.startswith("In my experience") or c.startswith("I would say")
        for c in result["comments"]
    )


def test_generate_comments_celebration_post_congratulates():
    result = generate_comments(post_text=NETSOL_POST, profile=PROFILE)
    assert result["analysis"]["intent"] == "celebration"
    assert len(result["comments"]) == 3
    assert any("Congrat" in c for c in result["comments"])


def test_writer_timeout_helper_returns_fast_on_hang():
    started = time.monotonic()
    ok, _result = _call_with_timeout(lambda: time.sleep(5), 1)
    assert ok is False
    assert time.monotonic() - started < 3


def test_generate_post_with_hanging_gemini_returns_template_fast(monkeypatch):
    """A Gemini call that hangs 10s must not hang the draft: the template answers."""
    import agent.writer as writer

    class _FakeResponse:
        text = "This should never be returned."

    class _FakeModels:
        def generate_content(self, model, contents):
            time.sleep(10)
            return _FakeResponse()

    class _FakeClient:
        def __init__(self, api_key=None):
            self.models = _FakeModels()

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = _FakeClient
    fake_google = types.ModuleType("google")
    fake_google.genai = fake_genai
    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setattr(writer, "GEMINI_CALL_TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(writer, "GEMINI_TOTAL_TIMEOUT_SECONDS", 2)

    started = time.monotonic()
    text = generate_post(
        {"title": "Test trend", "summary": "Test summary.", "sources": []},
        PROFILE,
        api_key="fake-key",
    )
    elapsed = time.monotonic() - started
    assert elapsed < 8, f"generate_post took {elapsed:.1f}s — the timeout did not work"
    assert "I have been seeing this a lot" in text  # offline template
    assert "This should never be returned" not in text
