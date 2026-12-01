"""Writer: turn a trend into a LinkedIn post draft.

Live mode: uses Gemini (google-genai) with GEMINI_API_KEY.
No key: uses a simple offline template. The template only uses facts
from the trend and from data/profile.json - it never invents a company,
a job, or a number.
"""
import os
import threading
import time

# Google retired gemini-2.5-flash / gemini-2.5-pro on 2026-12-01.
# gemini-3.8-flash is the current replacement, gemini-3.5-flash-lite
# is the light fallback Google routes 2.5-flash requests to.
# If the first model returns 503 (high demand / overloaded), try the
# next one instead of giving up and using the offline template.
FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash"]

# One Gemini model gets 20 seconds; a whole generation gets 45.
# A live draft once took 125s and died with HTTP 524 (Cloudflare gave
# up) because generate_content has no reliable per-call timeout and a
# 503/overload can make one call hang for minutes. After 45s the
# offline template answers as a SUCCESS -- a slow AI must never
# leave the user staring at "Agent is working…" for 2 minutes.
GEMINI_CALL_TIMEOUT_SECONDS = 20
GEMINI_TOTAL_TIMEOUT_SECONDS = 45
GEMINI_MAX_MODELS = 2


def _call_with_timeout(fn, timeout_seconds):
    """Run fn() in a daemon thread, wait at most timeout_seconds for it.

    Same pattern as agent/jobs.py (kept here instead of importing it:
    jobs.py imports FALLBACK_MODELS from this module, so importing
    jobs here would be circular). A hung Gemini call cannot block the
    server; the caller just moves on to the next model / the template.
    Returns (True, result) or (False, error).
    """
    box = {}

    def _run():
        try:
            box["result"] = fn()
        except Exception as error:  # noqa: BLE001 - reported to the caller
            box["error"] = error

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    thread.join(timeout_seconds)
    if thread.is_alive():
        return False, TimeoutError(f"Gemini call timed out after {timeout_seconds}s")
    if "error" in box:
        return False, box["error"]
    return True, box.get("result")


def _template_post(trend, profile):
    """Offline draft. Simple, honest, first-person, 1-2 years of experience."""
    projects = profile.get("projects", [])
    project_names = ", ".join(p["name"] for p in projects[:3])
    sources = trend.get("sources", [])
    source_lines = "\n".join(f"- {s.get('title', '')}: {s.get('url', '')}" for s in sources)
    return (
        f"{trend['title']}.\n\n"
        "I have been seeing this a lot in my own work over the last 1-2 years.\n\n"
        f"{trend['summary']}\n\n"
        "In my projects, I learned the same lesson. "
        f"For example, in {project_names}, the simple version that worked "
        "and could be explained beat the complex version every time.\n\n"
        "My lesson: build small, test it with real data, and show your work. "
        "That is what earns trust.\n\n"
        "What are you seeing in your own work - are teams still chasing demos, "
        "or are they now asking for proof?\n\n"
        "#AIEngineer #ArtificialIntelligence #MachineLearning #RAG #GenAI #Python\n\n"
        f"Sources:\n{source_lines}"
    )


def generate_post(trend, profile, api_key=None, model=None):
    """Generate a post draft. Returns the draft text.

    Tries the requested model first, then the fallback models.
    A 503 UNAVAILABLE ("high demand") is a temporary Google-side
    overload, not a wrong model name - a missing model would be 404.

    Bounded in time: at most 2 models, 20 seconds each, 45 seconds
    total. If Gemini is slow or fails, the offline template is
    returned as a SUCCESSFUL result, never an error, never a hang.
    """
    first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    # Try the chosen model first, then the others, without repeating it.
    models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
    models_to_try = models_to_try[:GEMINI_MAX_MODELS]
    if not api_key:
        return _template_post(trend, profile)
    try:
        from google import genai

        client = genai.Client(api_key=api_key)
        prompt = (
            "Write a short LinkedIn post, in simple professional English, "
            "first-person, sounding like an AI engineer with 1-2 years of experience. "
            "Do NOT invent a company, a job, a salary, or a statistic. "
            "Only use these facts:\n"
            f"Trend: {trend['title']} - {trend['summary']}\n"
            f"My real projects: {profile.get('projects', [])}\n"
            f"Sources: {trend.get('sources', [])}\n"
            "End with one question for readers and 5-6 hashtags. Keep it under 250 words."
        )
        deadline = time.monotonic() + GEMINI_TOTAL_TIMEOUT_SECONDS
        last_error = None
        for try_model in models_to_try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            call_timeout = min(GEMINI_CALL_TIMEOUT_SECONDS, remaining)
            ok, result = _call_with_timeout(
                lambda m=try_model: client.models.generate_content(
                    model=m, contents=prompt
                ),
                call_timeout,
            )
            if not ok:
                last_error = result
                print(f"Gemini {try_model} failed: {result}")
                continue
            text = (result.text or "").strip()
            if text:
                if try_model != first_model:
                    print(f"Gemini: {first_model} was busy, used {try_model} instead.")
                return text
        print(f"Gemini failed on all models, using offline template: {last_error}")
        return _template_post(trend, profile)
    except Exception as error:  # noqa: BLE001 - fall back to the safe template
        print(f"Gemini failed, using offline template: {error}")
        return _template_post(trend, profile)


def generate_comment(topic, profile, post_text="", analysis=None, api_key=None, model=None):
    """Generate 3 short comment drafts for a post.

    Live mode: ask Gemini, with the actual post text, so the comments
    mention something specific from the post (company, program,
    milestone, mentor names) instead of canned lines. No key / Gemini
    fails: use topical templates that at least use the post's intent
    and topic -- never the old hardcoded demo/evals lines.
    """
    intent = (analysis or {}).get("intent", "")
    question = (analysis or {}).get("question", "")
    is_question = bool((analysis or {}).get("is_question") or question)
    if api_key:
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
            models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
            # A post ending in a question wants ANSWERS, not a generic comment.
            question_rule = (
                f'The post ENDS WITH A QUESTION: "{question}" '
                "All 3 comments must be direct REPLIES that ANSWER that "
                "question, each giving a different short answer from my real "
                "experience or projects. Start directly with the answer. "
                "Do NOT congratulate them, do NOT say 'congrats', "
                "'congratulations' or 'milestone', do NOT write a generic "
                "comment -- answer the question."
                if is_question
                else ""
            )
            prompt = (
                "Write 3 short LinkedIn comment drafts for this post. "
                "Each comment is 1-2 sentences, under 40 words, simple professional "
                "English, first-person, sounding like an AI engineer with 1-2 years "
                "of experience. Make all 3 different from each other.\n"
                f"Post intent: {intent or 'general'}. Post topic: {topic}.\n"
                f"Post text: {(post_text or topic)[:1500]}\n"
                f"My real projects: {[p.get('name') for p in profile.get('projects', [])]}\n"
                f"{question_rule}\n"
                "Rules: mention ONE specific detail from the post (company, program, "
                "milestone, or a person's name if given). If it is a milestone or "
                "completed program, congratulate them first. Do NOT invent a company, "
                "a job, or a statistic. Do NOT paste a CV or ask for a job. Do NOT "
                "talk about demos, evals, or testing unless the post is about that. "
                "Return ONLY the 3 comments, one per line, no numbers, no labels."
            )
            # Same 45-second bound as generate_post: a slow Gemini must
            # fall back to the topical templates, never hang the page.
            models_to_try = models_to_try[:GEMINI_MAX_MODELS]
            deadline = time.monotonic() + GEMINI_TOTAL_TIMEOUT_SECONDS
            last_error = None
            for try_model in models_to_try:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                call_timeout = min(GEMINI_CALL_TIMEOUT_SECONDS, remaining)
                ok, result = _call_with_timeout(
                    lambda m=try_model: client.models.generate_content(
                        model=m, contents=prompt
                    ),
                    call_timeout,
                )
                if not ok:
                    last_error = result
                    print(f"Gemini comment {try_model} failed: {result}")
                    continue
                text = (result.text or "").strip()
                lines = [ln.strip(" -•\t") for ln in text.splitlines() if ln.strip()]
                lines = [ln for ln in lines if len(ln) > 15][:3]
                if len(lines) == 3:
                    return lines
            print(f"Gemini comments failed on all models: {last_error}")
        except Exception as error:  # noqa: BLE001 - fall back to templates
            print(f"Gemini comments failed: {error}")
    return _template_comments(topic, profile, post_text, analysis)


def _template_comments(topic, profile, post_text="", analysis=None):
    """Topical offline comments -- use the post, not canned lines."""
    intent = (analysis or {}).get("intent", "")
    question = (analysis or {}).get("question", "")
    is_question = bool((analysis or {}).get("is_question") or question)
    text = f"{topic} {post_text or ''}".lower()
    # The topic is now derived from the post itself (its first
    # sentence, up to 80 chars) -- too long to drop into a sentence
    # ("Congratulations on I have successfully completed..."). Use a
    # short noun when it does not fit.
    short_topic = topic if len(topic) <= 40 else None
    if is_question:
        # The post ends with a question: answer it, three different ways.
        return [
            "Good question — from my own work, the practical answer is to start small and test with real data. In my RAG projects, the simple version that worked and could be explained always beat the complex one.",
            "In my experience, the answer is proof, not promises. I learned this building my University Policy Q&A and CryptoInsight backends — teams trust what they can see working on real data.",
            "I would say: build a small working version first, measure it, then grow it. That is what I did in my own projects, and it is the fastest way to a real answer.",
        ]
    if intent == "celebration" or any(
        w in text for w in ("milestone", "completed", "congratulations", "trainee", "journey")
    ):
        return [
            f"Congratulations on {short_topic or 'this milestone'} — completing a program like that takes real work, not just classes. Wishing you the best for the next chapter.",
            "Really inspiring to read this. Learning from experienced professionals and working on real projects is where the learning actually happens — that part stood out to me.",
            "Congrats! I am on a similar AI/ML path myself, building RAG projects to prove what I have learned. What project from the program taught you the most?",
        ]
    if intent == "hiring":
        return [
            f"Thanks for sharing this opportunity — {short_topic or 'this role'} sounds like a great role for someone getting started in AI.",
            "Really interesting role. I have been building RAG and LLM backends for the last 1-2 years — would love to learn more about what the team is looking for.",
            "Great to see teams hiring for this. What does the day-to-day work look like for this role?",
        ]
    return [
        f"Really useful point in {short_topic or 'this post'}, thank you for sharing this.",
        "This matches what I have seen too — the practical, hands-on part is where the real learning happens.",
        "Great post. I am learning this area right now and building small projects to prove it. Would love to hear more about how you approached this.",
    ]
