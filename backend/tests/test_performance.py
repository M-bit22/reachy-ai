"""Post Performance Tracker tests: add/load, engagement math, summary, update, delete."""
import pytest

import agent.performance as performance
from agent.performance import (
    add_record,
    delete_record,
    engagement,
    load_records,
    summary,
    update_record,
)


def _use_tmp_file(tmp_path, monkeypatch):
    monkeypatch.setattr(performance, "PERFORMANCE_FILE", str(tmp_path / "performance.json"))


def test_add_then_load_returns_the_record(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    saved = add_record(
        {
            "title": "AI agents need production evals",
            "posted_date": "2026-12-01",
            "views": 120,
            "likes": 10,
            "comments": 3,
            "reposts": 1,
            "link": "https://www.linkedin.com/posts/example",
            "notes": "Posted at 9am",
        }
    )
    assert saved["id"]  # 8-char id is generated
    assert len(saved["id"]) == 8
    records = load_records()
    assert len(records) == 1
    assert records[0]["title"] == "AI agents need production evals"
    assert records[0]["views"] == 120
    assert records[0]["link"].startswith("https://www.linkedin.com")


def test_load_returns_newest_first(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    add_record({"title": "Old post", "posted_date": "2026-11-28", "views": 50})
    add_record({"title": "New post", "posted_date": "2026-12-01", "views": 80})
    assert [r["title"] for r in load_records()] == ["New post", "Old post"]


def test_engagement_is_zero_when_views_is_zero():
    assert engagement({"views": 0, "likes": 10, "comments": 5, "reposts": 2}) == 0.0
    assert engagement({"views": 0, "likes": 0, "comments": 0, "reposts": 0}) == 0.0
    assert engagement({}) == 0.0


def test_engagement_math():
    # (5 likes + 2 comments + 1 repost) / 100 views = 8.0%
    assert engagement({"views": 100, "likes": 5, "comments": 2, "reposts": 1}) == 8.0
    assert engagement({"views": 200, "likes": 3, "comments": 0, "reposts": 0}) == 1.5


def test_summary_picks_the_right_best_posts(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    add_record({"title": "Many views, low rate", "posted_date": "2026-12-01", "views": 1000, "likes": 10, "comments": 0, "reposts": 0})
    add_record({"title": "Few views, high rate", "posted_date": "2026-12-02", "views": 100, "likes": 20, "comments": 5, "reposts": 5})
    result = summary(load_records())
    assert result["total_posts"] == 2
    assert result["total_views"] == 1100
    assert result["total_likes"] == 30
    assert result["total_comments"] == 5
    assert result["avg_views"] == 550
    # Best by views is the 1000-view post; best by engagement is the
    # 30%-engagement post, not the one with more views.
    assert result["best_by_views"]["title"] == "Many views, low rate"
    assert result["best_by_engagement"]["title"] == "Few views, high rate"


def test_summary_on_empty_list():
    result = summary([])
    assert result["total_posts"] == 0
    assert result["total_views"] == 0
    assert result["avg_views"] == 0
    assert result["avg_engagement"] == 0.0
    assert result["best_by_views"] is None
    assert result["best_by_engagement"] is None


def test_update_changes_numbers(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    saved = add_record({"title": "Draft post", "posted_date": "2026-12-01", "views": 10, "likes": 1})
    updated = update_record(saved["id"], {"views": 250, "likes": 15, "comments": 4})
    assert updated is not None
    assert updated["views"] == 250
    assert updated["likes"] == 15
    assert updated["comments"] == 4
    assert updated["title"] == "Draft post"  # title is untouched
    assert load_records()[0]["views"] == 250
    assert update_record("missing-id", {"views": 1}) is None


def test_delete_removes_it(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    first = add_record({"title": "First", "posted_date": "2026-12-01"})
    add_record({"title": "Second", "posted_date": "2026-12-02"})
    assert delete_record(first["id"]) is True
    assert len(load_records()) == 1
    assert load_records()[0]["title"] == "Second"
    assert delete_record(first["id"]) is False  # already gone


def test_add_without_title_or_date_raises(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        add_record({"posted_date": "2026-12-01", "views": 10})
    with pytest.raises(ValueError):
        add_record({"title": "No date", "views": 10})
    with pytest.raises(ValueError):
        add_record({"title": "   ", "posted_date": "2026-12-01"})
    assert load_records() == []  # nothing was saved


def test_title_is_derived_from_pasted_post(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    saved = add_record(
        {
            "post_text": "\nAI agents need production evals, not just demos\n\nShipping an agent is different from building a demo.",
            "posted_date": "2026-12-01",
            "views": 50,
        }
    )
    assert saved["title"] == "AI agents need production evals, not just demos"
    assert saved["post_text"].startswith("AI agents need production evals")
    assert load_records()[0]["title"] == saved["title"]


def test_long_first_line_is_truncated_to_80_chars(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    long_line = "A" * 120
    saved = add_record(
        {"post_text": f"{long_line}\nSecond line.", "posted_date": "2026-12-01"}
    )
    assert saved["title"] == "A" * 80 + "…"
    assert len(saved["title"]) == 81


def test_add_with_neither_post_text_nor_title_raises(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    with pytest.raises(ValueError):
        add_record({"posted_date": "2026-12-01", "views": 10})
    with pytest.raises(ValueError):
        add_record({"post_text": "   \n  ", "posted_date": "2026-12-01"})
    assert load_records() == []  # nothing was saved
