"""Saved cover letters tests: save/get, overwrite, update, delete."""
import agent.cover_letters as cover_letters
from agent.cover_letters import (
    delete_cover_letter,
    get_cover_letter,
    load_cover_letters,
    save_cover_letter,
    update_cover_letter,
)


def _use_tmp_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cover_letters, "COVER_LETTERS_FILE", str(tmp_path / "cover_letters.json"))
    monkeypatch.setattr(cover_letters, "COVER_LETTERS_PDF_DIR", str(tmp_path / "cover_letters"))


def test_save_creates_a_pdf(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Dear Hiring Team,\n\nI am a good fit.", "offline-template")
    pdf = tmp_path / "cover_letters" / "job1.pdf"
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"  # a real PDF file, not text
    # A professional letter (name header, contact line, paragraphs) is
    # far bigger than the old plain printout.
    assert len(pdf.read_bytes()) >= 1500
    assert cover_letters.get_cover_letter_pdf_path("job1") == str(pdf)
    assert cover_letters.get_cover_letter_pdf_path("missing-id") is None


def test_multi_paragraph_letter_pdf(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    text = (
        "Dear Hiring Team,\n\n"
        "I am writing to apply for the Junior AI Engineer role at Elexoft. "
        "I recently completed my B.S. in Computer Science.\n\n"
        "I built RAG chatbots with LangChain and Gemini embeddings, and "
        "a fake-news detector that reached 98.7% accuracy.\n\n"
        "Sincerely,\nMuhammad Ali Waqas"
    )
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", text, "gemini-3.8-flash")
    pdf = tmp_path / "cover_letters" / "job1.pdf"
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"
    assert len(pdf.read_bytes()) >= 1500


def test_overwrite_and_update_regenerate_the_pdf(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "First version.", "offline-template")
    pdf = tmp_path / "cover_letters" / "job1.pdf"
    first_bytes = pdf.read_bytes()
    assert first_bytes[:5] == b"%PDF-"
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Second version.", "offline-template")
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"
    update_cover_letter("job1", "Edited version.")
    assert pdf.exists()
    assert pdf.read_bytes()[:5] == b"%PDF-"


def test_delete_removes_the_pdf_too(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Text.", "offline-template")
    pdf = tmp_path / "cover_letters" / "job1.pdf"
    assert pdf.exists()
    assert delete_cover_letter("job1") is True
    assert not pdf.exists()
    assert cover_letters.get_cover_letter_pdf_path("job1") is None


def test_save_then_get_returns_the_letter(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    saved = save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Dear Hiring Team,", "gemini-3.8-flash")
    assert saved["job_id"] == "job1"
    assert saved["cover_letter"] == "Dear Hiring Team,"
    assert saved["created"]  # ISO date string is set
    found = get_cover_letter("job1")
    assert found is not None
    assert found["title"] == "Junior AI Engineer"
    assert found["company"] == "Elexoft"
    assert load_cover_letters()[0]["job_id"] == "job1"


def test_saving_same_job_twice_overwrites(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "First version.", "offline-template")
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Second version.", "offline-template")
    letters = load_cover_letters()
    assert len(letters) == 1  # one letter per job, not two
    assert letters[0]["cover_letter"] == "Second version."


def test_update_changes_text(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Old text.", "offline-template")
    updated = update_cover_letter("job1", "Edited text.")
    assert updated is not None
    assert updated["cover_letter"] == "Edited text."
    assert get_cover_letter("job1")["cover_letter"] == "Edited text."
    assert update_cover_letter("missing-id", "Nope.") is None


def test_delete_removes_it(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    save_cover_letter("job1", "Junior AI Engineer", "Elexoft", "Text.", "offline-template")
    save_cover_letter("job2", "Flutter Developer", "Logics Yard", "Text 2.", "offline-template")
    assert delete_cover_letter("job1") is True
    assert get_cover_letter("job1") is None
    assert len(load_cover_letters()) == 1
    assert delete_cover_letter("job1") is False  # already gone


def test_get_unknown_id_returns_none(tmp_path, monkeypatch):
    _use_tmp_file(tmp_path, monkeypatch)
    assert get_cover_letter("no-such-job") is None
    assert load_cover_letters() == []
