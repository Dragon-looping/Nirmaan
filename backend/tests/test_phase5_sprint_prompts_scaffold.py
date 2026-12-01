"""Tests for Phase 05 Sprint Planner, Critical Path, Prompt Studio, and Repo ZIP Scaffold."""

from __future__ import annotations

import io
import zipfile
from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_ai_provider_dep
from app.database.session import get_db
from app.main import create_app
from app.schemas.phase5 import PromptItem
from app.services.prompt_service import GeneratedPromptPack
from app.services.scaffold_service import validate_safe_repo_path
from app.utils.exceptions import InvalidUploadError
from tests.test_phase5_team_and_tasks import StubPhase5Provider, _setup_blueprint_project

TModel = TypeVar("TModel", bound=BaseModel)


class StubFullPhase5Provider(StubPhase5Provider):
    """Extends StubPhase5Provider with deterministic Antigravity prompts."""

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        if schema_cls is GeneratedPromptPack:
            return schema_cls.model_validate(
                GeneratedPromptPack(
                    prompts=[
                        PromptItem(
                            id="prompt_backend_api",
                            category="Backend",
                            title="Implement FastAPI Item API",
                            developer_role="Backend Developer",
                            related_components=["api_server", "postgres_db"],
                            expected_files=["backend/app/main.py", "db/schema.sql"],
                            content=(
                                "## Context\nBuild GET and POST /api/v1/items.\n"
                                "## Restrictions\nDo not overwrite unrelated files."
                            ),
                        ),
                        PromptItem(
                            id="prompt_frontend_ui",
                            category="Frontend",
                            title="Implement React Item Dashboard",
                            developer_role="Frontend Developer",
                            related_components=["web_client"],
                            expected_files=["frontend/src/App.tsx"],
                            content=(
                                "## Context\nBuild React dashboard wired to /api/v1/items.\n"
                                "## Restrictions\nPreserve existing design tokens."
                            ),
                        ),
                    ]
                ).model_dump()
            )
        return super().generate_structured_json(prompt, schema_cls, max_retries=max_retries)


def test_sprint_scheduling_constraints_parallelism_critical_path_and_edits(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubFullPhase5Provider()

    with TestClient(app) as client:
        project_id = _setup_blueprint_project(client)
        client.post(
            f"/api/v1/projects/{project_id}/team",
            json={"name": "Aarav", "role": "Frontend Developer", "skills": ["React"]},
        )
        client.post(
            f"/api/v1/projects/{project_id}/team",
            json={"name": "Diya", "role": "Backend Developer", "skills": ["FastAPI", "PostgreSQL"]},
        )
        client.post(
            f"/api/v1/projects/{project_id}/tasks/generate",
            json={"regenerate": True, "auto_assign": True},
        )

        sched_resp = client.post(
            f"/api/v1/projects/{project_id}/sprints",
            json={"duration_hours": 24, "start_time": "09:00", "buffer_percent": 10},
        )
        assert sched_resp.status_code == 200
        sched = sched_resp.json()
        slots_by_key = {s["task_key"]: s for s in sched["slots"]}

        # T2 depends on T1 -> T2 cannot start before T1 finishes
        assert slots_by_key["T2"]["start_hour"] >= slots_by_key["T1"]["end_hour"]
        # T4 depends on T2 and T3
        assert slots_by_key["T4"]["start_hour"] >= slots_by_key["T2"]["end_hour"]
        assert slots_by_key["T4"]["start_hour"] >= slots_by_key["T3"]["end_hour"]
        # Critical path is T1 -> T2 -> T4 (3 + 4 + 2 = 9h)
        assert sched["critical_path_hours"] == 9.0
        assert sched["critical_path_task_keys"] == ["T1", "T2", "T4"]

        # Parallel execution: T3 (Frontend) starts at 0h in parallel with T1 (Backend)
        assert slots_by_key["T3"]["start_hour"] == 0.0

        # Invalid manual edit violating dependency rejected (422)
        bad_edit = client.put(
            f"/api/v1/projects/{project_id}/sprints",
            json={
                "slots": [
                    {
                        "task_id": slots_by_key["T2"]["task_id"],
                        "start_hour": 0.0,
                        "end_hour": 2.0,
                        "assignee_id": slots_by_key["T2"]["assignee_id"],
                    }
                ]
            },
        )
        assert bad_edit.status_code == 422
        assert bad_edit.json()["error"]["code"] == "SCHEDULE_DEPENDENCY_VIOLATION"

        # Valid manual edit persists
        good_edit = client.put(
            f"/api/v1/projects/{project_id}/sprints",
            json={
                "slots": [
                    {
                        "task_id": slots_by_key["T4"]["task_id"],
                        "start_hour": slots_by_key["T4"]["start_hour"] + 1.0,
                        "end_hour": slots_by_key["T4"]["end_hour"] + 1.0,
                        "assignee_id": slots_by_key["T4"]["assignee_id"],
                    }
                ]
            },
        )
        assert good_edit.status_code == 200
        reloaded = client.get(f"/api/v1/projects/{project_id}/sprints")
        assert reloaded.status_code == 200
        reloaded_t4 = next(s for s in reloaded.json()["slots"] if s["task_key"] == "T4")
        assert reloaded_t4["start_hour"] == slots_by_key["T4"]["start_hour"] + 1.0


def test_prompt_studio_and_repository_zip_scaffold(test_db_session: Session) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubFullPhase5Provider()

    with TestClient(app) as client:
        project_id = _setup_blueprint_project(client)

        # Prompt Studio
        p_gen = client.post(f"/api/v1/projects/{project_id}/prompts")
        assert p_gen.status_code == 200
        prompts = p_gen.json()["prompts"]
        assert len(prompts) == 2

        p_edit = client.put(
            f"/api/v1/projects/{project_id}/prompts/prompt_backend_api",
            json={"content": "## Updated Context\nUse FastAPI routers and Pydantic v2."},
        )
        assert p_edit.status_code == 200
        assert "Updated Context" in p_edit.json()["content"]

        p_md = client.get(f"/api/v1/projects/{project_id}/prompts/export")
        assert p_md.status_code == 200
        assert "Updated Context" in p_md.text

        # Repository Scaffold & ZIP Download
        scaff = client.post(f"/api/v1/projects/{project_id}/repository")
        assert scaff.status_code == 200
        paths = {f["path"] for f in scaff.json()["files"]}
        assert "README.md" in paths
        assert ".gitignore" in paths
        assert ".env.example" in paths
        assert "backend/app/main.py" in paths

        zip_resp = client.get(f"/api/v1/projects/{project_id}/repository/zip")
        assert zip_resp.status_code == 200
        assert zip_resp.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
            names = set(zf.namelist())
            assert "README.md" in names
            assert ".env.example" in names
            assert "backend/app/main.py" in names


def test_path_traversal_and_disallowed_extensions_blocked() -> None:
    for bad_path in ["../etc/passwd", "/abs/path.py", "C:\\win\\file.py", "malware.exe", "a/../b.py"]:
        try:
            validate_safe_repo_path(bad_path)
            assert False, f"Expected InvalidUploadError for {bad_path}"
        except InvalidUploadError:
            pass
