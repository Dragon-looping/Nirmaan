"""Service layer for text and PDF project input ingestion."""

import os
import tempfile
from pathlib import Path

from fastapi import UploadFile
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import Session

from app.models.enums import InputType
from app.models.project import Project, ProjectInput
from app.schemas.project import ProjectInputTextCreate
from app.utils.exceptions import (
    InvalidUploadError,
    PayloadTooLargeError,
    UnprocessablePDFError,
)

ALLOWED_PDF_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "application/octet-stream",
}
CHUNK_SIZE = 64 * 1024


def create_text_input(
    db: Session,
    project: Project,
    payload: ProjectInputTextCreate,
) -> ProjectInput:
    """Persist raw text input for a project."""
    cleaned = payload.raw_text.strip()
    if len(cleaned) < 10:
        raise InvalidUploadError(
            "Project idea text must contain at least 10 non-whitespace characters."
        )

    record = ProjectInput(
        project_id=project.id,
        input_type=InputType.TEXT,
        source_name=payload.source_name or "manual-input",
        raw_text=payload.raw_text,
        extracted_text=cleaned,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


async def ingest_pdf_input(
    db: Session,
    project: Project,
    file: UploadFile,
    max_upload_size_mb: int,
) -> ProjectInput:
    """Validate, extract text from, and persist a PDF upload for a project."""
    filename = Path(file.filename or "").name
    if not filename or not filename.lower().endswith(".pdf"):
        raise InvalidUploadError(
            "Invalid file type. Only .pdf documents are accepted.",
            details={"filename": filename or None},
        )

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_PDF_MIME_TYPES:
        raise InvalidUploadError(
            f"Unsupported MIME type '{content_type}'. Expected 'application/pdf'.",
            details={"content_type": content_type},
        )

    max_bytes = max_upload_size_mb * 1024 * 1024
    chunks: list[bytes] = []
    total_bytes = 0

    while True:
        chunk = await file.read(CHUNK_SIZE)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise PayloadTooLargeError(max_upload_size_mb)
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if total_bytes == 0:
        raise InvalidUploadError("Uploaded PDF file is empty.")

    if b"%PDF-" not in raw_bytes[:1024]:
        raise InvalidUploadError(
            "Uploaded file does not appear to be a valid PDF document."
        )

    extracted_text = _extract_text_from_pdf_bytes(raw_bytes)

    record = ProjectInput(
        project_id=project.id,
        input_type=InputType.PDF,
        source_name=filename,
        mime_type=content_type or "application/pdf",
        file_size_bytes=total_bytes,
        extracted_text=extracted_text,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def _extract_text_from_pdf_bytes(raw_bytes: bytes) -> str:
    """Write PDF bytes to a temporary file, extract text, and clean up."""
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        try:
            reader = PdfReader(tmp_path)
            if reader.is_encrypted:
                raise UnprocessablePDFError(
                    "Encrypted PDFs are not supported. Please upload an unlocked PDF.",
                    code="PDF_ENCRYPTED",
                )

            pages_text: list[str] = []
            for page in reader.pages:
                text = (page.extract_text() or "").strip()
                if text:
                    pages_text.append(text)

            extracted = "\n\n".join(pages_text).strip()
            if not extracted:
                raise UnprocessablePDFError(
                    "No extractable text was found in this PDF. Scanned or image-only "
                    "PDFs require OCR, which is not yet supported.",
                    code="PDF_NO_EXTRACTABLE_TEXT",
                    details={"page_count": len(reader.pages)},
                )
            return extracted
        except UnprocessablePDFError:
            raise
        except PdfReadError as exc:
            raise UnprocessablePDFError(
                f"Failed to parse PDF document: {exc}",
                code="PDF_CORRUPT",
            ) from exc
        except Exception as exc:
            raise UnprocessablePDFError(
                f"Unexpected error while reading PDF document: {exc}",
                code="PDF_PARSE_ERROR",
            ) from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
