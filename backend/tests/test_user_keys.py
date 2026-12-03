"""Per-user API keys: save/load, isolation, resolution order, and
the /api/settings/keys endpoints.

The problem this solves: until now the Tavily and Gemini keys lived
only in the server .env, so every user who signed up quietly burned
the owner's credits. Now each account can paste its own free keys,
and the backend uses the user's key first, the server key second.

One rule is tested hard here: key values must NEVER leave the
server. The status endpoint only says whether a key is set (and, at
most, its last 4 characters, masked).
"""
import os

import agent.auth as auth
import agent.store as store
from agent.auth import register_user
from agent.store import set_current_user
from agent.user_keys import (
    clear_user_keys,
    keys_status,
    load_user_keys,
    resolve_keys,
    save_user_keys,
)


def _use_tmp_data(tmp_path, monkeypatch):
    """Point the shared data folder at a tmp dir, so no test ever
    touches the real backend/data (and the real users.json)."""
    base = str(tmp_path)
    monkeypatch.setattr(store, "_base_data_dir", lambda: base)
    # auth.py imported _base_data_dir into its own namespace, so
    # patch it there too — otherwise the first-user migration would
    # read (and copy) the REAL backend/data in tests.
    monkeypatch.setattr(auth, "_base_data_dir", lambda: base)
    monkeypatch.setattr(store, "DATA_DIR", base)
    monkeypatch.setattr(store, "DRAFTS_FILE", os.path.join(base, "drafts.json"))
    monkeypatch.setattr(store, "PROFILE_FILE", os.path.join(base, "profile.json"))
    monkeypatch.setattr(auth, "_users_file", lambda: os.path.join(base, "users.json"))
    # No server keys by default: each test sets the env it needs.
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)


def _client_and_user(tmp_path, monkeypatch, email="a@example.com"):
    """A TestClient plus one registered user and her Bearer headers."""
    _use_tmp_data(tmp_path, monkeypatch)
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    reg = client.post(
        "/api/auth/register",
        json={"email": email, "password": "secret123", "name": "User A"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}
    return client, headers, reg.json()["user"]


def test_save_load_round_trip(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("a@example.com", "secret123", "User A")
    saved = save_user_keys(
        user["id"],
        tavily_api_key="tvly-test-1111",
        gemini_api_key="gem-test-2222",
        gemini_model="gemini-3.8-flash",
    )
    assert saved["tavily_api_key"] == "tvly-test-1111"
    assert saved["gemini_api_key"] == "gem-test-2222"
    assert saved["gemini_model"] == "gemini-3.8-flash"
    assert load_user_keys(user["id"]) == saved
    # Stored in that user's own folder, never in the shared folder.
    assert os.path.exists(os.path.join(str(tmp_path), "users", user["id"], "api_keys.json"))
    assert not os.path.exists(os.path.join(str(tmp_path), "api_keys.json"))


def test_two_users_keys_isolated(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    a = register_user("a@example.com", "secret123", "User A")
    b = register_user("b@example.com", "secret123", "User B")
    save_user_keys(a["id"], tavily_api_key="tvly-aaaa")
    save_user_keys(b["id"], tavily_api_key="tvly-bbbb", gemini_api_key="gem-bbbb")
    assert load_user_keys(a["id"])["tavily_api_key"] == "tvly-aaaa"
    assert load_user_keys(a["id"])["gemini_api_key"] == ""
    assert load_user_keys(b["id"])["tavily_api_key"] == "tvly-bbbb"
    assert load_user_keys(b["id"])["gemini_api_key"] == "gem-bbbb"


def test_resolve_keys_user_beats_env(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-server")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-server")
    user = register_user("a@example.com", "secret123", "User A")
    # No own keys yet: the server keys, source "shared", default model.
    resolved = resolve_keys(user["id"])
    assert resolved["tavily_api_key"] == "tvly-server"
    assert resolved["gemini_api_key"] == "gem-server"
    assert resolved["gemini_model"] == "gemini-3.8-flash"
    assert resolved["source"] == "shared"
    # Her own Tavily key wins; Gemini still comes from the server.
    save_user_keys(user["id"], tavily_api_key="tvly-mine")
    resolved = resolve_keys(user["id"])
    assert resolved["tavily_api_key"] == "tvly-mine"
    assert resolved["gemini_api_key"] == "gem-server"
    assert resolved["source"] == "own"
    # Her own model wins too.
    save_user_keys(user["id"], gemini_model="gemini-3.5-flash-lite")
    assert resolve_keys(user["id"])["gemini_model"] == "gemini-3.5-flash-lite"


def test_resolve_keys_nothing_set(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("a@example.com", "secret123", "User A")
    resolved = resolve_keys(user["id"])
    assert resolved["tavily_api_key"] is None
    assert resolved["gemini_api_key"] is None
    assert resolved["gemini_model"] == "gemini-3.8-flash"
    assert resolved["source"] == "shared"


def test_clear_keys(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("a@example.com", "secret123", "User A")
    save_user_keys(user["id"], tavily_api_key="tvly-xxxx", gemini_api_key="gem-xxxx")
    clear_user_keys(user["id"])
    assert load_user_keys(user["id"]) == {
        "tavily_api_key": "",
        "gemini_api_key": "",
        "gemini_model": "",
    }
    assert not os.path.exists(os.path.join(str(tmp_path), "users", user["id"], "api_keys.json"))
    # Clearing twice is fine.
    clear_user_keys(user["id"])


def test_keys_status_never_returns_values(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("a@example.com", "secret123", "User A")
    assert keys_status(user["id"]) == {
        "tavily_set": False,
        "gemini_set": False,
        "tavily_hint": "",
        "gemini_hint": "",
        "gemini_model": "gemini-3.8-flash",
        "source": "shared",
    }
    save_user_keys(user["id"], tavily_api_key="tvly-test-1234", gemini_api_key="gem-test-5678")
    status = keys_status(user["id"])
    assert status["tavily_set"] is True
    assert status["gemini_set"] is True
    assert status["source"] == "own"
    # At most the last 4 characters, masked — never the key itself.
    assert status["tavily_hint"] == "••••1234"
    assert status["gemini_hint"] == "••••5678"
    assert "tvly-test-1234" not in str(status)
    assert "gem-test-5678" not in str(status)


def test_keys_endpoints(tmp_path, monkeypatch):
    client, headers, _user = _client_and_user(tmp_path, monkeypatch)
    # No token at all -> 401, same as every other endpoint.
    assert client.get("/api/settings/keys").status_code == 401
    assert client.put("/api/settings/keys", json={"tavily_api_key": "x"}).status_code == 401
    assert client.delete("/api/settings/keys").status_code == 401
    # Fresh account: nothing set, source shared.
    status = client.get("/api/settings/keys", headers=headers).json()
    assert status["tavily_set"] is False
    assert status["gemini_set"] is False
    assert status["source"] == "shared"
    # Save both keys.
    saved = client.put(
        "/api/settings/keys",
        headers=headers,
        json={"tavily_api_key": "tvly-test-1234", "gemini_api_key": "gem-test-5678"},
    ).json()
    assert saved["tavily_set"] is True
    assert saved["gemini_set"] is True
    assert saved["source"] == "own"
    assert saved["tavily_hint"] == "••••1234"
    assert saved["gemini_hint"] == "••••5678"
    # The key values must never appear anywhere in a response body.
    again = client.get("/api/settings/keys", headers=headers)
    assert "tvly-test-1234" not in again.text
    assert "gem-test-5678" not in again.text
    assert again.json()["tavily_hint"] == "••••1234"


def test_put_validation_blank_ignored_empty_clears(tmp_path, monkeypatch):
    client, headers, _user = _client_and_user(tmp_path, monkeypatch)
    client.put(
        "/api/settings/keys",
        headers=headers,
        json={"tavily_api_key": "tvly-keep-9999", "gemini_api_key": "gem-keep-8888"},
    )
    # Whitespace-only is ignored: both keys stay.
    status = client.put(
        "/api/settings/keys", headers=headers, json={"tavily_api_key": "   "}
    ).json()
    assert status["tavily_set"] is True
    assert status["gemini_set"] is True
    # Empty string clears only that key; the other survives.
    status = client.put(
        "/api/settings/keys", headers=headers, json={"tavily_api_key": ""}
    ).json()
    assert status["tavily_set"] is False
    assert status["gemini_set"] is True
    # Omitting a field leaves it alone (only the model changes here).
    status = client.put(
        "/api/settings/keys",
        headers=headers,
        json={"gemini_model": "gemini-3.5-flash-lite"},
    ).json()
    assert status["gemini_set"] is True
    assert status["gemini_model"] == "gemini-3.5-flash-lite"


def test_delete_endpoint_clears(tmp_path, monkeypatch):
    client, headers, user = _client_and_user(tmp_path, monkeypatch)
    client.put(
        "/api/settings/keys",
        headers=headers,
        json={"tavily_api_key": "tvly-del-1111", "gemini_api_key": "gem-del-2222"},
    )
    deleted = client.delete("/api/settings/keys", headers=headers).json()
    assert deleted["tavily_set"] is False
    assert deleted["gemini_set"] is False
    assert deleted["source"] == "shared"
    assert load_user_keys(user["id"])["tavily_api_key"] == ""


def test_legacy_token_readonly(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-server")
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    legacy = {"X-Reach-Token": "dev-token-change-me"}
    # GET works and shows the shared state (no OWN key for legacy).
    status = client.get("/api/settings/keys", headers=legacy).json()
    assert status["tavily_set"] is False
    assert status["source"] == "shared"
    # PUT / DELETE need a real login — the legacy token cannot
    # overwrite anyone's keys (or the shared ones).
    assert client.put("/api/settings/keys", headers=legacy, json={"tavily_api_key": "tvly-x"}).status_code == 401
    assert client.delete("/api/settings/keys", headers=legacy).status_code == 401


def test_user_key_reaches_job_radar(tmp_path, monkeypatch):
    """With a user key set and NO server key, a live (non-demo) jobs
    list must come back as live (sample=false) — proving the user's
    key, not the env, reached get_jobs. No Tavily call is made:
    refresh=False just loads the saved (empty) jobs."""
    client, headers, _user = _client_and_user(tmp_path, monkeypatch)
    # No keys anywhere: live jobs fall back to SAMPLE.
    assert client.get("/api/jobs?demo=false", headers=headers).json()["sample"] is True
    # The user pastes her own Tavily key: the same call is now live.
    client.put("/api/settings/keys", headers=headers, json={"tavily_api_key": "tvly-fake-key"})
    result = client.get("/api/jobs?demo=false", headers=headers).json()
    assert result["sample"] is False
    assert result["jobs"] == []


def test_contextvar_user_keys(tmp_path, monkeypatch):
    """load/resolve also work through the request contextvar (the
    path the endpoints use), not just an explicit user id."""
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("a@example.com", "secret123", "User A")
    set_current_user(user["id"])
    save_user_keys(user["id"], tavily_api_key="tvly-ctx-7777")
    assert load_user_keys()["tavily_api_key"] == "tvly-ctx-7777"
    assert resolve_keys()["tavily_api_key"] == "tvly-ctx-7777"
    assert resolve_keys()["source"] == "own"
    set_current_user(None)
    assert load_user_keys()["tavily_api_key"] == ""
