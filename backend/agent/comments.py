"""LinkedIn intelligence (Phase 4).

Paste a recruiter's post (or just its topic). The module analyses it
-- tone, topic, intent -- with plain keyword rules, then generates
3 short comment drafts. A human chooses one, edits it, and comments
themselves. This app NEVER comments automatically.
"""
import re

from agent.writer import generate_comment

HIRING_WORDS = ["hiring", "we are hiring", "open role", "looking for", "join our team", "vacancy"]
CELEBRATION_WORDS = [
    "milestone", "completed", "successfully completed", "trainee program",
    "congratulations", "congrats", "new chapter", "journey", "grateful",
    "thank you", "certificate", "graduated", "finished my",
]
ADVICE_WORDS = ["tip", "lesson", "learn", "mistake", "advice", "how to"]
ANNOUNCE_WORDS = ["launch", "announcing", "excited", "proud", "new product", "raised"]


def analyse_recruiter_post(text):
    """Return tone/topic/intent for a recruiter post. Rule-based, honest."""
    lower = (text or "").lower()
    if any(w in lower for w in HIRING_WORDS):
        intent = "hiring"
        topic = "A hiring post -- they are looking for someone."
    elif any(w in lower for w in CELEBRATION_WORDS):
        # Check celebration BEFORE advice: a "completed my trainee
        # program / milestone / journey" post contains "learn", but
        # it is a celebration, not advice -- the old order labelled
        # it "advice" and generated demo/evals comments for it.
        intent = "celebration"
        topic = "A milestone / completed program -- congratulate them."
    elif any(w in lower for w in ADVICE_WORDS):
        intent = "advice"
        topic = "Career / engineering advice."
    elif any(w in lower for w in ANNOUNCE_WORDS):
        intent = "announcement"
        topic = "A launch or company announcement."
    else:
        intent = "general"
        topic = "A general professional post."

    if "?" in (text or ""):
        tone = "questioning -- they want replies, a thoughtful answer works well"
    elif "!" in (text or ""):
        tone = "enthusiastic"
    else:
        tone = "professional"

    word_count = len(re.findall(r"\w+", text or ""))
    return {
        "intent": intent,
        "topic": topic,
        "tone": tone,
        "word_count": word_count,
        "suggested_approach": (
            "Congratulate them, mention one specific detail from the post "
            "(company, program, or mentor), then ask a short follow-up question."
            if intent == "celebration"
            else "Agree with one specific point, add one real example from your "
            "own projects, then ask a short follow-up question."
            if intent in ("advice", "general")
            else "Show genuine interest, mention one relevant project, "
            "and ask about the role or the team -- do not paste a CV here."
        ),
    }


def generate_comments(topic, profile, post_text="", api_key=None, model=None):
    """Analyse the post and return 3 comment drafts + the analysis."""
    analysis = analyse_recruiter_post(post_text or topic)
    comments = generate_comment(topic, profile, post_text=post_text, analysis=analysis, api_key=api_key, model=model)
    return {"analysis": analysis, "comments": comments}
