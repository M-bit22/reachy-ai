"""Saved cover letters.

The cover-letter endpoint used to generate a letter and return it
without saving anything — leave the page and the letter was gone.
Every generated letter is now saved here (data/cover_letters.json),
one letter per job id, so the user can open it again later from the
dedicated Cover Letters page. Same storage pattern as jobs.py (DATA_DIR from
agent.store, which already resolves the cloud data path).

Each letter is ALSO saved as a PDF (data/cover_letters/<job_id>.pdf),
generated with reportlab when the letter is saved, re-generated when
the text is edited, and deleted together with the letter.
"""
import os
import re
from datetime import date, datetime

from agent.store import DATA_DIR, _load_json, _save_json, load_profile, resolve_file

COVER_LETTERS_FILE = os.path.join(DATA_DIR, "cover_letters.json")
COVER_LETTERS_PDF_DIR = os.path.join(DATA_DIR, "cover_letters")


def _cover_letters_file():
    """cover_letters.json for the current request (own folder when
    logged in, shared file in legacy mode)."""
    return resolve_file("cover_letters.json", COVER_LETTERS_FILE)


def _cover_letters_pdf_dir():
    """Per-user folder for the saved PDFs."""
    return resolve_file("cover_letters", COVER_LETTERS_PDF_DIR)


def _safe_job_id(job_id):
    """A job id is only used as a file name — strip anything that
    could escape the cover_letters folder."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(job_id))


def pdf_path(job_id):
    return os.path.join(_cover_letters_pdf_dir(), f"{_safe_job_id(job_id)}.pdf")


def _escape(text):
    """Escape the few characters reportlab paragraphs treat as markup."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _letter_paragraphs(text, profile_name=""):
    """Split letter text into paragraphs (blank lines separate them),
    and drop a greeting / closing the writer already added — the PDF
    template adds its own "Dear Hiring Team," and "Sincerely," so
    they must not appear twice."""
    lines = [line.strip() for line in (text or "").split("\n")]
    # Drop a leading greeting line ("Dear Hiring Team,", ...).
    while lines and lines[0].lower().startswith("dear "):
        lines.pop(0)
    # Drop trailing closing lines ("Sincerely,", "Best regards,",
    # "Kind regards,", the name, ...).
    closings = ("sincerely,", "best regards,", "kind regards,", "regards,", "thank you,")
    name_prefix = (profile_name or "").strip().lower()
    while lines and (
        lines[-1].lower() in closings
        or (name_prefix and lines[-1].lower().startswith(name_prefix))
    ):
        lines.pop()
    # Join back, then split on blank lines into real paragraphs.
    paragraphs = []
    current = []
    for line in lines:
        if line:
            current.append(line)
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return paragraphs


def _pretty_date(iso_date):
    """2026-12-02 -> 2 December 2026 (falls back to the raw value)."""
    try:
        parsed = datetime.strptime(iso_date, "%Y-%m-%d")
        return f"{parsed.day} {parsed.strftime('%B %Y')}"
    except (TypeError, ValueError):
        return iso_date or ""


def _linkedin_short(linkedin):
    """Full LinkedIn URL -> short form for the contact line
    ("https://www.linkedin.com/in/name/" -> "linkedin.com/in/name")."""
    value = (linkedin or "").strip()
    value = re.sub(r"^https?://", "", value)
    value = re.sub(r"^www\.", "", value)
    return value.rstrip("/")


def _write_pdf(entry):
    """Build the PDF for one saved letter as a real, professional
    cover letter: name header, contact line, date, addressee,
    "Re:" line, greeting, letter paragraphs, closing signature.

    The header comes from the user's profile (data/profile.json),
    not from a hardcoded name — a different user gets their own
    name, location, email and LinkedIn in the letter. Empty fields
    are left out of the contact line, with no dangling "·"."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

    os.makedirs(_cover_letters_pdf_dir(), exist_ok=True)
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "CoverName", parent=styles["Normal"],
        fontName="Helvetica-Bold", fontSize=20, leading=24,
        spaceAfter=4,
    )
    contact_style = ParagraphStyle(
        "CoverContact", parent=styles["Normal"],
        fontName="Helvetica", fontSize=10, leading=13,
        textColor="#444444", spaceAfter=10,
    )
    meta_style = ParagraphStyle(
        "CoverMeta", parent=styles["Normal"],
        fontName="Helvetica", fontSize=11, leading=15, spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "CoverBody", parent=styles["BodyText"],
        fontSize=11, leading=16, spaceAfter=10,
    )

    profile = load_profile()
    name = (profile.get("name") or "").strip() or "Cover letter"
    contact_parts = [
        part
        for part in (
            (profile.get("location") or "").strip(),
            (profile.get("email") or "").strip(),
            _linkedin_short(profile.get("linkedin", "")),
        )
        if part
    ]
    contact_line = " &middot; ".join(_escape(part) for part in contact_parts)

    company = entry.get("company", "") or ""
    title = entry.get("title", "") or "Cover letter"

    story = [
        Paragraph(_escape(name), name_style),
    ]
    if contact_line:
        story.append(Paragraph(contact_line, contact_style))
    story += [
        HRFlowable(width="100%", thickness=1, color="#888888", spaceAfter=14),
        Paragraph(_pretty_date(entry.get("created", "")), meta_style),
        Spacer(1, 10),
        Paragraph(f"Hiring Team, {company}" if company else "Hiring Team,", meta_style),
        Paragraph(f"Re: {title}", meta_style),
        Spacer(1, 10),
        Paragraph("Dear Hiring Team,", body_style),
    ]
    for paragraph in _letter_paragraphs(
        entry.get("cover_letter", ""), profile_name=(profile.get("name") or "").strip()
    ):
        story.append(Paragraph(_escape(paragraph), body_style))
    story += [
        Paragraph("Sincerely,", body_style),
        Paragraph(_escape(name), body_style),
    ]

    doc = SimpleDocTemplate(
        pdf_path(entry["job_id"]),
        pagesize=A4,
        leftMargin=2.5 * cm,
        rightMargin=2.5 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
        title=f"Cover letter — {title}",
        author=name,
    )
    doc.build(story)


def get_cover_letter_pdf_path(job_id):
    """Path to the saved PDF, or None when there is no saved letter/PDF."""
    if get_cover_letter(job_id) is None:
        return None
    path = pdf_path(job_id)
    return path if os.path.exists(path) else None


def load_cover_letters():
    """All saved letters, newest first."""
    letters = _load_json(_cover_letters_file(), [])
    return sorted(letters, key=lambda letter: letter.get("created", ""), reverse=True)


def get_cover_letter(job_id):
    """One saved letter by job id, or None."""
    for letter in _load_json(_cover_letters_file(), []):
        if letter.get("job_id") == job_id:
            return letter
    return None


def save_cover_letter(job_id, title, company, text, model):
    """Save (or overwrite) the letter for one job. One letter per job.
    Also writes (or overwrites) its PDF."""
    letters = _load_json(_cover_letters_file(), [])
    entry = {
        "job_id": job_id,
        "title": title,
        "company": company,
        "cover_letter": text,
        "model": model,
        "created": date.today().isoformat(),
    }
    letters = [letter for letter in letters if letter.get("job_id") != job_id]
    letters.append(entry)
    _save_json(_cover_letters_file(), letters)
    _write_pdf(entry)
    return entry


def update_cover_letter(job_id, text):
    """Replace the text of a saved letter, or None if it does not exist.
    Re-generates the PDF with the new text."""
    letters = _load_json(_cover_letters_file(), [])
    for letter in letters:
        if letter.get("job_id") == job_id:
            letter["cover_letter"] = text
            _save_json(_cover_letters_file(), letters)
            _write_pdf(letter)
            return letter
    return None


def delete_cover_letter(job_id):
    """Delete a saved letter and its PDF. True when one was removed."""
    letters = _load_json(_cover_letters_file(), [])
    kept = [letter for letter in letters if letter.get("job_id") != job_id]
    if len(kept) == len(letters):
        return False
    _save_json(_cover_letters_file(), kept)
    path = pdf_path(job_id)
    if os.path.exists(path):
        os.remove(path)
    return True
