"""Opt-in trusted single-measurement synthetic PDF fixture only."""
from io import BytesIO
from ..csv_import import parse
from ..ingestion import prepare


def candidate(raw, *, consent=False):
    if consent is not True:
        raise PermissionError("capture refused")
    if len(raw) > 8192 or not raw.startswith(b"%PDF-"):
        raise ValueError("unsupported PDF")
    from pypdf import PdfReader
    pdf = PdfReader(BytesIO(raw), strict=True)
    if pdf.is_encrypted or len(pdf.pages) != 1:
        raise ValueError("manual transcription required")
    text = pdf.pages[0].extract_text().strip()
    if not text.startswith("SYNTHETIC ") or len(text.splitlines()) != 1:
        raise ValueError("manual transcription required")
    return prepare(parse(text[10:]),raw,"pdf",f"page 1 chars 10-{len(text)}")
