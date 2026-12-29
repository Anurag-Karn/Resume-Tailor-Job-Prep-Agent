import re
from pathlib import Path
from pypdf import PdfReader

MAX_FILE_SIZE_MB = 5


def clean_text(raw_text: str) -> str:
    """Normalizes whitespace while keeping line breaks intact."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned.strip()


def read_resume_pdf(file_path: str) -> dict:
    """Safely reads a local PDF resume and returns cleaned text plus metadata."""
    path = Path(file_path)

    if not path.exists() or not path.is_file():
        return {"ok": False, "error": f"File not found: '{file_path}'"}

    if path.suffix.lower() != ".pdf":
        return {"ok": False, "error": f"Expected a .pdf file, got '{path.suffix}'"}

    size_mb = path.stat().st_size / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        return {
            "ok": False,
            "error": f"File is too large ({size_mb:.1f} MB). Max allowed is {MAX_FILE_SIZE_MB} MB.",
        }

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            return {"ok": False, "error": "PDF is password-protected/encrypted."}

        pages_text = [page.extract_text() or "" for page in reader.pages]
        full_text = clean_text("\n".join(pages_text))

        if not full_text:
            return {
                "ok": False,
                "error": "No extractable text found (PDF may be a scanned image).",
            }

        return {
            "ok": True,
            "text": full_text,
            "page_count": len(reader.pages),
            "word_count": len(full_text.split()),
            "char_count": len(full_text),
        }
    except Exception as e:
        return {"ok": False, "error": f"Failed to read PDF: {e}"}