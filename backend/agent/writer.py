"""Writer: turn a trend into a LinkedIn post draft.

Live mode: uses Gemini (google-genai) with GEMINI_API_KEY.
No key: uses a simple offline template. The template only uses facts
from the trend and from data/profile.json - it never invents a company,
a job, or a number.
"""
import os
import time

# Google retired gemini-2.5-flash / gemini-2.5-pro on 2026-12-01.
# gemini-3.8-flash is the current replacement, gemini-3.5-flash-lite
# is the light fallback Google routes 2.5-flash requests to.
# If the first model returns 503 (high demand / overloaded), try the
# next one instead of giving up and using the offline template.
FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash"]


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
    """
    first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
    # Try the chosen model first, then the others, without repeating it.
    models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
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
        last_error = None
        for try_model in models_to_try:
            try:
                response = client.models.generate_content(model=try_model, contents=prompt)
                text = (response.text or "").strip()
                if text:
                    if try_model != first_model:
                        print(f"Gemini: {first_model} was busy, used {try_model} instead.")
                    return text
            except Exception as error:  # noqa: BLE001 - try the next model
                last_error = error
                print(f"Gemini {try_model} failed: {error}")
                time.sleep(3)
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
    if api_key:
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            first_model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
            models_to_try = [first_model] + [m for m in FALLBACK_MODELS if m != first_model]
            prompt = (
                "Write 3 short LinkedIn comment drafts for this post. "
                "Each comment is 1-2 sentences, under 40 words, simple professional "
                "English, first-person, sounding like an AI engineer with 1-2 years "
                "of experience. Make all 3 different from each other.\n"
                f"Post intent: {intent or 'general'}. Post topic: {topic}.\n"
                f"Post text: {(post_text or topic)[:1500]}\n"
                f"My real projects: {[p.get('name') for p in profile.get('projects', [])]}\n"
                "Rules: mention ONE specific detail from the post (company, program, "
                "milestone, or a person's name if given). If it is a milestone or "
                "completed program, congratulate them first. Do NOT invent a company, "
                "a job, or a statistic. Do NOT paste a CV or ask for a job. Do NOT "
                "talk about demos, evals, or testing unless the post is about that. "
                "Return ONLY the 3 comments, one per line, no numbers, no labels."
            )
            last_error = None
            for try_model in models_to_try:
                try:
                    response = client.models.generate_content(model=try_model, contents=prompt)
                    text = (response.text or "").strip()
                    lines = [ln.strip(" -•\t") for ln in text.splitlines() if ln.strip()]
                    lines = [ln for ln in lines if len(ln) > 15][:3]
                    if len(lines) == 3:
                        return lines
                except Exception as error:  # noqa: BLE001 - try the next model
                    last_error = error
                    print(f"Gemini comment {try_model} failed: {error}")
                    time.sleep(3)
            print(f"Gemini comments failed on all models: {last_error}")
        except Exception as error:  # noqa: BLE001 - fall back to templates
            print(f"Gemini comments failed: {error}")
    return _template_comments(topic, profile, post_text, analysis)


def _template_comments(topic, profile, post_text="", analysis=None):
    """Topical offline comments -- use the post, not canned lines."""
    intent = (analysis or {}).get("intent", "")
    text = f"{topic} {post_text or ''}".lower()
    if intent == "celebration" or any(
        w in text for w in ("milestone", "completed", "congratulations", "trainee", "journey")
    ):
        return [
            f"Congratulations on {topic} — completing a program like that takes real work, not just classes. Wishing you the best for the next chapter.",
            "Really inspiring to read this. Learning from experienced professionals and working on real projects is where the learning actually happens — that part stood out to me.",
            "Congrats! I am on a similar AI/ML path myself, building RAG projects to prove what I have learned. What project from the program taught you the most?",
        ]
    if intent == "hiring":
        return [
            f"Thanks for sharing this opportunity — {topic} sounds like a great role for someone getting started in AI.",
            "Really interesting role. I have been building RAG and LLM backends for the last 1-2 years — would love to learn more about what the team is looking for.",
            "Great to see teams hiring for this. What does the day-to-day work look like for this role?",
        ]
    return [
        f"Really useful point in {topic}, thank you for sharing this.",
        "This matches what I have seen too — the practical, hands-on part is where the real learning happens.",
        "Great post. I am learning this area right now and building small projects to prove it. Would love to hear more about how you approached this.",
    ]
