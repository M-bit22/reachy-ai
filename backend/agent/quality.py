"""Quality evaluation (Phase 3, step 4).

Scores a draft 0-100 from facts the checker can verify -- no LLM
judge, no invented rubric. Breakdown is returned so the UI can show
exactly why a draft scored what it did.
"""
import re

from agent.checker import FORBIDDEN_PHRASES


def evaluate_draft(text, sources, profile):
    """Score a draft. Returns {"score", "grade", "breakdown", "issues"}."""
    text = text or ""
    lower = text.lower()
    breakdown = {}
    issues = []

    # Sources present: 30 points.
    if sources:
        breakdown["sources"] = 30
    else:
        breakdown["sources"] = 0
        issues.append("No sources cited.")

    # Length: 20 points for 150-1500 characters (LinkedIn sweet spot).
    length = len(text)
    if 150 <= length <= 1500:
        breakdown["length"] = 20
    elif 100 <= length < 150 or 1500 < length <= 3000:
        breakdown["length"] = 10
    else:
        breakdown["length"] = 0
        issues.append(f"Length {length} chars is outside the 150-1500 sweet spot.")

    # Mentions a real project: 20 points.
    project_names = [p["name"].lower() for p in profile.get("projects", [])]
    if project_names and any(name in lower for name in project_names):
        breakdown["real_project"] = 20
    else:
        breakdown["real_project"] = 0
        issues.append("Draft does not mention any real project.")

    # Ends with a question for readers: 15 points.
    if "?" in text:
        breakdown["question"] = 15
    else:
        breakdown["question"] = 0
        issues.append("No question for readers at the end.")

    # No fake-employment phrases: 15 points.
    if any(phrase in lower for phrase in FORBIDDEN_PHRASES):
        breakdown["honest"] = 0
        issues.append("Fake employment phrase found.")
    else:
        breakdown["honest"] = 15

    # Unsourced percentages lose 10 points each (floor 0 for this part is
    # handled by the total floor, not by going negative per item).
    import json

    profile_text = json.dumps(profile, default=str)
    source_text = json.dumps(sources, default=str)
    for number in re.findall(r"\d+(?:\.\d+)?\s*%", text):
        if number.strip() not in source_text and number.strip() not in profile_text:
            breakdown["honest"] = max(0, breakdown["honest"] - 10)
            issues.append(f"Unsourced statistic: '{number}'.")

    score = sum(breakdown.values())
    grade = "good" if score >= 70 else "needs_revision" if score >= 40 else "poor"
    return {"score": score, "grade": grade, "breakdown": breakdown, "issues": issues}
