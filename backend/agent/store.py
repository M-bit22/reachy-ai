"""Post-history store with dedup (Phase 2).

Drafts live in data/drafts.json at the repo root. A draft is a
duplicate when another draft has the same trend title AND the same
date -- that was the v1 History bug (the same trend saved twice
showed twice). save_draft() returns (draft, created_bool): when a
duplicate is found it returns the existing draft and created=False,
so the API can answer 409 instead of silently doubling the entry.
"""
import json
import os
import uuid
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(ROOT, "data")
DRAFTS_FILE = os.path.join(DATA_DIR, "drafts.json")
PROFILE_FILE = os.path.join(DATA_DIR, "profile.json")


def _load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_profile():
    return _load_json(PROFILE_FILE, {})


def load_drafts():
    return _load_json(DRAFTS_FILE, [])


def find_duplicate(trend_title, day=None):
    """Return the existing draft for this trend+date, or None."""
    day = day or str(date.today())
    for draft in load_drafts():
        if draft.get("trend") == trend_title and draft.get("date") == day:
            return draft
    return None


def save_draft(draft):
    """Save a draft, deduped by (trend, date). Returns (draft, created)."""
    existing = find_duplicate(draft.get("trend", ""), draft.get("date"))
    if existing:
        return existing, False
    draft = dict(draft)
    draft.setdefault("id", str(uuid.uuid4())[:8])
    draft.setdefault("date", str(date.today()))
    draft.setdefault("status", "draft")
    drafts = load_drafts()
    drafts.append(draft)
    _save_json(DRAFTS_FILE, drafts)
    return draft, True


def update_draft_status(draft_id, status):
    """Set a draft's status (draft / scheduled / posted). Returns draft or None."""
    allowed = {"draft", "approved", "scheduled", "posted"}
    if status not in allowed:
        raise ValueError(f"status must be one of {sorted(allowed)}")
    drafts = load_drafts()
    for draft in drafts:
        if draft.get("id") == draft_id:
            draft["status"] = status
            _save_json(DRAFTS_FILE, drafts)
            return draft
    return None


def get_draft(draft_id):
    for draft in load_drafts():
        if draft.get("id") == draft_id:
            return draft
    return None
