"""Text extraction for uploaded resumes (PDF / DOCX)."""
import io

MAX_BYTES = 20 * 1024 * 1024  # absolute hard ceiling; the configurable cap is enforced at the endpoint


def _pdf_text(data: bytes) -> str:
    import fitz  # PyMuPDF
    parts = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            parts.append(page.get_text())
    return "\n".join(parts)


def _docx_text(data: bytes) -> str:
    import docx
    doc = docx.Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def extract_text(filename: str, content_type: str, data: bytes) -> str:
    """Return extracted text or raise ValueError with a user-facing message."""
    lower = (filename or "").lower()
    size = len(data or b"")
    if size == 0:
        raise ValueError("The file is empty.")
    if size > MAX_BYTES:
        raise ValueError("The file exceeds the maximum supported size.")

    is_pdf = lower.endswith(".pdf") or (content_type or "") == "application/pdf"
    is_docx = lower.endswith(".docx") or "wordprocessingml" in (content_type or "")
    if lower.endswith(".doc") and not lower.endswith(".docx"):
        raise ValueError("Legacy .doc files are not supported — please save as PDF or DOCX and re-upload.")
    if not is_pdf and not is_docx:
        raise ValueError("Unsupported file type — only PDF and DOCX resumes are accepted.")

    try:
        text = _pdf_text(data) if is_pdf else _docx_text(data)
    except Exception:
        raise ValueError("The file appears to be corrupted or unreadable — text extraction failed.")
    if not (text or "").strip():
        raise ValueError("No readable text could be extracted (the file may be a scan or corrupted).")
    return text
