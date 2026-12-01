"""My Resumes tests: metadata helpers, primary marking, delete, summary."""
import agent.resumes as resumes
from agent.resumes import (
    add_resume,
    build_profile_summary,
    delete_resume,
    get_resume,
    list_resumes,
    set_primary,
)

PROFILE = {
    "name": "Muhammad Ali Waqas",
    "title": "AI Engineer",
    "education": "B.S. Computer Science, University of the Punjab, Lahore, 2022-2026",
    "location": "Lahore, Pakistan",
    "seeking": "AI Engineer internship or junior role",
    "skills": ["Python", "RAG", "LangChain"],
    "projects": [{"name": "CryptoInsight"}, {"name": "TruthLens"}],
    "portfolio": "https://muhammad-ali-ai.vercel.app/",
    "github": "https://github.com/M-bit22",
    "linkedin": "https://www.linkedin.com/in/muhammad-ali-1ba826348/",
    "email": "muhammadali.work2314@gmail.com",
}


def _use_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(resumes, "RESUMES_FILE", str(tmp_path / "resumes.json"))
    monkeypatch.setattr(resumes, "RESUMES_DIR", str(tmp_path / "resumes"))


def test_add_resume_first_one_becomes_primary(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    resume, error = add_resume("Muhammad_Ali_Resume.pdf", 12345)
    assert error is None
    assert resume["filename"] == "Muhammad_Ali_Resume.pdf"
    assert resume["is_primary"] is True
    assert resume["stored_filename"].endswith(".pdf")
    assert get_resume(resume["id"]) is not None
    assert len(list_resumes()) == 1


def test_add_resume_rejects_bad_type_and_big_file(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    resume, error = add_resume("photo.png", 1000)
    assert resume is None
    assert error is not None and ".pdf" in error
    resume, error = add_resume("big.pdf", 6 * 1024 * 1024)
    assert resume is None
    assert error is not None and "5 MB" in error
    assert list_resumes() == []


def test_set_primary_switches_and_delete_removes(tmp_path, monkeypatch):
    _use_tmp(tmp_path, monkeypatch)
    first, _ = add_resume("first.pdf", 1000)
    second, _ = add_resume("second.docx", 2000)
    assert first["is_primary"] is True
    assert second["is_primary"] is False
    assert set_primary(second["id"])["is_primary"] is True
    assert get_resume(first["id"])["is_primary"] is False
    assert set_primary("missing") is None
    assert delete_resume(first["id"]) is True
    assert get_resume(first["id"]) is None
    assert delete_resume("missing") is False
    # The remaining resume becomes primary again.
    assert get_resume(second["id"])["is_primary"] is True


def test_build_profile_summary_uses_real_facts():
    summary = build_profile_summary(PROFILE)
    assert "Muhammad Ali Waqas" in summary
    assert "B.S. Computer Science" in summary
    assert "Python" in summary
    assert "CryptoInsight" in summary
    assert "TruthLens" in summary
    assert "currently pursuing" not in summary.lower()
    assert "https://muhammad-ali-ai.vercel.app/" in summary
