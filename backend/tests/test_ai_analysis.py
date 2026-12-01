"""Tests for AI analysis engine, provider failures, credentials, and specification persistence."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider, AnalysisContext
from app.ai.providers import parse_analysis_json
from app.ai.schemas import AnalysisResult
from app.api.deps import get_ai_provider_dep
from app.config import Settings, get_settings
from app.database.session import get_db
from app.main import create_app
from app.models.enums import JobStatus, ProjectStatus
from app.models.execution import GenerationJob
from app.models.project import Project, ProjectSpecification
from app.utils.exceptions import AIProviderError


class StubSuccessProvider(AIProvider):
    """Deterministic test AI provider returning a valid AnalysisResult."""

    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        return AnalysisResult(
            problem_statement=f"Solve {context.project_name} coordination.",
            target_users=["Developers", "Team Leads"],
            user_needs=["Fast onboarding", "Clear blueprint visibility"],
            functional_requirements=["Ingest project briefs", "Generate structured specs"],
            non_functional_requirements=["Respond within 2 seconds"],
            core_features=["PDF upload", "AI brief review"],
            optional_features=["Slack notifications"],
            constraints=["Use SQLite for local dev"],
            risks=["LLM rate limits"],
            assumptions=["Users provide English briefs"],
            proposed_solution="Build a FastAPI + React blueprint studio.",
        )


class StubFailingProvider(AIProvider):
    """Test AI provider simulating an upstream failure."""

    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        raise AIProviderError("Upstream AI provider timed out.", status_code=504)


def _create_project_with_text(client: TestClient) -> tuple[str, str]:
    project_resp = client.post(
        "/api/v1/projects",
        json={"name": "AI Test Project", "description": "Testing AI pipeline"},
    )
    assert project_resp.status_code == 201
    project_id = project_resp.json()["id"]

    input_resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/text",
        json={"raw_text": "We need an AI tool to turn hackathon ideas into blueprints."},
    )
    assert input_resp.status_code == 201
    return project_id, input_resp.json()["id"]


def test_successful_structured_analysis_and_spec_persistence(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubSuccessProvider()

    with TestClient(app) as client:
        project_id, input_id = _create_project_with_text(client)

        analyze_resp = client.post(
            f"/api/v1/projects/{project_id}/analyze",
            json={"input_ids": [input_id]},
        )
        assert analyze_resp.status_code == 202
        job = analyze_resp.json()
        assert job["status"] == "succeeded"
        assert job["progress_percent"] == 100

        spec_resp = client.get(f"/api/v1/projects/{project_id}/specification")
        assert spec_resp.status_code == 200
        spec = spec_resp.json()
        assert spec["problem_statement"] == "Solve AI Test Project coordination."
        assert spec["functional_requirements"] == [
            "Ingest project briefs",
            "Generate structured specs",
        ]
        assert spec["non_functional_requirements"] == ["Respond within 2 seconds"]
        assert spec["spec_payload"]["users"] == ["Developers", "Team Leads"]
        assert spec["spec_payload"]["user_needs"] == [
            "Fast onboarding",
            "Clear blueprint visibility",
        ]
        assert spec["spec_payload"]["features"] == ["PDF upload", "AI brief review"]
        assert spec["spec_payload"]["optional"] == ["Slack notifications"]
        assert spec["spec_payload"]["risks"] == ["LLM rate limits"]
        assert spec["spec_payload"]["assumptions"] == ["Users provide English briefs"]
        assert (
            spec["spec_payload"]["solution"]
            == "Build a FastAPI + React blueprint studio."
        )

        # Edit and approve specification via PUT
        put_resp = client.put(
            f"/api/v1/projects/{project_id}/specification",
            json={
                "title": "AI Test Project",
                "problem_statement": "Updated problem statement",
                "functional_requirements": ["Edited requirement"],
                "constraints": ["24 hour hackathon"],
                "spec_payload": {
                    **spec["spec_payload"],
                    "problem": "Updated problem statement",
                    "requirements": ["Edited requirement"],
                },
            },
        )
        assert put_resp.status_code == 200
        assert put_resp.json()["problem_statement"] == "Updated problem statement"

    stored_specs = list(test_db_session.scalars(select(ProjectSpecification)).all())
    assert len(stored_specs) == 1
    assert stored_specs[0].problem_statement == "Updated problem statement"

    stored_project = test_db_session.scalar(select(Project))
    assert stored_project is not None
    assert stored_project.status == ProjectStatus.SPECIFIED


def test_ai_provider_failure_marks_job_failed(test_db_session: Session) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubFailingProvider()

    with TestClient(app) as client:
        project_id, input_id = _create_project_with_text(client)
        resp = client.post(
            f"/api/v1/projects/{project_id}/analyze",
            json={"input_ids": [input_id]},
        )
        assert resp.status_code == 504
        assert resp.json()["error"]["code"] == "AI_PROVIDER_ERROR"

    jobs = list(test_db_session.scalars(select(GenerationJob)).all())
    assert len(jobs) == 1
    assert jobs[0].status == JobStatus.FAILED
    assert "timed out" in (jobs[0].error_message or "").lower()


def test_missing_api_credentials_returns_503(test_db_session: Session) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_settings] = lambda: Settings(
        AI_PROVIDER="gemini",
        AI_API_KEY="",
    )

    with TestClient(app) as client:
        project_id, input_id = _create_project_with_text(client)
        resp = client.post(
            f"/api/v1/projects/{project_id}/analyze",
            json={"input_ids": [input_id]},
        )
        assert resp.status_code == 503
        err = resp.json()["error"]
        assert err["code"] == "AI_CONFIGURATION_ERROR"
        assert "AI_API_KEY" in err["message"]


def test_malformed_ai_json_rejected() -> None:
    try:
        parse_analysis_json("{not valid json")
        assert False, "Expected AIProviderError"
    except AIProviderError as exc:
        assert "malformed json" in exc.message.lower()
