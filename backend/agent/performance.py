"""Post Performance Tracker: what actually worked on LinkedIn.

Reachy has no connection to LinkedIn — it cannot see views or likes.
The honest fix is this tracker: after the user posts on LinkedIn, he
pastes the numbers from that post (views, likes, comments, reposts)
here, and the app shows totals, averages and which post did best.
"""
import os
import uuid

from agent.store import DATA_DIR, _load_json, _save_json, resolve_file

PERFORMANCE_FILE = os.path.join(DATA_DIR, "performance.json")


def _performance_file():
    """performance.json for the current request (own folder when
    logged in, shared file in legacy mode)."""
    return resolve_file("performance.json", PERFORMANCE_FILE)

_NUMBER_FIELDS = ("views", "likes", "comments", "reposts")


def _clean_number(value):
    """Coerce to an int >= 0. Bad input (text, negative, None) becomes 0."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, number)


def _derive_title(post_text):
    """Title from the pasted post: its first non-empty line, max 80 chars."""
    first_line = ""
    for line in str(post_text or "").splitlines():
        if line.strip():
            first_line = line.strip()
            break
    if len(first_line) > 80:
        return first_line[:80] + "…"
    return first_line


def _clean_record(raw):
    """Return a full record dict with defaults, or None if not a dict."""
    if not isinstance(raw, dict):
        return None
    return {
        "id": str(raw.get("id") or "")[:16],
        "draft_id": str(raw.get("draft_id") or ""),
        "title": str(raw.get("title") or "").strip(),
        "post_text": str(raw.get("post_text") or "").strip(),
        "posted_date": str(raw.get("posted_date") or "").strip(),
        "views": _clean_number(raw.get("views", 0)),
        "likes": _clean_number(raw.get("likes", 0)),
        "comments": _clean_number(raw.get("comments", 0)),
        "reposts": _clean_number(raw.get("reposts", 0)),
        "link": str(raw.get("link") or "").strip(),
        "notes": str(raw.get("notes") or "").strip(),
    }


def load_records():
    """All records, newest first (by posted_date desc)."""
    records = [_clean_record(r) for r in _load_json(_performance_file(), [])]
    records = [r for r in records if r is not None]
    records.sort(key=lambda r: (r["posted_date"], r["id"]), reverse=True)
    return records


def add_record(data):
    """Add a record. The title is derived from the pasted post text when
    no explicit title is given. Raises ValueError when there is neither
    a title nor post text, or when posted_date is missing."""
    record = _clean_record(data or {})
    if not record:
        raise ValueError("Title or post text is required.")
    if not record["title"]:
        record["title"] = _derive_title(record["post_text"])
    if not record["title"]:
        raise ValueError("Title or post text is required.")
    if not record["posted_date"]:
        raise ValueError("Posted date is required.")
    record["id"] = uuid.uuid4().hex[:8]
    records = load_records()
    records.append(record)
    _save_json(_performance_file(), records)
    return record


def update_record(record_id, data):
    """Update one record's fields. Returns the updated record, or None."""
    records = load_records()
    for record in records:
        if record["id"] == record_id:
            patch = _clean_record(data or {})
            if patch is None:
                return record
            # Only fields the user sent get updated; title/date stay
            # required, so an empty title or date in the patch is ignored.
            for field in ("draft_id", "link", "notes"):
                record[field] = patch[field]
            for field in _NUMBER_FIELDS:
                if field in (data or {}):
                    record[field] = patch[field]
            if "post_text" in (data or {}):
                record["post_text"] = patch["post_text"]
            if patch["title"]:
                record["title"] = patch["title"]
            elif "post_text" in (data or {}) and patch["post_text"]:
                # The pasted post changed and no new title was given:
                # re-derive the title from the new post text.
                record["title"] = _derive_title(patch["post_text"])
            if patch["posted_date"]:
                record["posted_date"] = patch["posted_date"]
            _save_json(_performance_file(), records)
            return record
    return None


def delete_record(record_id):
    """Delete one record. Returns True when something was deleted."""
    records = load_records()
    kept = [r for r in records if r["id"] != record_id]
    if len(kept) == len(records):
        return False
    _save_json(_performance_file(), kept)
    return True


def engagement(record):
    """Engagement % = (likes + comments + reposts) / views * 100, 1 decimal.

    0.0 when views is 0 — a post with no views has no engagement rate.
    """
    views = _clean_number((record or {}).get("views", 0))
    if views == 0:
        return 0.0
    interactions = (
        _clean_number(record.get("likes", 0))
        + _clean_number(record.get("comments", 0))
        + _clean_number(record.get("reposts", 0))
    )
    return round(interactions / views * 100, 1)


def summary(records):
    """Totals, averages and the best posts. Safe on an empty list."""
    records = list(records or [])
    total_views = sum(r.get("views", 0) for r in records)
    total_likes = sum(r.get("likes", 0) for r in records)
    total_comments = sum(r.get("comments", 0) for r in records)
    total_reposts = sum(r.get("reposts", 0) for r in records)
    count = len(records)
    with_views = [r for r in records if r.get("views", 0) > 0]
    return {
        "total_posts": count,
        "total_views": total_views,
        "total_likes": total_likes,
        "total_comments": total_comments,
        "total_reposts": total_reposts,
        "avg_views": round(total_views / count) if count else 0,
        "avg_engagement": round(
            sum(engagement(r) for r in records) / count, 1
        ) if count else 0.0,
        "best_by_views": max(records, key=lambda r: r.get("views", 0), default=None),
        "best_by_engagement": (
            max(with_views, key=engagement, default=None) if with_views else None
        ),
    }
