"""User accounts for CareerReach AI.

Before this, the app had one shared token (X-Reach-Token) and one
shared data folder: anyone with the link saw the same drafts, jobs,
cover letters and profile, and saving a profile overwrote the
owner's. Now each person signs up / logs in and gets their own
folder (backend/data/users/<user_id>), via the contextvar in
agent.store — drafts, jobs, cover letters, performance, resumes and
profile are all per-user automatically.

Passwords are never stored: only a salt + PBKDF2-HMAC-SHA256 hash
(200,000 iterations). Sessions are JWTs (PyJWT), valid 30 days.
The JWT secret comes from env REACH_JWT_SECRET (set it in the cloud
secrets); the fallback is a dev-only placeholder.

Honest limitation: existing saved data is inherited only by the
FIRST account ever created (the owner's data is copied into that
account when it signs up). Anyone who signs up after that starts
empty — there is no way to know whose old data belongs to whom.
"""
import hashlib
import os
import secrets
import shutil
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from agent.store import _base_data_dir, _load_json, _save_json, user_data_dir

# Legacy files copied into the first account's folder, so the owner
# keeps the drafts/jobs/letters he already made.
LEGACY_FILES = [
    "profile.json",
    "drafts.json",
    "jobs.json",
    "cover_letters.json",
    "performance.json",
    "resumes.json",
]
LEGACY_DIRS = ["resumes", "cover_letters"]

MIN_PASSWORD_LENGTH = 6


def _jwt_secret():
    # Read at call time, not import time: main.py loads .env after
    # the agent modules are imported, so an import-time read would
    # miss a secret set in backend/.env.
    return os.environ.get("REACH_JWT_SECRET", "dev-jwt-secret-change-me")


def _users_file():
    # users.json always lives in the shared base folder, never inside
    # a single user's folder.
    return os.path.join(_base_data_dir(), "users.json")


def _load_users():
    return _load_json(_users_file(), [])


def _save_users(users):
    _save_json(_users_file(), users)


def _hash_password(password, salt_hex):
    salt = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return digest.hex()


def _public_user(user):
    return {"id": user["id"], "email": user["email"], "name": user["name"]}


def get_user(user_id):
    """One user by id, or None. Returns the public shape (no hash)."""
    for user in _load_users():
        if user.get("id") == user_id:
            return _public_user(user)
    return None


def _migrate_legacy_data(user_id):
    """Copy the old shared data into the first account's folder, so
    the owner keeps what he already made. Later accounts start
    empty."""
    base = _base_data_dir()
    dest = user_data_dir(user_id)
    for name in LEGACY_FILES:
        src = os.path.join(base, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dest, name))
    for name in LEGACY_DIRS:
        src = os.path.join(base, name)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dest, name), dirs_exist_ok=True)


def register_user(email, password, name):
    """Create an account. Raises ValueError with a plain message
    when the input is bad or the email is already registered.
    Returns the public user dict."""
    email = (email or "").strip().lower()
    name = (name or "").strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise ValueError("Enter a valid email address.")
    if not name:
        raise ValueError("Name is required.")
    if len(password or "") < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    users = _load_users()
    if any(u.get("email") == email for u in users):
        raise ValueError("Email already registered.")
    first_user = len(users) == 0
    salt = secrets.token_hex(16)
    user = {
        "id": str(uuid.uuid4())[:8],
        "email": email,
        "name": name,
        "salt": salt,
        "password_hash": _hash_password(password, salt),
        "created": datetime.now(timezone.utc).date().isoformat(),
    }
    users.append(user)
    _save_users(users)
    if first_user:
        _migrate_legacy_data(user["id"])
    return _public_user(user)


def verify_user(email, password):
    """Check an email + password. Returns the public user dict, or
    None when the email is unknown or the password is wrong."""
    email = (email or "").strip().lower()
    for user in _load_users():
        if user.get("email") == email:
            if _hash_password(password or "", user["salt"]) == user.get("password_hash"):
                return _public_user(user)
            return None
    return None


def create_token(user):
    """A JWT for one user, valid 30 days."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "exp": now + timedelta(days=30),
    }
    return jwt.encode(payload, _jwt_secret(), algorithm="HS256")


def decode_token(token):
    """The user id inside a JWT, or None when it is missing, expired
    or forged."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=["HS256"])
    except Exception:
        return None
    user_id = payload.get("sub")
    return user_id if isinstance(user_id, str) and user_id else None
