"""LinkedIn Reach Agent v2 -- FastAPI backend (port 8000).

NEVER auto-posts or auto-comments on LinkedIn. Every endpoint only
produces drafts. A human reads, edits, and posts them.

Auth: simple token. Send header `X-Reach-Token: <REACH_AGENT_TOKEN>`.
Default dev token is "dev-token-change-me" -- set a real one in .env
before sharing the app. /health is public so Docker / uptime checks
work without a token.
"""
import logging
import os
import time
from datetime import date

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agent.auth import (
    create_token,
    decode_token,
    get_user,
    register_user,
    verify_user,
)
from agent.cache import get_last_refresh
from agent.checker import check_draft
from agent.cover_letters import (
    delete_cover_letter,
    get_cover_letter_pdf_path,
    load_cover_letters,
    save_cover_letter,
    update_cover_letter,
)
from agent.github_projects import get_projects
from agent.jobs import (
    CATEGORY_LABELS,
    generate_cover_letter,
    get_job,
    get_jobs,
    refresh_jobs,
    update_job_status,
)
from agent.performance import (
    add_record,
    delete_record,
    engagement,
    load_records,
    summary,
    update_record,
)
from agent.quality import evaluate_draft
from agent.researcher import TREND_CATEGORY_LABELS, get_today_trends, get_today_trends_result
from agent.resumes import (
    add_resume,
    build_profile_summary,
    delete_resume,
    get_resume,
    get_resume_path,
    list_resumes,
    resumes_dir,
    set_primary,
)
from agent.sheets import append_sheets_row, read_sheets_history
from agent.store import (
    get_current_user,
    get_draft,
    load_drafts,
    load_profile,
    save_draft,
    save_profile,
    set_current_user,
    update_draft_status,
)
from agent.user_keys import clear_user_keys, keys_status, resolve_keys, save_user_keys
from agent.workflow import run_workflow

# Load .env from BOTH places, so keys work wherever the user put them:
# - backend/.env (created by `copy ..\.env.example .env` in backend/)
# - project-root .env
# backend/.env wins if both exist. Previously only the root .env was
# loaded, so keys added to backend/.env were silently ignored and
# live mode fell back to SAMPLE trends.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_ROOT, ".env"))
load_dotenv(os.path.join(_BACKEND, ".env"), override=True)

# Logging (Phase 5): console + backend/logs/app.log
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "app.log")),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("reach-agent")

TOKEN = os.environ.get("REACH_AGENT_TOKEN", "dev-token-change-me")
FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:3000")

app = FastAPI(title="LinkedIn Reach Agent v2", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    # Local dev + cloud deploy: the dashboard may be opened as
    # localhost:3000, 127.0.0.1:3000, or the PC's LAN address
    # (e.g. 192.168.x.x:3000), and in production as a Vercel app
    # (https://*.vercel.app) talking to a FastAPI Cloud backend
    # (https://*.fastapicloud.dev). Starlette answers a preflight
    # (OPTIONS) from any other origin with 400, which the browser
    # turns into "Failed to fetch" even though /health works fine.
    # The token header (not cookies) is the real auth, so
    # credentials are not needed.
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?|https://[a-z0-9-]+\.vercel\.app|https://[a-z0-9-]+\.fastapicloud\.dev",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request, call_next):
    started = time.time()
    # Authenticate here (not only in the require_token dependency):
    # sync endpoints run in a threadpool, and a contextvar set inside
    # a dependency does NOT survive into the endpoint — each
    # threadpool call gets a fresh copy of the context. Setting it
    # here, before call_next, means the endpoint's copy includes the
    # user, so it reads that user's own data folder. require_token
    # still enforces the 401 for unauthenticated requests.
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer "):
        user_id = decode_token(authorization[len("Bearer ") :].strip())
        set_current_user(user_id)
    else:
        set_current_user(None)
    try:
        response = await call_next(request)
    finally:
        # Never let one request's user leak into the next one: the
        # per-user data folder is chosen from this contextvar.
        set_current_user(None)
    logger.info(
        "%s %s -> %s in %.2fs",
        request.method,
        request.url.path,
        response.status_code,
        time.time() - started,
    )
    return response


def require_token(
    x_reach_token: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
):
    """Two ways in, both end up here:

    1. JWT (real users): `Authorization: Bearer <token>`. The token
       names the user, so this request reads and writes only that
       user's own folder (set on the contextvar in agent.store).
    2. Legacy X-Reach-Token (local dev, the old single-token setup,
       and the existing tests): no user, so the old shared data
       folder is used, exactly as before.

    Anything else gets the same 401 as before.
    """
    if authorization and authorization.startswith("Bearer "):
        user_id = decode_token(authorization[len("Bearer ") :].strip())
        if user_id:
            set_current_user(user_id)
            return True
    if x_reach_token == TOKEN:
        set_current_user(None)
        return True
    raise HTTPException(status_code=401, detail="Missing or wrong X-Reach-Token header.")


def require_jwt_user(authorization: str | None = Header(default=None)):
    """Only a real logged-in user (JWT), never the legacy token.
    Used by /api/auth/me."""
    if authorization and authorization.startswith("Bearer "):
        user_id = decode_token(authorization[len("Bearer ") :].strip())
        if user_id:
            user = get_user(user_id)
            if user:
                set_current_user(user_id)
                return user
    raise HTTPException(status_code=401, detail="Log in first.")


class DraftRequest(BaseModel):
    trend_title: str | None = None
    demo: bool = True
    category: str = "ai"


class StatusRequest(BaseModel):
    status: str


class CommentRequest(BaseModel):
    # Only the pasted post is needed now: the topic is derived from it
    # and a trailing question is detected automatically. `topic` stays
    # as an optional field so old clients do not break.
    topic: str = ""
    post_text: str = ""


class JobRefreshRequest(BaseModel):
    demo: bool = True
    category: str = "ai"
    force: bool = False


class CoverLetterRequest(BaseModel):
    # The frontend sends the full job it is showing. The cloud server
    # is ephemeral: after a restart, jobs.json can be empty again and
    # the job id in the browser no longer exists on the server. When
    # the id is not found, the body job is used instead of a 404.
    job: dict | None = None


class CoverLetterUpdateRequest(BaseModel):
    cover_letter: str = ""


class PerformanceRequest(BaseModel):
    draft_id: str = ""
    title: str = ""
    post_text: str = ""
    posted_date: str = ""
    views: int = 0
    likes: int = 0
    comments: int = 0
    reposts: int = 0
    link: str = ""
    notes: str = ""


class ProfileProject(BaseModel):
    name: str = ""
    description: str = ""
    url: str = ""


class ProfileRequest(BaseModel):
    """What the setup page sends. `headline` is the profile's `title`
    (kept as `title` in the stored file so the writer and the resume
    summary keep working). `github` is a username — stored as a full
    github.com URL when it is not one already."""
    name: str = ""
    headline: str = ""
    location: str = ""
    email: str = ""
    linkedin: str = ""
    github: str = ""
    skills: list = []
    projects: list = []


def _public_profile(profile):
    """The stored profile plus a `headline` alias for the frontend."""
    profile = dict(profile or {})
    profile["headline"] = profile.get("headline") or profile.get("title", "")
    return profile


def _github_url(value):
    """A typed GitHub username becomes a full profile URL; a URL (or
    an empty value) is left alone."""
    value = (value or "").strip()
    if not value or "://" in value or "github.com" in value:
        return value
    return f"https://github.com/{value}"


@app.get("/health")
def health():
    return {"status": "ok", "service": "linkedin-reach-agent-v2", "version": "2.0.0"}


@app.get("/")
def root():
    # FastAPI Cloud's readiness probe hits / — without this it got a
    # 404 and the deployment stayed stuck on "Verifying Readiness".
    return {"status": "ok", "service": "linkedin-reach-agent-v2", "version": "2.0.0"}


class AuthRequest(BaseModel):
    email: str = ""
    password: str = ""
    name: str = ""


@app.post("/api/auth/register", status_code=201)
def register(req: AuthRequest):
    """Sign up. The FIRST account ever created inherits the old
    shared data (the owner's drafts, jobs, letters and profile);
    later accounts start empty."""
    try:
        user = register_user(req.email, req.password, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"token": create_token(user), "user": user}


@app.post("/api/auth/login")
def login(req: AuthRequest):
    """Log in with email + password."""
    user = verify_user(req.email, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Wrong email or password.")
    return {"token": create_token(user), "user": user}


@app.get("/api/auth/me")
def me(user: dict = Depends(require_jwt_user)):
    """Who the current JWT belongs to."""
    return user


def _resolved_keys():
    """The API keys for this request: the logged-in user's own keys
    when they set them, else the shared server keys from .env.
    Legacy-token requests have no user, so they use the server keys
    exactly as before."""
    return resolve_keys(get_current_user())


class ApiKeyUpdateRequest(BaseModel):
    tavily_api_key: str | None = None
    gemini_api_key: str | None = None
    gemini_model: str | None = None


def _key_patch(value):
    """One field of a key update: None = leave it alone, "" = clear
    it, whitespace-only = ignore it, anything else = save it."""
    if value is None:
        return None
    if value == "":
        return ""
    stripped = value.strip()
    return stripped if stripped else None


@app.get("/api/settings/keys")
def get_api_keys(_: bool = Depends(require_token)):
    """Which API keys this user has set. Key values are NEVER
    returned — only whether each key is set (and the last 4
    characters, masked). Legacy-token requests see the shared state."""
    return keys_status(get_current_user())


@app.put("/api/settings/keys")
def update_api_keys(req: ApiKeyUpdateRequest, _: bool = Depends(require_token)):
    """Save the user's own Tavily / Gemini keys (Settings page and
    the first-visit welcome popup). Only a logged-in user can set
    keys — the legacy token gets a 401, so nobody can overwrite the
    shared keys from outside an account."""
    user_id = get_current_user()
    if not user_id:
        raise HTTPException(status_code=401, detail="Log in first.")
    save_user_keys(
        user_id,
        tavily_api_key=_key_patch(req.tavily_api_key),
        gemini_api_key=_key_patch(req.gemini_api_key),
        gemini_model=_key_patch(req.gemini_model),
    )
    return keys_status(user_id)


@app.delete("/api/settings/keys")
def delete_api_keys(_: bool = Depends(require_token)):
    """Remove the user's own keys — Reachy goes back to the shared
    server keys. Logged-in users only."""
    user_id = get_current_user()
    if not user_id:
        raise HTTPException(status_code=401, detail="Log in first.")
    clear_user_keys(user_id)
    return keys_status(user_id)


@app.get("/api/trends")
def trends(demo: bool = True, category: str = "ai", refresh: bool = False, _: bool = Depends(require_token)):
    """Trends, cached for 6 hours: a normal load returns the saved
    trends with no Tavily call. refresh=true forces a live search
    ("Refresh anyway" on the Trends page)."""
    profile = load_profile()
    keys = _resolved_keys()
    result = get_today_trends_result(
        demo=demo, api_key=keys["tavily_api_key"], category=category, force=refresh
    )
    items = result["trends"]
    used = {d["trend"] for d in load_drafts() if d.get("date") == str(date.today())}
    for item in items:
        item["already_used_today"] = item["title"] in used
    return {
        "demo": demo,
        "sample": bool(items and items[0].get("sample")),
        "trends": items,
        "category": category,
        "categories": TREND_CATEGORY_LABELS,
        "cached": result["cached"],
        "last_refresh": result["last_refresh"],
        "note": "SAMPLE trends in demo mode. Live mode uses Tavily." if demo else "Live Tavily trends.",
    }


@app.get("/api/projects")
def projects(username: str | None = None, _: bool = Depends(require_token)):
    profile = load_profile()
    merged = get_projects(profile, username=username)
    return {
        "name": profile.get("name"),
        "title": profile.get("title"),
        "location": profile.get("location"),
        "linkedin": profile.get("linkedin"),
        "github": profile.get("github"),
        "portfolio": profile.get("portfolio"),
        "projects": merged["projects"],
        "github_repos": merged["github_repos"],
        "github_live": merged["github_live"],
    }


@app.get("/api/profile")
def get_profile_endpoint(_: bool = Depends(require_token)):
    """The current user's profile — what drafts, cover letters and
    the Job Radar score against. Defaults to the shipped profile."""
    return _public_profile(load_profile())


@app.put("/api/profile")
def update_profile_endpoint(req: ProfileRequest, _: bool = Depends(require_token)):
    """Save the user's details from the setup page. Name is required.
    Fields the form does not send (education, voice, seeking, ...)
    are kept from the stored profile."""
    if not (req.name or "").strip():
        raise HTTPException(status_code=400, detail="Name is required.")
    stored = load_profile()
    stored["name"] = req.name.strip()
    stored["title"] = (req.headline or "").strip()
    stored["headline"] = (req.headline or "").strip()
    stored["location"] = (req.location or "").strip()
    stored["email"] = (req.email or "").strip()
    stored["linkedin"] = (req.linkedin or "").strip()
    stored["github"] = _github_url(req.github)
    stored["skills"] = req.skills or []
    stored["projects"] = req.projects or []
    saved = save_profile(stored)
    return _public_profile(saved)


@app.post("/api/workflow")
def workflow(req: DraftRequest, _: bool = Depends(require_token)):
    profile = load_profile()
    keys = _resolved_keys()
    items = get_today_trends(
        demo=req.demo, api_key=keys["tavily_api_key"], category=req.category
    )
    trend = None
    if req.trend_title:
        trend = next((t for t in items if t["title"] == req.trend_title), None)
    trend = trend or (items[0] if items else None)
    if not trend:
        raise HTTPException(status_code=404, detail="No trends found.")
    result = run_workflow(
        trend,
        profile=profile,
        api_key=keys["gemini_api_key"],
        model=keys["gemini_model"],
        demo=req.demo,
    )
    if result["duplicate"] and result["draft"] is None:
        raise HTTPException(status_code=409, detail="Already drafted today.")
    return result


@app.post("/api/drafts")
def create_draft(req: DraftRequest, _: bool = Depends(require_token)):
    """Same as /api/workflow, kept as a short alias for the frontend."""
    return workflow(req)


@app.get("/api/drafts")
def list_drafts(_: bool = Depends(require_token)):
    drafts = list(reversed(load_drafts()))
    sheets_rows = read_sheets_history()
    return {"drafts": drafts, "sheets_history": sheets_rows, "count": len(drafts)}


@app.get("/api/drafts/{draft_id}")
def one_draft(draft_id: str, _: bool = Depends(require_token)):
    draft = get_draft(draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return draft


@app.post("/api/drafts/{draft_id}/approve")
def approve_draft(draft_id: str, _: bool = Depends(require_token)):
    draft = update_draft_status(draft_id, "approved")
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    append_sheets_row(draft)
    return draft


@app.post("/api/drafts/{draft_id}/status")
def set_status(draft_id: str, req: StatusRequest, _: bool = Depends(require_token)):
    try:
        draft = update_draft_status(draft_id, req.status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    return draft


@app.post("/api/comments")
def comments(req: CommentRequest, _: bool = Depends(require_token)):
    if not (req.post_text or "").strip():
        raise HTTPException(status_code=400, detail="Paste the post text first.")
    # Lazy import: agent.comments used to be imported at the top of
    # this file and that crashed the whole app on FastAPI Cloud with a
    # circular-import error (deployment fc32c3e, 2026-12-02).
    from agent.comments import generate_comments

    profile = load_profile()
    keys = _resolved_keys()
    return generate_comments(
        post_text=req.post_text,
        profile=profile,
        api_key=keys["gemini_api_key"],
        model=keys["gemini_model"],
    )


@app.get("/api/jobs")
def list_jobs(demo: bool = True, refresh: bool = False, category: str = "ai", _: bool = Depends(require_token)):
    """Job Radar: saved jobs, or fresh Tavily search when refresh=true.

    Demo mode (or no Tavily key) returns the 3 SAMPLE jobs, labelled
    sample=true — never presented as live listings.
    """
    jobs, is_sample = get_jobs(
        demo=demo,
        api_key=_resolved_keys()["tavily_api_key"],
        refresh=refresh,
        category=category,
    )
    return {
        "demo": demo,
        "sample": is_sample,
        "jobs": jobs,
        "count": len(jobs),
        "category": category,
        "categories": CATEGORY_LABELS,
        # When the jobs were last fetched live (None = never yet).
        # The frontend shows this as "Last refreshed: ...".
        "last_refresh": get_last_refresh("jobs", category),
        "note": (
            "SAMPLE jobs in demo mode. Live mode searches Tavily for junior AI roles."
            if is_sample
            else "Live jobs from Tavily. Listings can close — always check the Apply button on the job site."
        ),
    }


@app.post("/api/jobs/refresh")
def refresh_jobs_endpoint(req: JobRefreshRequest, _: bool = Depends(require_token)):
    """Run a live Tavily job search now and merge new jobs (dedupe by URL).

    Cached for 6 hours: inside that window the saved jobs are
    returned with cached=True and NO Tavily call is made. Send
    force=true ("Refresh anyway") to search live anyway.
    """
    keys = _resolved_keys()
    if req.demo or not keys["tavily_api_key"]:
        jobs, _ = get_jobs(demo=True, category=req.category)
        return {
            "sample": True,
            "jobs": jobs,
            "count": len(jobs),
            "category": req.category,
            "cached": False,
            "new_count": 0,
            "last_refresh": None,
            "refreshed_at": None,
            "note": "Demo mode — SAMPLE jobs.",
        }
    result = refresh_jobs(keys["tavily_api_key"], category=req.category, force=req.force)
    return {
        "sample": False,
        "jobs": result["jobs"],
        "count": len(result["jobs"]),
        "category": req.category,
        "cached": result["cached"],
        "new_count": result["new_count"],
        "last_refresh": result["last_refresh"],
        "refreshed_at": result["refreshed_at"],
        "note": (
            "Already fresh — no Tavily call made."
            if result["cached"]
            else "Live jobs refreshed from Tavily."
        ),
    }


@app.post("/api/jobs/{job_id}/status")
def set_job_status(job_id: str, req: StatusRequest, _: bool = Depends(require_token)):
    try:
        job = update_job_status(job_id, req.status)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.post("/api/jobs/{job_id}/cover-letter")
def job_cover_letter(job_id: str, req: CoverLetterRequest | None = None, _: bool = Depends(require_token)):
    """Draft a tailored cover letter for one job. Draft only — never applies.

    If the job id is not found on the server (the cloud filesystem is
    ephemeral and jobs.json can be empty after a restart), use the job
    object the frontend sends in the body instead of returning a 404.
    """
    profile = load_profile()
    job = get_job(job_id)
    if not job and req and req.job:
        body = dict(req.job)
        job = {
            "id": job_id,
            "title": body.get("title", "AI Engineer"),
            "company": body.get("company", ""),
            "url": body.get("url", ""),
            "summary": body.get("summary", ""),
            "match_score": body.get("match_score", 0),
            "match_reasons": body.get("match_reasons", []),
            "sample": bool(body.get("sample", False)),
            "category": body.get("category", "ai"),
        }
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    keys = _resolved_keys()
    letter, model = generate_cover_letter(
        job,
        profile,
        api_key=keys["gemini_api_key"],
        model=keys["gemini_model"],
    )
    # Save it: before this fix the letter only lived in the response,
    # so leaving the page lost it. One letter per job id.
    save_cover_letter(job["id"], job.get("title", ""), job.get("company", ""), letter, model)
    return {
        "job_id": job["id"],
        "title": job.get("title", ""),
        "company": job.get("company", ""),
        "cover_letter": letter,
        "model": model,
        "sample": bool(job.get("sample")),
        "saved": True,
    }


@app.get("/api/cover-letters")
def list_cover_letters_endpoint(_: bool = Depends(require_token)):
    """Saved cover letters, newest first."""
    letters = load_cover_letters()
    return {"cover_letters": letters, "count": len(letters)}


@app.put("/api/cover-letters/{job_id}")
def update_cover_letter_endpoint(job_id: str, req: CoverLetterUpdateRequest, _: bool = Depends(require_token)):
    """Save edits made to a cover letter in the editor."""
    updated = update_cover_letter(job_id, req.cover_letter)
    if not updated:
        raise HTTPException(status_code=404, detail="Cover letter not found.")
    return updated


@app.delete("/api/cover-letters/{job_id}")
def delete_cover_letter_endpoint(job_id: str, _: bool = Depends(require_token)):
    if not delete_cover_letter(job_id):
        raise HTTPException(status_code=404, detail="Cover letter not found.")
    return {"deleted": job_id}


@app.get("/api/cover-letters/{job_id}/pdf")
def download_cover_letter_pdf(job_id: str, _: bool = Depends(require_token)):
    """Download the saved PDF for one cover letter."""
    path = get_cover_letter_pdf_path(job_id)
    if not path:
        raise HTTPException(status_code=404, detail="Cover letter PDF not found.")
    return FileResponse(path, media_type="application/pdf", filename=f"cover-letter-{job_id}.pdf")


@app.get("/api/performance")
def list_performance(_: bool = Depends(require_token)):
    """Post Performance Tracker: saved post numbers + summary.

    The numbers are pasted by the user after posting on LinkedIn —
    Reachy has no connection to LinkedIn and cannot read them itself.
    """
    records = load_records()
    with_engagement = [dict(r, engagement=engagement(r)) for r in records]
    return {
        "records": with_engagement,
        "count": len(with_engagement),
        "summary": summary(with_engagement),
    }


@app.post("/api/performance", status_code=201)
def create_performance(req: PerformanceRequest, _: bool = Depends(require_token)):
    """Save the numbers of one posted LinkedIn post."""
    try:
        record = add_record(req.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return dict(record, engagement=engagement(record))


@app.put("/api/performance/{record_id}")
def update_performance(record_id: str, req: PerformanceRequest, _: bool = Depends(require_token)):
    """Fix the numbers of a tracked post."""
    updated = update_record(record_id, req.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="Performance record not found.")
    return dict(updated, engagement=engagement(updated))


@app.delete("/api/performance/{record_id}")
def delete_performance(record_id: str, _: bool = Depends(require_token)):
    if not delete_record(record_id):
        raise HTTPException(status_code=404, detail="Performance record not found.")
    return {"deleted": record_id}


@app.get("/api/resumes")
def list_resumes_endpoint(_: bool = Depends(require_token)):
    """My Resumes: metadata only (no file contents)."""
    return {"resumes": list_resumes(), "count": len(list_resumes())}


@app.post("/api/resumes/upload")
async def upload_resume(file: UploadFile = File(...), _: bool = Depends(require_token)):
    """Upload one resume (.pdf/.doc/.docx/.txt, max 5 MB)."""
    contents = await file.read()
    resume, error = add_resume(file.filename or "resume", len(contents))
    if error:
        raise HTTPException(status_code=400, detail=error)
    os.makedirs(resumes_dir(), exist_ok=True)
    with open(os.path.join(resumes_dir(), resume["stored_filename"]), "wb") as f:
        f.write(contents)
    return resume


@app.post("/api/resumes/{resume_id}/primary")
def set_primary_resume(resume_id: str, _: bool = Depends(require_token)):
    resume = set_primary(resume_id)
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found.")
    return resume


@app.delete("/api/resumes/{resume_id}")
def delete_resume_endpoint(resume_id: str, _: bool = Depends(require_token)):
    if not delete_resume(resume_id):
        raise HTTPException(status_code=404, detail="Resume not found.")
    return {"deleted": resume_id}


@app.get("/api/resumes/{resume_id}/download")
def download_resume(resume_id: str, _: bool = Depends(require_token)):
    resume = get_resume(resume_id)
    path = get_resume_path(resume_id)
    if not resume or not path:
        raise HTTPException(status_code=404, detail="Resume file not found.")
    return FileResponse(path, filename=resume["filename"])


@app.get("/api/resumes/profile-summary")
def profile_summary(_: bool = Depends(require_token)):
    """Short profile summary from profile.json, for pasting into a job form."""
    return {"summary": build_profile_summary(load_profile())}


@app.get("/api/stats")
def stats(_: bool = Depends(require_token)):
    drafts = load_drafts()
    by_status = {}
    for draft in drafts:
        by_status[draft.get("status", "draft")] = by_status.get(draft.get("status", "draft"), 0) + 1
    return {
        "total_drafts": len(drafts),
        "by_status": by_status,
        "sample_drafts": sum(1 for d in drafts if d.get("sample")),
        "live_drafts": sum(1 for d in drafts if not d.get("sample")),
        "projects": len(load_profile().get("projects", [])),
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
