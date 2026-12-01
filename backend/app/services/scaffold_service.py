"""Repository scaffold starter-file generator and secure ZIP archive builder."""

from __future__ import annotations

import hashlib
import io
import os
import posixpath
import tempfile
import zipfile
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.blueprint import Artifact
from app.models.enums import ArtifactType, ExportFormat, ExportStatus
from app.models.execution import Export
from app.models.project import Project
from app.schemas.phase5 import ScaffoldFile, ScaffoldGenerateResponse
from app.services import blueprint_orchestrator
from app.utils.exceptions import InvalidUploadError

MAX_SCAFFOLD_FILES = 100
MAX_SCAFFOLD_TOTAL_BYTES = 5 * 1024 * 1024  # 5 MB

ALLOWED_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".md",
    ".sql",
    ".yml",
    ".yaml",
    ".toml",
    ".txt",
    ".html",
    ".css",
    ".sh",
    ".example",
    ".gitignore",
}
ALLOWED_EXACT_NAMES = {
    "README.md",
    ".gitignore",
    ".env.example",
    "Dockerfile",
    "Makefile",
    "requirements.txt",
    "package.json",
    "pyproject.toml",
}


def validate_safe_repo_path(raw_path: str) -> str:
    """Normalize and validate a relative repository file path against traversal attacks."""
    cleaned = raw_path.strip()
    if not cleaned or "\x00" in cleaned:
        raise InvalidUploadError(f"Invalid repository path '{raw_path}'.")
    if "\\" in cleaned or cleaned.startswith("/") or ":" in cleaned.split("/")[0]:
        raise InvalidUploadError(
            f"Unsafe repository path '{raw_path}': absolute paths and backslashes are not allowed."
        )

    parts = [p for p in cleaned.split("/") if p]
    if not parts or any(part in {".", ".."} for part in parts):
        raise InvalidUploadError(
            f"Unsafe repository path '{raw_path}': path traversal segments are not allowed."
        )

    normalized = posixpath.normpath("/".join(parts))
    if normalized.startswith("..") or normalized.startswith("/"):
        raise InvalidUploadError(f"Unsafe repository path '{raw_path}'.")

    filename = parts[-1]
    ext = Path(filename).suffix.lower()
    if filename not in ALLOWED_EXACT_NAMES and ext not in ALLOWED_EXTENSIONS:
        raise InvalidUploadError(
            f"Disallowed file extension in scaffold path '{normalized}'."
        )
    return normalized


def _infer_language(path: str) -> str:
    ext = Path(path).suffix.lower()
    return {
        ".py": "python",
        ".ts": "typescript",
        ".tsx": "tsx",
        ".js": "javascript",
        ".jsx": "jsx",
        ".json": "json",
        ".md": "markdown",
        ".sql": "sql",
        ".yml": "yaml",
        ".yaml": "yaml",
        ".toml": "toml",
        ".html": "html",
        ".css": "css",
        ".sh": "bash",
    }.get(ext, "text")


def _default_starter_content(
    path: str,
    description: str,
    responsibility: str,
    project: Project,
    stack_summary: str,
) -> str:
    name = Path(path).name
    if name == "README.md":
        return (
            f"# {project.name}\n\n"
            f"{project.description or ''}\n\n"
            f"## Stack\n{stack_summary}\n\n"
            "## Quick Start\n"
            "1. Copy `.env.example` to `.env` and fill in local values.\n"
            "2. Install backend and frontend dependencies.\n"
            "3. Run database migrations and start the development servers.\n"
        )
    if name == ".gitignore":
        return (
            "__pycache__/\n*.py[cod]\n.venv/\n.env\n*.db\n"
            "node_modules/\ndist/\n.pytest_cache/\n"
        )
    if name == ".env.example":
        return (
            "APP_ENV=development\n"
            "DATABASE_URL=sqlite:///./app.db\n"
            "API_KEY=replace_with_your_key\n"
        )
    if name == "requirements.txt":
        return "fastapi>=0.115.0\nuvicorn[standard]>=0.32.0\npydantic>=2.9.0\nsqlalchemy>=2.0.35\npytest>=8.3.0\n"
    if name == "package.json":
        return (
            '{\n  "name": "app-frontend",\n  "private": true,\n'
            '  "version": "0.1.0",\n  "scripts": { "dev": "vite", "build": "vite build" }\n}\n'
        )
    if path.endswith(".py"):
        return (
            f'"""{description}."""\n\n'
            f"# Responsibility: {responsibility}\n"
        )
    if path.endswith((".ts", ".tsx", ".js", ".jsx")):
        return (
            f"// {description}\n"
            f"// Responsibility: {responsibility}\n"
        )
    if path.endswith(".sql"):
        return f"-- {description}\n-- Responsibility: {responsibility}\n"
    return f"# {path}\n\n{description}\n\nResponsibility: {responsibility}\n"


def generate_scaffold(db: Session, project: Project) -> ScaffoldGenerateResponse:
    """Extend Phase 04's repository plan into validated starter files."""
    blueprint = blueprint_orchestrator.get_blueprint(db, project)
    repo_plan = blueprint.repository

    files_by_path: dict[str, ScaffoldFile] = {}
    total_bytes = 0

    def add_file(path: str, description: str, related_module: str, content: str) -> None:
        nonlocal total_bytes
        safe_path = validate_safe_repo_path(path)
        if safe_path in files_by_path:
            return
        if len(files_by_path) >= MAX_SCAFFOLD_FILES:
            raise InvalidUploadError(
                f"Repository scaffold exceeds maximum file limit ({MAX_SCAFFOLD_FILES})."
            )
        encoded = content.encode("utf-8")
        if total_bytes + len(encoded) > MAX_SCAFFOLD_TOTAL_BYTES:
            raise InvalidUploadError("Repository scaffold exceeds 5 MB size limit.")
        total_bytes += len(encoded)
        files_by_path[safe_path] = ScaffoldFile(
            path=safe_path,
            language=_infer_language(safe_path),
            description=description,
            related_module=related_module,
            size_bytes=len(encoded),
            content=content,
        )

    for entry in repo_plan.entries:
        if entry.entry_type != "file":
            continue
        content = entry.content or _default_starter_content(
            entry.path,
            entry.description,
            entry.responsibility,
            project,
            repo_plan.stack_summary,
        )
        add_file(entry.path, entry.description, entry.related_module, content)

    # Ensure essential foundation files exist
    essentials = [
        ("README.md", "Project overview and setup instructions", "docs"),
        (".gitignore", "Git ignore rules for Python and Node", "foundation"),
        (".env.example", "Environment variable template (no real secrets)", "foundation"),
    ]
    for e_path, e_desc, e_mod in essentials:
        if e_path not in files_by_path:
            add_file(
                e_path,
                e_desc,
                e_mod,
                _default_starter_content(e_path, e_desc, e_desc, project, repo_plan.stack_summary),
            )

    # Include schema.sql if database tables exist and no .sql file was generated
    if blueprint.database_schema.tables and not any(p.endswith(".sql") for p in files_by_path):
        sql_lines = [f"-- {blueprint.database_schema.dialect} Schema for {project.name}\n"]
        for t in blueprint.database_schema.tables:
            cols = ",\n  ".join(
                f"{c.name} {c.data_type}{' PRIMARY KEY' if c.primary_key else ''}{' NOT NULL' if not c.nullable else ''}"
                for c in t.columns
            )
            sql_lines.append(f"CREATE TABLE {t.name} (\n  {cols}\n);\n")
        add_file("db/schema.sql", "Generated SQL schema", "database", "\n".join(sql_lines))

    # Persist into ArtifactType.REPOSITORY
    db.execute(
        delete(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.REPOSITORY,
        )
    )
    for sf in files_by_path.values():
        db.add(
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.REPOSITORY,
                name=sf.path,
                format=sf.language,
                content=sf.content,
                structured_data=sf.model_dump(),
            )
        )
    db.commit()

    ordered = sorted(files_by_path.values(), key=lambda f: f.path)
    return ScaffoldGenerateResponse(
        project_id=project.id,
        stack_summary=repo_plan.stack_summary,
        file_count=len(ordered),
        total_bytes=total_bytes,
        files=ordered,
    )


def build_scaffold_zip(db: Session, project: Project) -> tuple[bytes, str]:
    """Build a secure ZIP archive inside a controlled temporary directory and clean up."""
    rows = list(
        db.scalars(
            select(Artifact)
            .where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.REPOSITORY,
            )
            .order_by(Artifact.name.asc())
        ).all()
    )
    if not rows:
        scaffold = generate_scaffold(db, project)
        files = [(f.path, f.content) for f in scaffold.files]
    else:
        files = [(validate_safe_repo_path(r.name), r.content or "") for r in rows]

    zip_buf = io.BytesIO()
    with tempfile.TemporaryDirectory(prefix="nirmaan_scaffold_") as tmp_dir:
        root = Path(tmp_dir).resolve()
        with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel_path, content in files:
                target = (root / rel_path).resolve()
                if not str(target).startswith(str(root) + os.sep) and target != root:
                    raise InvalidUploadError(f"Blocked unsafe archive path '{rel_path}'.")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                zf.write(target, arcname=rel_path)

    zip_bytes = zip_buf.getvalue()
    checksum = hashlib.sha256(zip_bytes).hexdigest()
    slug = project.slug or "blueprint"
    filename = f"{slug}-scaffold.zip"

    db.add(
        Export(
            project_id=project.id,
            export_format=ExportFormat.ZIP,
            status=ExportStatus.READY,
            file_path=filename,
            file_size_bytes=len(zip_bytes),
            checksum=checksum,
        )
    )
    db.commit()
    return zip_bytes, filename
