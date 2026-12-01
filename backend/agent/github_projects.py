"""GitHub integration (Phase 2).

Fetches the user's PUBLIC repositories from the GitHub API
(https://api.github.com/users/M-bit22/repos). No token needed for
public repos; GITHUB_TOKEN is used when set, for a higher rate limit.
On any failure (no network, no token, rate limit) it falls back to
the projects already listed in data/profile.json -- so the app never
breaks offline, and never invents a repo.
"""
import os

try:
    import requests
except ImportError:
    requests = None

USERNAME = "M-bit22"


def github_username_from_profile(profile):
    """Extract a GitHub username from the profile's github URL
    ("https://github.com/M-bit22" -> "M-bit22"), or None."""
    github = (profile or {}).get("github", "") or ""
    if "github.com/" in github:
        username = github.split("github.com/")[1].strip().strip("/").split("/")[0]
        return username or None
    if github and "/" not in github and " " not in github:
        return github  # already a bare username
    return None


def fetch_github_repos(username=USERNAME, token=None):
    """Return a list of public repos, or [] on any failure."""
    if requests is None:
        return []
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = requests.get(
            f"https://api.github.com/users/{username}/repos",
            params={"per_page": 100, "sort": "updated"},
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
    except Exception:
        return []
    repos = []
    for repo in response.json():
        repos.append(
            {
                "name": repo.get("name", ""),
                "url": repo.get("html_url", ""),
                "description": repo.get("description") or "",
                "language": repo.get("language") or "",
                "updated": repo.get("updated_at", ""),
            }
        )
    return repos


def get_projects(profile, username=None):
    """Merge profile.json projects with live GitHub repos.

    Returns {"projects": [...profile projects...], "github_repos": [...],
    "github_live": bool}. Profile projects are the source of truth for
    what the writer may mention; GitHub repos are extra context.
    The username comes from the caller (setup page import), else the
    profile's github URL, else the default.
    """
    token = os.environ.get("GITHUB_TOKEN", "")
    username = username or github_username_from_profile(profile) or USERNAME
    repos = fetch_github_repos(username=username, token=token or None)
    return {
        "projects": profile.get("projects", []),
        "github_repos": repos,
        "github_live": bool(repos),
    }
