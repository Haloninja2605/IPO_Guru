import os
import re
from pathlib import Path

import fitz


class PDFValidationError(ValueError):
    pass


_ACTIVE_PDF_TOKENS = (
    b"/JavaScript",
    b"/JS",
    b"/Launch",
    b"/OpenAction",
    b"/AA",
    b"/EmbeddedFile",
    b"/RichMedia",
    b"/SubmitForm",
    b"/ImportData",
    b"/GoToR",
    b"/Rendition",
    b"/Sound",
    b"/Movie",
    b"/3D",
    b"/XFA",
)
_ACTIVE_PDF_PATTERN = re.compile(
    rb"/(?:JavaScript|JS|Launch|OpenAction|AA|EmbeddedFile|RichMedia|"
    rb"SubmitForm|ImportData|GoToR|Rendition|Sound|Movie|3D|XFA)"
    rb"(?![A-Za-z0-9])"
)


def _contains_active_content(file_path: Path) -> bool:
    overlap = max(map(len, _ACTIVE_PDF_TOKENS)) + 2
    carry = b""
    with file_path.open("rb") as pdf_file:
        while chunk := pdf_file.read(1024 * 1024):
            data = carry + chunk
            if _ACTIVE_PDF_PATTERN.search(data):
                return True
            carry = data[-overlap:]
    return False


def _has_valid_eof(file_path: Path) -> bool:
    size = file_path.stat().st_size
    with file_path.open("rb") as pdf_file:
        pdf_file.seek(max(0, size - 1024))
        tail = pdf_file.read()
    eof_index = tail.rfind(b"%%EOF")
    return eof_index >= 0 and not tail[eof_index + len(b"%%EOF") :].strip()


def sanitize_pdf(file_path: str | os.PathLike, max_pages: int = 1200) -> int:
    path = Path(file_path)
    if not path.is_file():
        raise PDFValidationError("The uploaded PDF could not be read.")

    try:
        with path.open("rb") as pdf_file:
            if pdf_file.read(5) != b"%PDF-":
                raise PDFValidationError("The uploaded file is not a valid PDF.")
        if _contains_active_content(path):
            raise PDFValidationError(
                "The PDF contains unsupported active content and was rejected."
            )
        if not _has_valid_eof(path):
            raise PDFValidationError("The PDF is incomplete or malformed.")
    except OSError as exc:
        raise PDFValidationError("The uploaded PDF could not be read.") from exc

    try:
        document = fitz.open(path)
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise PDFValidationError("The PDF is malformed or cannot be opened.") from exc

    try:
        if document.is_encrypted:
            raise PDFValidationError("Encrypted PDFs are not supported.")
        page_count = document.page_count
        if page_count > max_pages:
            raise PDFValidationError(
                f"The PDF has too many pages (maximum {max_pages})."
            )
        return page_count
    finally:
        document.close()
