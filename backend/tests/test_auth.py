"""User accounts: sign up / log in, JWTs, and per-user data folders.

Each account gets its own folder (data/users/<id>), so one user's
drafts never show up in another user's History. The first account
ever created inherits the old shared data (the owner's profile,
drafts, ...); later accounts start empty.
"""
import os

import agent.auth as auth
import agent.store as store
from agent.auth import create_token, decode_token, register_user, verify_user
from agent.store import get_current_user, load_drafts, load_profile, save_draft, set_current_user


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


def test_register_then_login_round_trip(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user = register_user("ayesha@example.com", "secret123", "Ayesha Khan")
    assert user["email"] == "ayesha@example.com"
    assert user["name"] == "Ayesha Khan"
    assert "password_hash" not in user
    assert "salt" not in user
    token = create_token(user)
    assert decode_token(token) == user["id"]
    # Login with the same credentials returns the same user.
    logged_in = verify_user("ayesha@example.com", "secret123")
    assert logged_in and logged_in["id"] == user["id"]


def test_duplicate_email_raises(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    register_user("ayesha@example.com", "secret123", "Ayesha Khan")
    try:
        register_user("AYESHA@example.com", "otherpass", "Someone Else")
    except ValueError as exc:
        assert "already registered" in str(exc).lower()
    else:
        raise AssertionError("duplicate email did not raise")


def test_short_password_and_bad_email_raise(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    for bad_email, bad_password in [
        ("not-an-email", "secret123"),
        ("ok@example.com", "short"),
    ]:
        try:
            register_user(bad_email, bad_password, "Test User")
        except ValueError:
            pass
        else:
            raise AssertionError(f"register({bad_email!r}, ...) did not raise")


def test_wrong_password_returns_none(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    register_user("ayesha@example.com", "secret123", "Ayesha Khan")
    assert verify_user("ayesha@example.com", "wrongpass") is None
    assert verify_user("nobody@example.com", "secret123") is None


def test_two_users_get_separate_data(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    user_a = register_user("a@example.com", "secret123", "User A")
    user_b = register_user("b@example.com", "secret123", "User B")
    # User A saves a draft; user B must not see it.
    set_current_user(user_a["id"])
    save_draft({"trend": "A's trend", "text": "hello", "date": "2026-12-02", "status": "draft"})
    assert len(load_drafts()) == 1
    set_current_user(user_b["id"])
    assert load_drafts() == []
    # And user A still sees her own draft afterwards.
    set_current_user(user_a["id"])
    assert [d["trend"] for d in load_drafts()] == ["A's trend"]
    set_current_user(None)


def test_first_user_inherits_legacy_data(tmp_path, monkeypatch):
    _use_tmp_data(tmp_path, monkeypatch)
    # The owner's old shared profile + drafts, as they exist today.
    legacy_profile = {"name": "Muhammad Ali Waqas", "title": "AI Engineer", "projects": []}
    with open(os.path.join(str(tmp_path), "profile.json"), "w", encoding="utf-8") as f:
        import json

        json.dump(legacy_profile, f)
    with open(os.path.join(str(tmp_path), "drafts.json"), "w", encoding="utf-8") as f:
        json.dump([{"trend": "Old draft", "text": "x", "date": "2026-12-01"}], f)
    first = register_user("owner@example.com", "secret123", "Muhammad Ali Waqas")
    set_current_user(first["id"])
    assert load_profile()["name"] == "Muhammad Ali Waqas"
    assert [d["trend"] for d in load_drafts()] == ["Old draft"]
    # The second account starts empty — no inheritance.
    second = register_user("friend@example.com", "secret123", "Friend")
    set_current_user(second["id"])
    assert load_profile() == {}
    assert load_drafts() == []
    set_current_user(None)


def test_auth_endpoints_and_jwt_isolation(tmp_path, monkeypatch):
    """End to end through the real FastAPI app: register, login,
    /me, and one user's draft invisible to the other user."""
    _use_tmp_data(tmp_path, monkeypatch)
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    # No token at all -> 401, same as before.
    assert client.get("/api/drafts").status_code == 401
    # Register user A.
    response = client.post(
        "/api/auth/register",
        json={"email": "a@example.com", "password": "secret123", "name": "User A"},
    )
    assert response.status_code == 201, response.text
    token_a = response.json()["token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}
    assert client.get("/api/auth/me", headers=headers_a).json()["email"] == "a@example.com"
    # Bad login -> 401.
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "nope"}).status_code == 401
    # Login works.
    login = client.post("/api/auth/login", json={"email": "a@example.com", "password": "secret123"})
    assert login.status_code == 200
    # User A creates a draft under her own context, then the API is
    # checked as each user.
    user_a = auth.get_user(decode_token(token_a))
    set_current_user(user_a["id"])
    save_draft({"trend": "A's API trend", "text": "x", "date": "2026-12-02", "status": "draft"})
    set_current_user(None)
    assert client.get("/api/drafts", headers=headers_a).json()["count"] == 1
    # Register user B: she sees zero drafts.
    response_b = client.post(
        "/api/auth/register",
        json={"email": "b@example.com", "password": "secret123", "name": "User B"},
    )
    assert response_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {response_b.json()['token']}"}
    assert client.get("/api/drafts", headers=headers_b).json()["count"] == 0
    # Legacy token still works (shared data, as before) and /me
    # rejects it — /me needs a real login.
    legacy = {"X-Reach-Token": "dev-token-change-me"}
    assert client.get("/api/drafts", headers=legacy).status_code == 200
    assert client.get("/api/auth/me", headers=legacy).status_code == 401


def test_legacy_mode_unchanged(tmp_path, monkeypatch):
    """With no user set, everything behaves exactly as before."""
    _use_tmp_data(tmp_path, monkeypatch)
    assert get_current_user() is None
    save_draft({"trend": "Legacy trend", "text": "x", "date": "2026-12-02", "status": "draft"})
    assert [d["trend"] for d in load_drafts()] == ["Legacy trend"]
    # A bogus JWT decodes to nothing.
    assert decode_token("not-a-token") is None
    assert decode_token("") is None
