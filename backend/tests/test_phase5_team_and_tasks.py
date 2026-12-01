"""Tests for Phase 05 Team CRUD, Role Allocation, Task Generation, and Cycle Detection."""

from __future__ import annotations

import io
from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_ai_provider_dep
from app.database.session import get_db
from app.main import create_app
from app.services.task_service import (
    GeneratedTaskItem,
    GeneratedTaskPlan,
    validate_task_dependencies,
)
from app.utils.exceptions import AIProviderError, AppException
from tests.test_blueprint_engine import StubBlueprintProvider, _setup_project_with_spec

TModel = TypeVar("TModel", bound=BaseModel)


class StubPhase5Provider(StubBlueprintProvider):
    """Extends StubBlueprintProvider with deterministic task and prompt outputs."""

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        if schema_cls is GeneratedTaskPlan:
            return schema_cls.model_validate(
                GeneratedTaskPlan(
                    tasks=[
                        GeneratedTaskItem(
                            task_key="T1",
                            title="Create PostgreSQL schema",
                            description="Implement users and items tables.",
                            related_component="postgres_db",
                            priority="critical",
                            estimated_hours=3.0,
                            complexity="medium",
                            dependencies=[],
                            acceptance_criteria=["Tables created", "FK constraints active"],
                            recommended_tools=["PostgreSQL", "SQLAlchemy"],
                        ),
                        GeneratedTaskItem(
                            task_key="T2",
                            title="Build FastAPI item endpoints",
                            description="Implement GET and POST /api/v1/items.",
                            related_component="api_server",
                            priority="high",
                            estimated_hours=4.0,
                            complexity="medium",
                            dependencies=["T1"],
                            acceptance_criteria=["200/201 responses validated"],
                            recommended_tools=["FastAPI", "Pydantic"],
                        ),
                        GeneratedTaskItem(
                            task_key="T3",
                            title="Build React dashboard UI",
                            description="Implement item list and creation form.",
                            related_component="web_client",
                            priority="high",
                            estimated_hours=4.0,
                            complexity="medium",
                            dependencies=[],
                            acceptance_criteria=["Renders items", "Handles errors"],
                            recommended_tools=["React", "TypeScript"],
                        ),
                        GeneratedTaskItem(
                            task_key="T4",
                            title="Integrate frontend with API",
                            description="Wire dashboard to /api/v1/items.",
                            related_component="web_client",
                            priority="critical",
                            estimated_hours=2.0,
                            complexity="low",
                            dependencies=["T2", "T3"],
                            acceptance_criteria=["End-to-end flow works"],
                            recommended_tools=["Axios", "Playwright"],
                        ),
                    ]
                ).model_dump()
            )
        return super().generate_structured_json(prompt, schema_cls, max_retries=max_retries)


class FailingTaskProvider(StubPhase5Provider):
    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        if schema_cls is GeneratedTaskPlan:
            raise AIProviderError("AI provider failed during task decomposition.")
        return super().generate_structured_json(prompt, schema_cls, max_retries=max_retries)


def _setup_blueprint_project(client: TestClient) -> str:
    project_id, spec_id = _setup_project_with_spec(client, approve=True)
    bp = client.post(
        f"/api/v1/projects/{project_id}/blueprint",
        json={"specification_id": spec_id},
    )
    assert bp.status_code == 202
    return project_id


def test_team_crud_and_workload_balanced_role_allocation(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubPhase5Provider()

    with TestClient(app) as client:
        project_id = _setup_blueprint_project(client)

        m1 = client.post(
            f"/api/v1/projects/{project_id}/team",
            json={
                "name": "Aarav",
                "role": "Frontend Developer",
                "skills": ["React", "TypeScript"],
                "experience_level": "intermediate",
                "preferred_technologies": ["React"],
                "availability_hours": 24,
            },
        )
        assert m1.status_code == 201
        m1_id = m1.json()["id"]

        m2 = client.post(
            f"/api/v1/projects/{project_id}/team",
            json={
                "name": "Diya",
                "role": "Backend Developer",
                "skills": ["Python", "FastAPI", "PostgreSQL"],
                "experience_level": "advanced",
                "preferred_technologies": ["FastAPI", "PostgreSQL"],
                "availability_hours": 24,
            },
        )
        assert m2.status_code == 201
        m2_id = m2.json()["id"]

        alloc = client.post(f"/api/v1/projects/{project_id}/team/allocate")
        assert alloc.status_code == 200
        recs = {r["member_id"]: r for r in alloc.json()["recommendations"]}
        # Both members receive component assignments (balanced workload)
        assert len(recs[m1_id]["assigned_components"]) >= 1
        assert len(recs[m2_id]["assigned_components"]) >= 1
        assert "Web Client" in recs[m1_id]["assigned_components"]

        # Update and delete
        patch = client.patch(
            f"/api/v1/projects/{project_id}/team/{m1_id}",
            json={"role": "Full-stack Developer"},
        )
        assert patch.status_code == 200
        assert patch.json()["role"] == "Full-stack Developer"

        listed = client.get(f"/api/v1/projects/{project_id}/team")
        assert listed.status_code == 200
        assert len(listed.json()) == 2


def test_task_generation_editing_duplicate_prevention_and_ai_failure(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    provider_box: list[StubPhase5Provider] = [StubPhase5Provider()]
    app.dependency_overrides[get_ai_provider_dep] = lambda: provider_box[0]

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

        gen = client.post(
            f"/api/v1/projects/{project_id}/tasks/generate",
            json={"regenerate": True, "auto_assign": True},
        )
        assert gen.status_code == 201
        tasks = gen.json()
        assert len(tasks) == 4
        t1 = next(t for t in tasks if t["task_key"] == "T1")
        t2 = next(t for t in tasks if t["task_key"] == "T2")

        # Duplicate custom task title rejected (409)
        dup = client.post(
            f"/api/v1/projects/{project_id}/tasks",
            json={"title": "Create PostgreSQL schema"},
        )
        assert dup.status_code == 409

        # Cyclic dependency via PATCH rejected (422)
        cyc = client.patch(
            f"/api/v1/projects/{project_id}/tasks/{t1['id']}",
            json={"dependencies": ["T2"]},
        )
        assert cyc.status_code == 422
        assert cyc.json()["error"]["code"] == "TASK_DEPENDENCY_CYCLE"

        # Status & priority update succeeds
        upd = client.patch(
            f"/api/v1/projects/{project_id}/tasks/{t2['id']}",
            json={"status": "in_progress", "priority": "critical"},
        )
        assert upd.status_code == 200
        assert upd.json()["status"] == "in_progress"
        assert upd.json()["priority"] == "critical"

        # AI failure preserves existing 4 tasks
        provider_box[0] = FailingTaskProvider()
        fail_gen = client.post(
            f"/api/v1/projects/{project_id}/tasks/generate",
            json={"regenerate": True, "auto_assign": True},
        )
        assert fail_gen.status_code == 502
        after = client.get(f"/api/v1/projects/{project_id}/tasks")
        assert len(after.json()) == 4


def test_deterministic_cycle_and_missing_dep_detection() -> None:
    try:
        validate_task_dependencies([("A", ["B"]), ("B", ["A"])])
        assert False, "Expected cycle error"
    except AppException as exc:
        assert exc.code == "TASK_DEPENDENCY_CYCLE"

    try:
        validate_task_dependencies([("A", ["UNKNOWN"])])
        assert False, "Expected unknown dependency error"
    except AppException as exc:
        assert exc.code == "INVALID_TASK_DEPENDENCY"
