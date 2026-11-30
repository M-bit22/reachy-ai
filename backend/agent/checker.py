"""Checker: check a draft before a human posts it.

Rules:
1. Every draft must have at least one source.
2. No invented company or employment. We flag common big-company
   phrases unless they are in the user's real profile.
3. No percentage or big number unless it also appears in a source
   or in the user's real profile.
4. LinkedIn posts should stay under 3,000 characters.
Returns a dict: {"passed": bool, "issues": [...], "warnings": [...]}
"""
import json
import re

# Phrases that would claim a job the user does not have.
FORBIDDEN_PHRASES = [
    "i work at google",
    "i work at microsoft",
    "i work at amazon",
    "i work at meta",
    "i work at openai",
    "my team at google",
    "my team at microsoft",
    "worked at google",
    "worked at microsoft",
    "worked at amazon",
    "worked at openai",
]


def check_draft(draft, sources, profile):
    """Check one draft. Returns passed / issues / warnings."""
    issues = []
    warnings = []
    text = draft or ""
    lower = text.lower()

    if not sources:
        issues.append("No sources. Every draft must cite at least one Tavily source.")
    if len(text) > 3000:
        issues.append(f"Too long: {len(text)} characters. LinkedIn posts should be under 3,000.")
    if len(text) < 100:
        warnings.append("Very short draft. Add one real example from your own work.")

    for phrase in FORBIDDEN_PHRASES:
        if phrase in lower:
            issues.append(f"Fake employment claim found: '{phrase}'. Remove it.")

    # Numbers / percentages must come from a source or the real profile.
    profile_text = json.dumps(profile, default=str)
    source_text = json.dumps(sources, default=str)
    for number in re.findall(r"\d+(?:\.\d+)?\s*%", text):
        if number.strip() not in source_text and number.strip() not in profile_text:
            issues.append(f"Statistic not in any source: '{number}'. Remove it or add the source.")
    for number in re.findall(r"\b\d{4,}\b", text):
        if number not in source_text and number not in profile_text:
            warnings.append(f"Number '{number}' is not in a source or your profile. Check it.")

    project_names = [p["name"].lower() for p in profile.get("projects", [])]
    if project_names and not any(name in lower for name in project_names):
        warnings.append("Draft does not mention any of your real projects. Add one if it fits.")

    return {"passed": not issues, "issues": issues, "warnings": warnings}
