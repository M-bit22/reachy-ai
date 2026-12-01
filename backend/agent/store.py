"""Post-history store with dedup (Phase 2).

Drafts live in data/drafts.json at the repo root. A draft is a
duplicate when another draft has the same trend title AND the same
date -- that was the v1 History bug (the same trend saved twice
showed twice). save_draft() returns (draft, created_bool): when a
duplicate is found it returns the existing draft and created=False,
so the API can answer 409 instead of silently doubling the entry.
"""
import contextvars
import json
import os
import uuid
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Which user the current request belongs to. Set by the auth
# dependency in main.py (from a JWT), cleared after the request.
# Legacy X-Reach-Token requests have no user, so this stays None
# and the old shared data folder is used, exactly as before.
_current_user_id = contextvars.ContextVar("careerreach_user_id", default=None)


def set_current_user(user_id):
    """Set the user for the current request (or None for legacy mode)."""
    _current_user_id.set(user_id)


def get_current_user():
    """The user id for the current request, or None in legacy mode."""
    return _current_user_id.get()


def _base_data_dir():
    """The shared data folder: <repo>/data locally, backend/data on
    FastAPI Cloud (see the note on _resolve_data_dir below)."""
    for candidate in (
        os.path.join(ROOT, "data"),
        os.path.join(_BACKEND_DIR, "data"),
    ):
        if os.path.exists(os.path.join(candidate, "profile.json")):
            return candidate
    return os.path.join(_BACKEND_DIR, "data")


def user_data_dir(user_id):
    """One user's own data folder: <base>/users/<user_id>. Created
    on demand, so each account's drafts, jobs, letters, performance
    and profile live separately from every other user's."""
    path = os.path.join(_base_data_dir(), "users", user_id)
    os.makedirs(path, exist_ok=True)
    return path


def _resolve_data_dir():
    """Find the data folder for the current request.

    With a logged-in user, this is that user's own folder
    (<base>/users/<id>). Without one (legacy token, local dev, CLI),
    it is the shared folder: locally the app runs from the repo root,
    so data/ lives at <repo>/data. On FastAPI Cloud the deploy root
    IS backend/, so the repo-root calculation points at "/" and data/
    would become "/data" -- read-only, so save_draft() crashed and
    /api/workflow returned 500 ("Failed to fetch" in the frontend)
    even though /api/trends worked. Prefer <repo>/data when it
    exists, else use backend/data (shipped with the backend for
    cloud deploys).
    """
    user_id = get_current_user()
    if user_id:
        return user_data_dir(user_id)
    return _base_data_dir()


def resolve_file(filename, legacy_path):
    """Full path of one data file for the current request.

    With a logged-in user it lives in that user's own folder.
    Without one it is `legacy_path` — the module-level constant the
    caller already computed (and that tests monkeypatch to a tmp
    folder), so legacy behaviour is unchanged.
    """
    user_id = get_current_user()
    if user_id:
        return os.path.join(user_data_dir(user_id), filename)
    return legacy_path


DATA_DIR = _resolve_data_dir()
DRAFTS_FILE = os.path.join(DATA_DIR, "drafts.json")
PROFILE_FILE = os.path.join(DATA_DIR, "profile.json")


def _drafts_file():
    return resolve_file("drafts.json", DRAFTS_FILE)


def _profile_file():
    return resolve_file("profile.json", PROFILE_FILE)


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
    return _load_json(_profile_file(), {})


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
    _save_json(_profile_file(), profile)
    return profile


def load_drafts():
    return _load_json(_drafts_file(), [])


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
    _save_json(_drafts_file(), drafts)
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
            _save_json(_drafts_file(), drafts)
            return draft
    return None


def get_draft(draft_id):
    for draft in load_drafts():
        if draft.get("id") == draft_id:
            return draft
    return None
