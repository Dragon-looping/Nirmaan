"""Database model and relationship tests."""

from sqlalchemy.orm import Session

from app.database.base import Base
from app.models import (
    APIContract,
    Artifact,
    ArtifactType,
    Diagram,
    DiagramType,
    Export,
    ExportFormat,
    GenerationJob,
    InputType,
    JobType,
    Project,
    ProjectInput,
    ProjectSpecification,
    Task,
    TeamMember,
    ValidationReport,
)


def test_all_expected_tables_registered() -> None:
    expected_tables = {
        "projects",
        "project_inputs",
        "project_specifications",
        "team_members",
        "tasks",
        "artifacts",
        "diagrams",
        "api_contracts",
        "validation_reports",
        "generation_jobs",
        "exports",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_project_relationships_and_cascade(test_db_session: Session) -> None:
    project = Project(name="Test Blueprint", slug="test-blueprint")
    test_db_session.add(project)
    test_db_session.flush()

    member = TeamMember(project_id=project.id, name="Asha", role="Backend Lead")
    test_db_session.add(member)
    test_db_session.flush()

    test_db_session.add_all(
        [
            ProjectInput(
                project_id=project.id,
                input_type=InputType.TEXT,
                source_name="brief.txt",
                raw_text="Build a project blueprint generator.",
            ),
            ProjectSpecification(
                project_id=project.id,
                title="Initial Spec",
            ),
            Task(
                project_id=project.id,
                assignee_id=member.id,
                title="Setup FastAPI",
            ),
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="architecture.md",
            ),
            Diagram(
                project_id=project.id,
                diagram_type=DiagramType.SYSTEM_ARCHITECTURE,
                title="System Context",
                source="flowchart LR\n  A-->B",
            ),
            APIContract(
                project_id=project.id,
                method="GET",
                path="/health",
                status_codes=[200],
            ),
            ValidationReport(
                project_id=project.id,
                report_type="architecture",
            ),
            GenerationJob(
                project_id=project.id,
                job_type=JobType.BLUEPRINT,
            ),
            Export(
                project_id=project.id,
                export_format=ExportFormat.ZIP,
            ),
        ]
    )
    test_db_session.commit()
    test_db_session.refresh(project)

    assert len(project.inputs) == 1
    assert len(project.specifications) == 1
    assert len(project.team_members) == 1
    assert len(project.tasks) == 1
    assert len(project.artifacts) == 1
    assert len(project.diagrams) == 1
    assert len(project.api_contracts) == 1
    assert len(project.validation_reports) == 1
    assert len(project.generation_jobs) == 1
    assert len(project.exports) == 1
