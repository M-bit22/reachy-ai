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
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_data_dir():
    """Find the data folder.

    Locally the app runs from the repo root, so data/ lives at
    <repo>/data. On FastAPI Cloud the deploy root IS backend/, so
    the repo-root calculation points at "/" and data/ would become
    "/data" -- read-only, so save_draft() crashed and /api/workflow
    returned 500 ("Failed to fetch" in the frontend) even though
    /api/trends worked. Prefer <repo>/data when it exists, else
    use backend/data (shipped with the backend for cloud deploys).
    """
    for candidate in (
        os.path.join(ROOT, "data"),
        os.path.join(_BACKEND_DIR, "data"),
    ):
        if os.path.exists(os.path.join(candidate, "profile.json")):
            return candidate
    return os.path.join(_BACKEND_DIR, "data")


DATA_DIR = _resolve_data_dir()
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


def _normalize_project(project):
    """One project, stored with both key spellings so every consumer
    works: the writer/retrieval read name+summary+github, the setup
    form reads name+description+url."""
    summary = (project.get("summary") or project.get("description") or "").strip()
    link = (project.get("github") or project.get("url") or "").strip()
    return {
        "name": (project.get("name") or "").strip(),
        "summary": summary,
        "description": summary,
        "github": link,
        "url": link,
    }


def save_profile(profile):
    """Save the user's profile (name, headline, skills, projects...).

    Projects are normalised (see _normalize_project) and empty-named
    projects are dropped. Returns the saved profile."""
    profile = dict(profile or {})
    projects = [_normalize_project(p) for p in (profile.get("projects") or []) if isinstance(p, dict)]
    profile["projects"] = [p for p in projects if p["name"]]
    if isinstance(profile.get("skills"), str):
        profile["skills"] = [s.strip() for s in profile["skills"].split(",") if s.strip()]
    _save_json(PROFILE_FILE, profile)
    return profile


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
