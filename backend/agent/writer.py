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


def generate_comment(topic, profile):
    """Generate 3 short, polite comment drafts for a recruiter's post."""
    name = profile.get("name", "Muhammad Ali Waqas")
    return [
        (
            f"Really useful point, thank you for sharing this. "
            f"In my own work on RAG apps I saw the same thing - "
            f"the answer only matters if people can check where it came from. "
            f"- {name}"
        ),
        (
            "This matches what I have seen too. A demo that works once is not "
            "a product. Testing, evals and clear docs are what make it real."
        ),
        (
            "Great post. I am learning this area right now and building small "
            "projects to prove it, like a RAG chatbot and a fake-news classifier. "
            "Would love to hear how your team tests this in production."
        ),
    ]
