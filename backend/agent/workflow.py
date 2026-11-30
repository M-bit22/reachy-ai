"""Agentic workflow (Phase 3).

Runs the full pipeline for one trend and returns every step with its
status and timing, so the frontend can show the agent working:
  1. research      - rank the trend, retrieve relevant real projects
  2. write         - Gemini (with 3.8 -> 3.5-lite -> 3.6 fallback) or
                     the offline template when no key is set
  3. fact-check    - checker: sources, fake jobs, unsourced stats
  4. quality-eval  - score 0-100 (see agent/quality.py)
  5. revise        - ONLY when score < 70: rewrite once with a
                     stricter prompt / template fix, then re-check
  6. ready         - draft saved (deduped), waiting for human approval

The workflow NEVER posts to LinkedIn. The final step is always
"waiting for human approval".
"""
import time

from agent.checker import check_draft
from agent.quality import evaluate_draft
from agent.researcher import get_today_trends
from agent.retrieval import retrieve_projects
from agent.store import find_duplicate, load_profile, save_draft
from agent.writer import generate_comment, generate_post

REVISE_THRESHOLD = 70


def _step(name, status, detail, seconds):
    return {
        "name": name,
        "status": status,  # done | skipped | failed
        "detail": detail,
        "seconds": round(seconds, 2),
    }


def _revise_offline(text, issues, profile):
    """Fix the common quality issues without an LLM: add a real-project
    sentence when missing, add a closing question when missing, and
    trim over-long drafts. Only used when Gemini is unavailable."""
    revised = text or ""
    projects = profile.get("projects", [])
    lower = revised.lower()
    if projects and not any(p["name"].lower() in lower for p in projects):
        first = projects[0]
        revised += (
            f"\n\nIn my own work, for example in {first['name']}, "
            f"I learned the same lesson: {first.get('summary', '')}"
        )
    if "?" not in revised:
        revised += "\n\nWhat are you seeing in your own work?"
    if len(revised) > 1500:
        revised = revised[:1497].rstrip() + "..."
    return revised


def run_workflow(trend, profile=None, api_key=None, model=None, demo=False):
    """Run the pipeline for one trend dict. Returns a result dict."""
    profile = profile or load_profile()
    started = time.time()
    steps = []

    # 1. Research
    t0 = time.time()
    relevant = retrieve_projects(
        f"{trend.get('title', '')} {trend.get('summary', '')}",
        profile.get("projects", []),
        top_k=2,
    )
    project_names = [r["project"]["name"] for r in relevant] or [
        p["name"] for p in profile.get("projects", [])[:2]
    ]
    steps.append(
        _step(
            "research",
            "done",
            f"Ranked trend (score {trend.get('score', '?')}). "
            f"Relevant real projects: {', '.join(project_names)}.",
            time.time() - t0,
        )
    )

    # Duplicate check (Phase 2): refuse to write the same trend twice a day.
    if find_duplicate(trend.get("title", "")):
        steps.append(
            _step("write", "skipped", "Already drafted today -- duplicate refused.", 0)
        )
        return {
            "trend": trend,
            "draft": None,
            "duplicate": True,
            "steps": steps,
            "check": {"passed": False, "issues": ["Already drafted today."], "warnings": []},
            "quality": {"score": 0, "grade": "poor", "breakdown": {}, "issues": []},
            "revised": False,
            "seconds": round(time.time() - started, 2),
        }

    # 2. Write
    t0 = time.time()
    text = generate_post(trend, profile, api_key=api_key, model=model)
    used_gemini = bool(api_key) and "I have been seeing this a lot" not in text
    steps.append(
        _step(
            "write",
            "done",
            f"Draft written ({len(text)} chars) "
            f"with {'Gemini' if used_gemini else 'offline template'}.",
            time.time() - t0,
        )
    )

    # 3. Fact-check
    t0 = time.time()
    check = check_draft(text, trend.get("sources", []), profile)
    steps.append(
        _step(
            "fact-check",
            "done" if check["passed"] else "failed",
            "Passed." if check["passed"] else "; ".join(check["issues"]),
            time.time() - t0,
        )
    )

    # 4. Quality eval
    t0 = time.time()
    quality = evaluate_draft(text, trend.get("sources", []), profile)
    steps.append(
        _step(
            "quality-eval",
            "done",
            f"Score {quality['score']}/100 ({quality['grade']}).",
            time.time() - t0,
        )
    )

    # 5. Conditional revision (only when score < 70)
    revised = False
    if quality["score"] < REVISE_THRESHOLD:
        t0 = time.time()
        if api_key:
            stricter = dict(trend)
            stricter["summary"] = (
                f"{trend.get('summary', '')} "
                f"REVISE: fix these issues: {'; '.join(quality['issues'])}. "
                "Mention one real project by name and end with a question."
            )
            text = generate_post(stricter, profile, api_key=api_key, model=model)
        else:
            text = _revise_offline(text, quality["issues"], profile)
        check = check_draft(text, trend.get("sources", []), profile)
        quality = evaluate_draft(text, trend.get("sources", []), profile)
        revised = True
        steps.append(
            _step(
                "revise",
                "done",
                f"Rewrote once. New score {quality['score']}/100.",
                time.time() - t0,
            )
        )
    else:
        steps.append(_step("revise", "skipped", "Score >= 70, no revision needed.", 0))

    # 6. Save (deduped) and hand to the human
    t0 = time.time()
    draft, created = save_draft(
        {
            "trend": trend.get("title", ""),
            "text": text,
            "sources": trend.get("sources", []),
            "sample": bool(trend.get("sample", False)),
            "status": "draft",
            "quality_score": quality["score"],
            "model": model if api_key else "offline-template",
        }
    )
    steps.append(
        _step(
            "ready",
            "done",
            "Saved as draft, waiting for human approval. Never auto-posted."
            if created
            else "Already saved earlier today -- returned the existing draft.",
            time.time() - t0,
        )
    )

    return {
        "trend": trend,
        "draft": draft,
        "duplicate": not created,
        "steps": steps,
        "check": check,
        "quality": quality,
        "revised": revised,
        "seconds": round(time.time() - started, 2),
    }


def run_daily_demo():
    """CLI helper: run the workflow for the first demo trend. Returns 0."""
    trends = get_today_trends(demo=True)
    if not trends:
        print("No trends found.")
        return 1
    trend = trends[0]
    print(f"Trend: {trend['title']} (score {trend.get('score')}, sample={trend.get('sample')})")
    result = run_workflow(trend, demo=True)
    for step in result["steps"]:
        print(f"  [{step['status']}] {step['name']}: {step['detail']}")
    print(f"Quality: {result['quality']['score']}/100, revised={result['revised']}")
    print(f"Check passed: {result['check']['passed']}")
    if result["draft"]:
        print(f"Saved draft {result['draft'].get('id')} to data/drafts.json")
    print("Human step next: read it, edit it, then post it yourself on LinkedIn.")
    return 0
