"""LinkedIn intelligence (Phase 4).

Paste a recruiter's post. The module analyses it -- tone, topic,
intent, and whether it ends with a question -- with plain keyword
rules, then generates 3 short comment drafts. If the post ends with
a question, the drafts ANSWER it. A human chooses one, edits it, and
comments themselves. This app NEVER comments automatically.
"""
import re

# NOTE: agent.writer is imported LAZILY inside generate_comments(),
# not at the top of this file. The top-level import caused
# "ImportError: cannot import name 'generate_comments' from partially
# initialized module 'agent.comments' (circular import)" on FastAPI
# Cloud (deployment fc32c3e, 2026-12-02) and killed the whole app at
# startup. Lazy import keeps this module loadable in any order.
HIRING_WORDS = ["hiring", "we are hiring", "open role", "looking for", "join our team", "vacancy"]
CELEBRATION_WORDS = [
    "milestone", "completed", "successfully completed", "trainee program",
    "congratulations", "congrats", "new chapter", "journey", "grateful",
    "thank you", "certificate", "graduated", "finished my",
]
ADVICE_WORDS = ["tip", "lesson", "learn", "mistake", "advice", "how to"]
ANNOUNCE_WORDS = ["launch", "announcing", "excited", "proud", "new product", "raised"]


def _derive_topic(text):
    """A short topic taken from the post itself (first line/sentence)."""
    first = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    first = re.split(r"[.?!]\s", first)[0].strip()
    return (first[:80] + "…") if len(first) > 80 else first


def _extract_question(text):
    """The question the post ends with, if any (last '?' sentence)."""
    stripped = (text or "").strip()
    if "?" not in stripped:
        return ""
    # The last sentence that ends with a question mark.
    parts = re.split(r"(?<=[?])\s+", stripped)
    for part in reversed(parts):
        if part.strip().endswith("?"):
            return part.strip()[-300:]
    return ""


def analyse_recruiter_post(text):
    """Return tone/topic/intent for a recruiter post. Rule-based, honest.

    The topic is taken from the post itself -- there is no separate
    topic field any more. If the post ends with a question, that is
    detected here so the comments can ANSWER it instead of writing
    a generic comment.
    """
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

    question = _extract_question(text)
    is_question = bool(question)
    if is_question:
        # A question post is answered, not just commented on.
        topic = f"Question post: {question[:80]}"

    if is_question:
        tone = "questioning -- they want replies, a direct answer works best"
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
        "is_question": is_question,
        "question": question,
        "post_topic": _derive_topic(text),
        "suggested_approach": (
            "Answer the question directly from your own experience -- "
            "give one short, real answer with a project example, not a "
            "generic comment."
            if is_question
            else "Congratulate them, mention one specific detail from the post "
            "(company, program, or mentor), then ask a short follow-up question."
            if intent == "celebration"
            else "Agree with one specific point, add one real example from your "
            "own projects, then ask a short follow-up question."
            if intent in ("advice", "general")
            else "Show genuine interest, mention one relevant project, "
            "and ask about the role or the team -- do not paste a CV here."
        ),
    }


def generate_comments(topic=None, profile=None, post_text="", api_key=None, model=None):
    """Analyse the post and return 3 comment drafts + the analysis.

    Only the pasted post is needed now: the topic is derived from it
    and a trailing question is detected automatically. `topic` is kept
    as an optional first argument for old callers -- when post_text is
    given it wins.
    """
    if profile is None:
        profile = {}
    # Lazy import: see the note at the top of this file. Importing
    # writer at module level made this module fail to load on
    # FastAPI Cloud (circular import, deployment fc32c3e).
    from agent.writer import generate_comment

    text = post_text or topic or ""
    analysis = analyse_recruiter_post(text)
    comments = generate_comment(
        analysis.get("post_topic") or topic or "",
        profile,
        post_text=text,
        analysis=analysis,
        api_key=api_key,
        model=model,
    )
    return {"analysis": analysis, "comments": comments}
