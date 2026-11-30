"""Run the daily agent from the command line (demo mode, no keys needed).

    python -m agent.run_daily --demo

Live mode (needs TAVILY_API_KEY and GEMINI_API_KEY in .env):
    python -m agent.run_daily

Runs the full Phase 3 workflow for the first trend and saves a draft
to data/drafts.json. It NEVER posts to LinkedIn.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent.workflow import run_daily_demo  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Reach Agent v2 - daily run")
    parser.add_argument("--demo", action="store_true", help="Use sample trends, no API keys")
    args = parser.parse_args()
    if args.demo:
        return run_daily_demo()
    # Live mode: same workflow, with real keys from the environment.
    from dotenv import load_dotenv

    from agent.researcher import get_today_trends
    from agent.store import load_profile
    from agent.workflow import run_workflow

    # Load .env from both project root and backend/ (backend wins).
    # See backend/main.py — previously only one location was loaded,
    # so keys in backend/.env were ignored and live mode fell back to SAMPLE.
    _here = os.path.dirname(os.path.abspath(__file__))
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(_here)), ".env"))
    load_dotenv(os.path.join(os.path.dirname(_here), ".env"), override=True)
    trends = get_today_trends(demo=False, api_key=os.environ.get("TAVILY_API_KEY", "") or None)
    if not trends:
        print("No trends found.")
        return 1
    result = run_workflow(
        trends[0],
        profile=load_profile(),
        api_key=os.environ.get("GEMINI_API_KEY", "") or None,
        model=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"),
    )
    for step in result["steps"]:
        print(f"  [{step['status']}] {step['name']}: {step['detail']}")
    print(f"Quality: {result['quality']['score']}/100, revised={result['revised']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
