"""Tests for PDF upload validation, text extraction, and DB persistence."""

import io
import uuid

from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.main import create_app
from app.models.project import ProjectInput


def _build_text_pdf(text: str) -> bytes:
    """Create a valid minimal single-page PDF containing extractable text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buf.write(f"{offset:010d} 00000 n \n".encode("ascii"))

    buf.write(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def _build_blank_pdf() -> bytes:
    """Create a valid PDF with a blank page and zero extractable text."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _create_project(client: TestClient, name: str = "PDF Test Project") -> str:
    resp = client.post("/api/v1/projects", json={"name": name})
    assert resp.status_code == 201
    return resp.json()["id"]


def test_valid_text_pdf_upload_and_persistence(
    client: TestClient,
    test_db_session: Session,
) -> None:
    project_id = _create_project(client)
    pdf_bytes = _build_text_pdf("Build a campus event discovery platform with FastAPI.")

    resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/pdf",
        files={"file": ("campus-brief.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["input_type"] == "pdf"
    assert data["source_name"] == "campus-brief.pdf"
    assert data["file_size_bytes"] == len(pdf_bytes)
    assert "campus event discovery platform" in data["extracted_text"]

    stored = test_db_session.scalar(
        select(ProjectInput).where(ProjectInput.project_id == uuid.UUID(project_id))
    )
    assert stored is not None
    assert stored.source_name == "campus-brief.pdf"
    assert stored.file_path is None


def test_invalid_file_extension_rejected(client: TestClient) -> None:
    project_id = _create_project(client)
    resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/pdf",
        files={"file": ("notes.txt", b"plain text content", "text/plain")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_UPLOAD"


def test_invalid_pdf_magic_bytes_rejected(client: TestClient) -> None:
    project_id = _create_project(client)
    resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/pdf",
        files={"file": ("fake.pdf", b"not really a pdf file", "application/pdf")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_UPLOAD"


def test_empty_pdf_rejected(client: TestClient) -> None:
    project_id = _create_project(client)
    resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/pdf",
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_UPLOAD"
    assert "empty" in resp.json()["error"]["message"].lower()


def test_pdf_without_extractable_text_reports_ocr_limitation(
    client: TestClient,
) -> None:
    project_id = _create_project(client)
    blank_pdf = _build_blank_pdf()

    resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/pdf",
        files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
    )
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "PDF_NO_EXTRACTABLE_TEXT"
    assert "ocr" in err["message"].lower()


def test_oversized_pdf_rejected(test_db_session: Session) -> None:
    app = create_app()
    from app.database.session import get_db

    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_settings] = lambda: Settings(MAX_UPLOAD_SIZE_MB=1)

    with TestClient(app) as custom_client:
        project_id = _create_project(custom_client)
        oversized = b"%PDF-1.4\n" + (b"0" * (1024 * 1024 + 50))
        resp = custom_client.post(
            f"/api/v1/projects/{project_id}/inputs/pdf",
            files={"file": ("huge.pdf", oversized, "application/pdf")},
        )
        assert resp.status_code == 413
        assert resp.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
