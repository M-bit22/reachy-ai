"""My Resumes — keep the user's resume files with Reachy.

Simple storage, no parsing, no AI rewriting. The user uploads a
resume file, marks one as primary, downloads or deletes it. A short
profile summary (name, education, skills, project names from
data/profile.json) is built for pasting into a job form.

Honest warning, shown on the frontend too: files live on the cloud
server and can disappear when it restarts — the user must keep the
original resume on his own computer as well.
"""
import os
import re
import uuid
from datetime import date

from agent.store import DATA_DIR, _load_json, _save_json, resolve_file

RESUMES_FILE = os.path.join(DATA_DIR, "resumes.json")
RESUMES_DIR = os.path.join(DATA_DIR, "resumes")


def _resumes_file():
    """resumes.json for the current request (own folder when logged
    in, shared file in legacy mode)."""
    return resolve_file("resumes.json", RESUMES_FILE)


def resumes_dir():
    """Folder holding the uploaded resume files for the current
    request (own folder when logged in, shared folder in legacy
    mode)."""
    return resolve_file("resumes", RESUMES_DIR)

ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".txt"}
MAX_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def _safe_extension(filename):
    """Lowercase extension, or '' when the file type is not allowed."""
    ext = os.path.splitext(filename or "")[1].lower()
    return ext if ext in ALLOWED_EXTENSIONS else ""


def _stored_filename(resume_id, extension):
    return f"{resume_id}{extension}"


def list_resumes():
    """Resume metadata, primary first, then newest first."""
    resumes = _load_json(_resumes_file(), [])
    resumes.sort(key=lambda r: r.get("uploaded_date", ""), reverse=True)
    resumes.sort(key=lambda r: not r.get("is_primary", False))
    return resumes


def get_resume(resume_id):
    for resume in list_resumes():
        if resume.get("id") == resume_id:
            return resume
    return None


def get_resume_path(resume_id):
    """Full path of the stored file, or None when it does not exist."""
    resume = get_resume(resume_id)
    if not resume:
        return None
    path = os.path.join(resumes_dir(), resume.get("stored_filename", ""))
    return path if os.path.exists(path) else None


def add_resume(filename, size_bytes, note=""):
    """Validate and record a resume's metadata. Returns (resume, error).

    The file itself must already be saved under its stored name by
    the caller. The extension is checked here so a bad upload never
    gets recorded.
    """
    ext = _safe_extension(filename)
    if not ext:
        return None, f"Only {', '.join(sorted(ALLOWED_EXTENSIONS))} files are allowed."
    if size_bytes > MAX_SIZE_BYTES:
        return None, "Resume is bigger than 5 MB."
    if size_bytes <= 0:
        return None, "That file is empty."
    resume_id = str(uuid.uuid4())[:8]
    resumes = _load_json(_resumes_file(), [])
    resume = {
        "id": resume_id,
        "filename": os.path.basename(filename),
        "stored_filename": _stored_filename(resume_id, ext),
        "uploaded_date": str(date.today()),
        "size": size_bytes,
        "is_primary": len(resumes) == 0,  # first resume becomes primary
        "note": (note or "")[:200],
    }
    resumes.append(resume)
    _save_json(_resumes_file(), resumes)
    return resume, None


def set_primary(resume_id):
    """Mark one resume as primary (and unmark the others). Returns resume or None."""
    resumes = _load_json(_resumes_file(), [])
    found = None
    for resume in resumes:
        resume["is_primary"] = resume.get("id") == resume_id
        if resume["is_primary"]:
            found = resume
    if not found:
        return None
    _save_json(_resumes_file(), resumes)
    return found


def delete_resume(resume_id):
    """Remove a resume's metadata and its stored file. Returns True when found."""
    resumes = _load_json(_resumes_file(), [])
    remaining = []
    found = False
    for resume in resumes:
        if resume.get("id") == resume_id:
            found = True
            path = os.path.join(resumes_dir(), resume.get("stored_filename", ""))
            if os.path.exists(path):
                os.remove(path)
        else:
            remaining.append(resume)
    if not found:
        return False
    # If the primary was deleted, the newest remaining one becomes primary.
    if remaining and not any(r.get("is_primary") for r in remaining):
        remaining.sort(key=lambda r: r.get("uploaded_date", ""), reverse=True)
        remaining[0]["is_primary"] = True
    _save_json(_resumes_file(), remaining)
    return True


def build_profile_summary(profile):
    """Short plain-text summary from profile.json, for pasting into a job form."""
    projects = profile.get("projects", [])
    lines = [
        profile.get("name", "Muhammad Ali Waqas"),
        profile.get("title", "AI Engineer"),
        profile.get("education", ""),
        f"Location: {profile.get('location', 'Lahore, Pakistan')}",
        f"Seeking: {profile.get('seeking', '')}",
        f"Skills: {', '.join(profile.get('skills', []))}",
        "Projects: " + ", ".join(p.get("name", "") for p in projects),
        f"Portfolio: {profile.get('portfolio', '')}",
        f"GitHub: {profile.get('github', '')}",
        f"LinkedIn: {profile.get('linkedin', '')}",
        f"Email: {profile.get('email', '')}",
    ]
    return "\n".join(line for line in lines if line.strip())
