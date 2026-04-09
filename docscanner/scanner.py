"""OCR scanner — extracts text from PDFs and images."""

import hashlib
import logging
from pathlib import Path
from typing import Tuple

from PIL import Image

logger = logging.getLogger(__name__)


def compute_checksum(file_path: str) -> str:
    """Compute SHA-256 checksum of a file."""
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def scan_document(
    file_path: str,
    tesseract_cmd: str = None,
    languages: list = None,
    pdf_dpi: int = 300,
) -> Tuple[str, int]:
    """Scan a document file and extract text via OCR.

    Returns:
        Tuple of (extracted_text, page_count)
    """
    import pytesseract

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    lang = "+".join(languages or ["eng"])
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _scan_pdf(file_path, lang, pdf_dpi)
    elif suffix in (".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"):
        return _scan_image(file_path, lang)
    else:
        logger.warning("Unsupported file format: %s", suffix)
        return "", 1


def _scan_pdf(file_path: str, lang: str, dpi: int) -> Tuple[str, int]:
    """Convert PDF pages to images and OCR each page."""
    import pytesseract
    from pdf2image import convert_from_path

    logger.info("Converting PDF to images at %d DPI: %s", dpi, file_path)
    images = convert_from_path(file_path, dpi=dpi)
    page_count = len(images)
    text_parts = []

    for i, image in enumerate(images):
        logger.info("OCR processing page %d/%d", i + 1, page_count)
        page_text = pytesseract.image_to_string(image, lang=lang)
        text_parts.append(page_text.strip())

    return "\n\n".join(text_parts), page_count


def _scan_image(file_path: str, lang: str) -> Tuple[str, int]:
    """OCR a single image file."""
    import pytesseract

    logger.info("OCR processing image: %s", file_path)
    image = Image.open(file_path)
    text = pytesseract.image_to_string(image, lang=lang)
    return text.strip(), 1
