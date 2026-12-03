"""Per-user API keys for CareerReach AI.

The problem this solves: until now the Tavily and Gemini keys lived
only in the server .env, so EVERY user who signed up burned the
owner's credits — every Generate and Refresh spent his Tavily
credits and his Gemini quota. Now each account can paste its own
free keys (Settings, or the welcome popup on first visit).

Where the keys live: one small file per account,
<base>/users/<user_id>/api_keys.json, reached through
agent.store.resolve_file — the same per-user isolation as drafts,
jobs and cover letters. A user with no keys simply falls back to
the shared server keys from .env, exactly as before, so nothing
breaks for people who never paste a key.

Rules, kept in this module so every caller agrees:
- A user's own key always wins over the server key.
- Key values are NEVER logged and NEVER returned by the API — the
  status endpoint only says whether a key is set (plus, at most,
  its last 4 characters, masked, so the user can tell which key it
  is).
- The file is per-user: one account's keys never leak into another
  account's requests.
"""
import os

from agent import store

KEYS_FILENAME = "api_keys.json"
DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"


def _keys_file(user_id=None):
    """Full path of the keys file for one user (or the shared legacy
    file when no user is given and no request user is set)."""
    if user_id:
        return os.path.join(store.user_data_dir(user_id), KEYS_FILENAME)
    return store.resolve_file(
        KEYS_FILENAME, os.path.join(store._base_data_dir(), KEYS_FILENAME)
    )


def _clean(value):
    """A key with the surrounding whitespace removed, or ""."""
    return (value or "").strip() if isinstance(value, str) else ""


def load_user_keys(user_id=None):
    """The saved keys for one user: {tavily_api_key, gemini_api_key,
    gemini_model}. Missing file (or a bad one) means all empty — the
    caller then falls back to the server keys."""
    raw = store._load_json(_keys_file(user_id), {})
    if not isinstance(raw, dict):
        return {"tavily_api_key": "", "gemini_api_key": "", "gemini_model": ""}
    return {
        "tavily_api_key": _clean(raw.get("tavily_api_key")),
        "gemini_api_key": _clean(raw.get("gemini_api_key")),
        "gemini_model": _clean(raw.get("gemini_model")),
    }


def save_user_keys(user_id, tavily_api_key=None, gemini_api_key=None, gemini_model=None):
    """Save (or clear) one user's keys, merging with what is already
    saved. Per field: None = leave it alone, "" = clear it, any
    other string = save it. Returns the saved keys."""
    keys = load_user_keys(user_id)
    if tavily_api_key is not None:
        keys["tavily_api_key"] = _clean(tavily_api_key)
    if gemini_api_key is not None:
        keys["gemini_api_key"] = _clean(gemini_api_key)
    if gemini_model is not None:
        keys["gemini_model"] = _clean(gemini_model)
    store._save_json(_keys_file(user_id), keys)
    return keys


def clear_user_keys(user_id=None):
    """Remove one user's keys entirely (the file is deleted)."""
    path = _keys_file(user_id)
    if os.path.exists(path):
        os.remove(path)


def mask_key(key):
    """What the API may show of a key: only its last 4 characters,
    masked. "" when there is no key."""
    key = _clean(key)
    return f"••••{key[-4:]}" if key else ""


def resolve_keys(user_id=None):
    """The keys one request should actually use.

    A user's own key wins; when the user has no key, the shared
    server key from .env is used (the old behaviour). Returns
    {tavily_api_key, gemini_api_key, gemini_model, source} where
    source is "own" when at least one key is the user's own, else
    "shared". Keys are None (not "") when nothing is set anywhere.
    """
    own = load_user_keys(user_id)
    tavily = own["tavily_api_key"] or os.environ.get("TAVILY_API_KEY", "").strip() or None
    gemini = own["gemini_api_key"] or os.environ.get("GEMINI_API_KEY", "").strip() or None
    model = own["gemini_model"] or os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    source = "own" if (own["tavily_api_key"] or own["gemini_api_key"]) else "shared"
    return {
        "tavily_api_key": tavily,
        "gemini_api_key": gemini,
        "gemini_model": model,
        "source": source,
    }


def keys_status(user_id=None):
    """What the Settings page may show about one user's keys.

    Key values are NEVER in here — only whether each key is set,
    the model in use, which source is active, and (at most) the last
    4 characters of each key, masked."""
    own = load_user_keys(user_id)
    resolved = resolve_keys(user_id)
    return {
        "tavily_set": bool(own["tavily_api_key"]),
        "gemini_set": bool(own["gemini_api_key"]),
        "tavily_hint": mask_key(own["tavily_api_key"]),
        "gemini_hint": mask_key(own["gemini_api_key"]),
        "gemini_model": resolved["gemini_model"],
        "source": resolved["source"],
    }
