"""Saved cover letters.

The cover-letter endpoint used to generate a letter and return it
without saving anything — leave the page and the letter was gone.
Every generated letter is now saved here (data/cover_letters.json),
one letter per job id, so the user can open it again later from the
Job Radar page. Same storage pattern as jobs.py (DATA_DIR from
agent.store, which already resolves the cloud data path).

Each letter is ALSO saved as a PDF (data/cover_letters/<job_id>.pdf),
generated with reportlab when the letter is saved, re-generated when
the text is edited, and deleted together with the letter.
"""
import os
import re
from datetime import date

from agent.store import DATA_DIR, _load_json, _save_json

COVER_LETTERS_FILE = os.path.join(DATA_DIR, "cover_letters.json")
COVER_LETTERS_PDF_DIR = os.path.join(DATA_DIR, "cover_letters")


def _safe_job_id(job_id):
    """A job id is only used as a file name — strip anything that
    could escape the cover_letters folder."""
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(job_id))


def pdf_path(job_id):
    return os.path.join(COVER_LETTERS_PDF_DIR, f"{_safe_job_id(job_id)}.pdf")


def _write_pdf(entry):
    """Build the PDF for one saved letter: title + company heading,
    the letter text in paragraphs, footer with the date."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    os.makedirs(COVER_LETTERS_PDF_DIR, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("CoverTitle", parent=styles["Title"], fontSize=18, spaceAfter=2)
    company_style = ParagraphStyle("CoverCompany", parent=styles["Heading2"], fontSize=13, spaceAfter=14)
    body_style = ParagraphStyle("CoverBody", parent=styles["BodyText"], fontSize=11, leading=16, spaceAfter=10)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 9)
        canvas.drawString(2 * cm, 1.5 * cm, f"Saved on {entry.get('created', '')} — Reachy AI")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        pdf_path(entry["job_id"]),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2.5 * cm,
        title=f"Cover letter — {entry.get('title', '')}",
    )
    story = [
        Paragraph(entry.get("title", "Cover letter"), title_style),
        Paragraph(entry.get("company", ""), company_style),
    ]
    for block in (entry.get("cover_letter", "") or "").split("\n"):
        text = block.strip()
        if text:
            # Escape the few characters reportlab paragraphs treat as markup.
            text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            story.append(Paragraph(text, body_style))
        else:
            story.append(Spacer(1, 6))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def get_cover_letter_pdf_path(job_id):
    """Path to the saved PDF, or None when there is no saved letter/PDF."""
    if get_cover_letter(job_id) is None:
        return None
    path = pdf_path(job_id)
    return path if os.path.exists(path) else None


def load_cover_letters():
    """All saved letters, newest first."""
    letters = _load_json(COVER_LETTERS_FILE, [])
    return sorted(letters, key=lambda letter: letter.get("created", ""), reverse=True)


def get_cover_letter(job_id):
    """One saved letter by job id, or None."""
    for letter in _load_json(COVER_LETTERS_FILE, []):
        if letter.get("job_id") == job_id:
            return letter
    return None


def save_cover_letter(job_id, title, company, text, model):
    """Save (or overwrite) the letter for one job. One letter per job.
    Also writes (or overwrites) its PDF."""
    letters = _load_json(COVER_LETTERS_FILE, [])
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
    _save_json(COVER_LETTERS_FILE, letters)
    _write_pdf(entry)
    return entry


def update_cover_letter(job_id, text):
    """Replace the text of a saved letter, or None if it does not exist.
    Re-generates the PDF with the new text."""
    letters = _load_json(COVER_LETTERS_FILE, [])
    for letter in letters:
        if letter.get("job_id") == job_id:
            letter["cover_letter"] = text
            _save_json(COVER_LETTERS_FILE, letters)
            _write_pdf(letter)
            return letter
    return None


def delete_cover_letter(job_id):
    """Delete a saved letter and its PDF. True when one was removed."""
    letters = _load_json(COVER_LETTERS_FILE, [])
    kept = [letter for letter in letters if letter.get("job_id") != job_id]
    if len(kept) == len(letters):
        return False
    _save_json(COVER_LETTERS_FILE, kept)
    path = pdf_path(job_id)
    if os.path.exists(path):
        os.remove(path)
    return True
