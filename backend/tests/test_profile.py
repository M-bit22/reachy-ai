"""Profile tests: save/load round-trip, PUT validation, and the
cover-letter PDF header coming from the profile, not a hardcoded name."""
import agent.cover_letters as cover_letters
import agent.store as store
from agent.store import load_profile, save_profile


def _use_tmp_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "PROFILE_FILE", str(tmp_path / "profile.json"))
    monkeypatch.setattr(cover_letters, "COVER_LETTERS_FILE", str(tmp_path / "cover_letters.json"))
    monkeypatch.setattr(cover_letters, "COVER_LETTERS_PDF_DIR", str(tmp_path / "cover_letters"))


def test_save_then_load_round_trip(tmp_path, monkeypatch):
    _use_tmp_profile(tmp_path, monkeypatch)
    saved = save_profile(
        {
            "name": "Ayesha Khan",
            "title": "Data Engineer",
            "location": "Karachi, Pakistan",
            "email": "ayesha@example.com",
            "linkedin": "https://www.linkedin.com/in/ayesha-khan/",
            "github": "https://github.com/ayesha-k",
            "skills": ["Python", "SQL", "dbt"],
            "projects": [
                {"name": "Sales Forecaster", "description": "Forecasts weekly sales.", "url": "https://github.com/ayesha-k/sales-forecaster"},
            ],
        }
    )
    loaded = load_profile()
    assert loaded["name"] == "Ayesha Khan"
    assert loaded["title"] == "Data Engineer"
    assert loaded["skills"] == ["Python", "SQL", "dbt"]
    assert loaded["projects"][0]["name"] == "Sales Forecaster"
    # Both key spellings survive, so the writer (summary/github) and
    # the setup form (description/url) both work.
    assert loaded["projects"][0]["summary"] == "Forecasts weekly sales."
    assert loaded["projects"][0]["github"] == "https://github.com/ayesha-k/sales-forecaster"
    assert saved["name"] == "Ayesha Khan"


def test_empty_named_projects_are_dropped(tmp_path, monkeypatch):
    _use_tmp_profile(tmp_path, monkeypatch)
    saved = save_profile(
        {"name": "Test User", "projects": [{"name": "", "description": "no name"}, {"name": "Real One", "description": "x"}]}
    )
    assert [p["name"] for p in saved["projects"]] == ["Real One"]


def test_put_profile_requires_name(tmp_path, monkeypatch):
    _use_tmp_profile(tmp_path, monkeypatch)
    from fastapi.testclient import TestClient

    import main

    client = TestClient(main.app)
    headers = {"X-Reach-Token": "dev-token-change-me"}
    assert client.get("/api/profile", headers=headers).status_code == 200
    response = client.put("/api/profile", headers=headers, json={"name": "  ", "headline": "Dev"})
    assert response.status_code == 400
    response = client.put(
        "/api/profile",
        headers=headers,
        json={
            "name": "Ayesha Khan",
            "headline": "Data Engineer",
            "location": "Karachi, Pakistan",
            "email": "ayesha@example.com",
            "linkedin": "https://www.linkedin.com/in/ayesha-khan/",
            "github": "ayesha-k",
            "skills": ["Python", "SQL"],
            "projects": [{"name": "Sales Forecaster", "description": "Forecasts weekly sales.", "url": ""}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Ayesha Khan"
    assert body["headline"] == "Data Engineer"
    assert body["github"] == "https://github.com/ayesha-k"  # username -> full URL
    assert load_profile()["title"] == "Data Engineer"  # stored as `title`
    # The saved profile is what the writer and cover letters now read.
    assert load_profile()["projects"][0]["summary"] == "Forecasts weekly sales."


def test_cover_letter_pdf_uses_profile_name(tmp_path, monkeypatch):
    _use_tmp_profile(tmp_path, monkeypatch)
    save_profile(
        {
            "name": "Ayesha Khan",
            "location": "Karachi, Pakistan",
            "email": "ayesha@example.com",
            "linkedin": "https://www.linkedin.com/in/ayesha-khan/",
        }
    )
    cover_letters.save_cover_letter(
        "job9", "Junior Data Engineer", "DataCo",
        "Dear Hiring Team,\n\nI am a good fit for this role.\n\nSincerely,\nAyesha Khan",
        "offline-template",
    )
    pdf = tmp_path / "cover_letters" / "job9.pdf"
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"
    try:
        from pypdf import PdfReader
    except ImportError:
        return  # header text is checked in the smoke test instead
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf)).pages)
    assert "Ayesha Khan" in text
    assert "Karachi, Pakistan" in text
    assert "ayesha@example.com" in text
    assert "linkedin.com/in/ayesha-khan" in text
    assert "Muhammad Ali Waqas" not in text  # no hardcoded name leaks in
