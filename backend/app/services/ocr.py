"""Extracts plain text from an uploaded document's decrypted bytes.

- PDFs: try native text extraction first (pdfplumber); if a page has no
  extractable text (i.e. it's a scanned image), fall back to OCR on that page.
- Images: run Tesseract OCR directly.
- Plain text: decoded as-is.
- Anything else: no text extracted (still stored/encrypted, just not searchable).
"""

import io

import pdfplumber
import pytesseract
from PIL import Image

TEXT_MIME_TYPES = {"text/plain", "text/csv", "text/markdown"}
IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/tiff", "image/bmp"}


def extract_text(content: bytes, mime_type: str) -> str:
    if mime_type == "application/pdf":
        return _extract_pdf_text(content)
    if mime_type in IMAGE_MIME_TYPES:
        return _ocr_image_bytes(content)
    if mime_type in TEXT_MIME_TYPES:
        return content.decode("utf-8", errors="replace")
    return ""


def _extract_pdf_text(content: bytes) -> str:
    pages: list[str] = []
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if not text.strip():
                image = page.to_image(resolution=300).original
                text = pytesseract.image_to_string(image)
            pages.append(text)
    return "\n\n".join(pages).strip()


def _ocr_image_bytes(content: bytes) -> str:
    image = Image.open(io.BytesIO(content))
    return pytesseract.image_to_string(image).strip()
