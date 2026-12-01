"""Orchestration service for end-to-end blueprint generation, persistence, and retrieval."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider
from app.database.base import utc_now
from app.generators import (
    api_contract_generator,
    architecture_generator,
    database_generator,
    repository_generator,
    technology_generator,
)
from app.models.blueprint import APIContract, Artifact, Diagram, ValidationReport
from app.models.enums import (
    ArtifactType,
    DiagramType,
    JobStatus,
    JobType,
    ProjectStatus,
    ValidationStatus,
)
from app.models.execution import GenerationJob
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import (
    APIContractSet,
    ArchitectureGraph,
    ArchitectureUpdateRequest,
    BlueprintResponse,
    CrossArtifactFinding,
    CrossArtifactValidationReport,
    DatabaseSchemaDesign,
    GeneratedAPIEndpoint,
    RepositoryStructure,
    TechnologyStackPlan,
)
from app.schemas.generation import (
    APIContractResponse,
    ArtifactBundleResponse,
    ArtifactResponse,
    BlueprintGenerateRequest,
    DiagramResponse,
)
from app.utils.exceptions import AppException, ConflictError, NotFoundError
from app.validators.blueprint_validator import validate_blueprint_consistency


def _resolve_approved_spec(
    db: Session,
    project: Project,
    specification_id: uuid.UUID | None = None,
) -> ProjectSpecification:
    """Load the target specification and verify it exists and has been approved."""
    if specification_id is not None:
        spec = db.scalar(
            select(ProjectSpecification).where(
                ProjectSpecification.id == specification_id,
                ProjectSpecification.project_id == project.id,
            )
        )
    else:
        spec = db.scalar(
            select(ProjectSpecification)
            .where(ProjectSpecification.project_id == project.id)
            .order_by(ProjectSpecification.version.desc())
            .limit(1)
        )

    if spec is None:
        raise NotFoundError("ProjectSpecification", str(specification_id or project.id))

    if not (spec.spec_payload or {}).get("approved"):
        raise ConflictError(
            "Project specification must be reviewed and approved before generating a blueprint.",
            details={"specification_id": str(spec.id)},
        )
    return spec


def _clear_prior_blueprint_records(db: Session, project_id: uuid.UUID) -> None:
    """Remove prior blueprint-phase artifacts so regeneration stays clean and deterministic."""
    db.execute(
        delete(Artifact).where(
            Artifact.project_id == project_id,
            Artifact.artifact_type.in_([ArtifactType.BLUEPRINT, ArtifactType.REPOSITORY]),
        )
    )
    db.execute(
        delete(Diagram).where(
            Diagram.project_id == project_id,
            Diagram.diagram_type.in_([DiagramType.SYSTEM_ARCHITECTURE, DiagramType.ERD]),
        )
    )
    db.execute(delete(APIContract).where(APIContract.project_id == project_id))
    db.execute(
        delete(ValidationReport).where(
            ValidationReport.project_id == project_id,
            ValidationReport.report_type == "cross_artifact",
        )
    )


def generate_blueprint(
    db: Session,
    project: Project,
    payload: BlueprintGenerateRequest,
    provider: AIProvider,
) -> GenerationJob:
    """Run the full blueprint generation pipeline and persist all validated artifacts."""
    spec = _resolve_approved_spec(db, project, payload.specification_id)

    job = GenerationJob(
        project_id=project.id,
        job_type=JobType.BLUEPRINT,
        status=JobStatus.RUNNING,
        progress_percent=10,
        current_step="Generating system architecture",
        started_at=utc_now(),
    )
    project.status = ProjectStatus.GENERATING
    db.add(job)
    db.add(project)
    db.commit()
    db.refresh(job)

    try:
        architecture = architecture_generator.generate_architecture(project, spec, provider)
        job.progress_percent = 30
        job.current_step = "Designing database schema"
        db.add(job)
        db.commit()

        database_schema = database_generator.generate_database_schema(
            project, spec, architecture, provider
        )
        job.progress_percent = 50
        job.current_step = "Generating API contracts"
        db.add(job)
        db.commit()

        api_contracts = api_contract_generator.generate_api_contracts(
            project, spec, architecture, database_schema, provider
        )
        job.progress_percent = 70
        job.current_step = "Planning repository structure and technology stack"
        db.add(job)
        db.commit()

        repository = repository_generator.generate_repository_structure(
            project, spec, architecture, database_schema, provider
        )
        technology_stack = technology_generator.generate_technology_stack(
            project, spec, architecture, provider
        )

        job.progress_percent = 85
        job.current_step = "Validating cross-artifact consistency"
        db.add(job)
        db.commit()

        validation = validate_blueprint_consistency(
            spec=spec,
            architecture=architecture,
            database_schema=database_schema,
            api_contracts=api_contracts,
            repository=repository,
            technology_stack=technology_stack,
        )
        if validation.status == ValidationStatus.FAILED:
            raise AppException(
                validation.summary,
                code="BLUEPRINT_VALIDATION_FAILED",
                status_code=422,
                details=validation.model_dump(),
            )
    except AppException as exc:
        job.status = JobStatus.FAILED
        job.error_message = exc.message
        job.completed_at = utc_now()
        project.status = ProjectStatus.FAILED
        db.add(job)
        db.add(project)
        db.commit()
        raise
    except Exception as exc:
        job.status = JobStatus.FAILED
        job.error_message = f"Blueprint generation failed: {exc}"
        job.completed_at = utc_now()
        project.status = ProjectStatus.FAILED
        db.add(job)
        db.add(project)
        db.commit()
        raise AppException(
            job.error_message,
            code="BLUEPRINT_GENERATION_ERROR",
            status_code=500,
        ) from exc

    # Atomically persist all generated artifacts after full validation succeeds.
    next_version = (
        db.scalar(
            select(func.max(Artifact.version)).where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.BLUEPRINT,
            )
        )
        or 0
    ) + 1

    _clear_prior_blueprint_records(db, project.id)

    arch_mermaid = architecture_generator.architecture_to_mermaid(architecture)
    erd_mermaid = database_generator.database_to_mermaid_erd(database_schema)

    db.add_all(
        [
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="architecture.json",
                format="json",
                content=arch_mermaid,
                structured_data=architecture.model_dump(),
                version=next_version,
            ),
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="database_schema.json",
                format="json",
                content=erd_mermaid,
                structured_data=database_schema.model_dump(),
                version=next_version,
            ),
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="api_contracts.json",
                format="json",
                structured_data=api_contracts.model_dump(),
                version=next_version,
            ),
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="repository_plan.json",
                format="json",
                structured_data=repository.model_dump(),
                version=next_version,
            ),
            Artifact(
                project_id=project.id,
                artifact_type=ArtifactType.BLUEPRINT,
                name="technology_stack.json",
                format="json",
                structured_data=technology_stack.model_dump(),
                version=next_version,
            ),
        ]
    )

    for entry in repository.entries:
        if entry.entry_type == "file":
            db.add(
                Artifact(
                    project_id=project.id,
                    artifact_type=ArtifactType.REPOSITORY,
                    name=entry.path,
                    format="text",
                    content=entry.content or f"# {entry.path}\n\n{entry.description}\n\nResponsibility: {entry.responsibility}",
                    structured_data=entry.model_dump(),
                    version=next_version,
                )
            )

    db.add_all(
        [
            Diagram(
                project_id=project.id,
                diagram_type=DiagramType.SYSTEM_ARCHITECTURE,
                title=f"{project.name} System Architecture",
                notation="mermaid",
                source=arch_mermaid,
                metadata_json={"version": next_version},
            ),
            Diagram(
                project_id=project.id,
                diagram_type=DiagramType.ERD,
                title=f"{project.name} Database ERD",
                notation="mermaid",
                source=erd_mermaid,
                metadata_json={"version": next_version, "dialect": database_schema.dialect},
            ),
        ]
    )

    for ep in api_contracts.endpoints:
        db.add(
            APIContract(
                project_id=project.id,
                method=ep.method,
                path=ep.path,
                summary=ep.summary,
                request_schema=ep.request_schema,
                response_schema=ep.response_schema,
                status_codes=[
                    ep.success_status,
                    *[int(err.get("status", 400)) for err in ep.error_responses if isinstance(err, dict)],
                ],
            )
        )

    findings_list = [
        f.model_dump()
        for f in [*validation.errors, *validation.warnings, *validation.suggestions]
    ]
    db.add(
        ValidationReport(
            project_id=project.id,
            report_type="cross_artifact",
            status=validation.status,
            score=validation.score,
            summary=validation.summary,
            findings=findings_list,
        )
    )

    project.status = ProjectStatus.READY
    job.status = JobStatus.SUCCEEDED
    job.progress_percent = 100
    job.current_step = "Blueprint ready"
    job.result_payload = {
        "specification_id": str(spec.id),
        "version": next_version,
        "validation_status": validation.status.value,
    }
    job.completed_at = utc_now()

    db.add(project)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def _load_blueprint_artifacts(
    db: Session,
    project: Project,
) -> tuple[
    ArchitectureGraph,
    DatabaseSchemaDesign,
    list[GeneratedAPIEndpoint],
    RepositoryStructure,
    TechnologyStackPlan,
    dict[str, Diagram],
    ValidationReport | None,
]:
    """Load persisted blueprint artifacts from the database."""
    artifacts = list(
        db.scalars(
            select(Artifact).where(
                Artifact.project_id == project.id,
                Artifact.artifact_type == ArtifactType.BLUEPRINT,
            )
        ).all()
    )
    by_name = {a.name: a for a in artifacts}
    if "architecture.json" not in by_name:
        raise NotFoundError("Blueprint", str(project.id))

    architecture = ArchitectureGraph.model_validate(by_name["architecture.json"].structured_data or {})
    database_schema = DatabaseSchemaDesign.model_validate(
        (by_name.get("database_schema.json") and by_name["database_schema.json"].structured_data) or {}
    )
    api_set = APIContractSet.model_validate(
        (by_name.get("api_contracts.json") and by_name["api_contracts.json"].structured_data) or {}
    )
    repository = RepositoryStructure.model_validate(
        (by_name.get("repository_plan.json") and by_name["repository_plan.json"].structured_data)
        or {"stack_summary": "Not specified", "entries": []}
    )
    technology_stack = TechnologyStackPlan.model_validate(
        (by_name.get("technology_stack.json") and by_name["technology_stack.json"].structured_data)
        or {"recommendations": []}
    )

    diagrams = {
        d.diagram_type.value: d
        for d in db.scalars(select(Diagram).where(Diagram.project_id == project.id)).all()
    }
    report = db.scalar(
        select(ValidationReport)
        .where(ValidationReport.project_id == project.id)
        .order_by(ValidationReport.created_at.desc())
        .limit(1)
    )
    return (
        architecture,
        database_schema,
        api_set.endpoints,
        repository,
        technology_stack,
        diagrams,
        report,
    )


def _to_cross_artifact_report(report: ValidationReport | None) -> CrossArtifactValidationReport | None:
    if report is None:
        return None
    findings = [CrossArtifactFinding.model_validate(f) for f in (report.findings or [])]
    errors = [f for f in findings if f.severity == "error"]
    warnings = [f for f in findings if f.severity == "warning"]
    suggestions = [f for f in findings if f.severity == "suggestion"]
    affected = sorted({f.affected_artifact for f in findings})
    return CrossArtifactValidationReport(
        status=report.status,
        score=report.score or 0.0,
        summary=report.summary or "",
        errors=errors,
        warnings=warnings,
        suggestions=suggestions,
        affected_artifacts=affected,
    )


def get_blueprint(db: Session, project: Project) -> BlueprintResponse:
    """Return the complete persisted blueprint for a project."""
    (
        architecture,
        database_schema,
        endpoints,
        repository,
        technology_stack,
        diagrams,
        report,
    ) = _load_blueprint_artifacts(db, project)

    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )

    arch_diag = diagrams.get(DiagramType.SYSTEM_ARCHITECTURE.value)
    erd_diag = diagrams.get(DiagramType.ERD.value)

    return BlueprintResponse(
        project_id=project.id,
        specification_id=spec.id if spec else None,
        architecture=architecture,
        database_schema=database_schema,
        api_contracts=endpoints,
        repository=repository,
        technology_stack=technology_stack,
        validation=_to_cross_artifact_report(report),
        mermaid_architecture=(
            arch_diag.source
            if arch_diag
            else architecture_generator.architecture_to_mermaid(architecture)
        ),
        mermaid_erd=(
            erd_diag.source
            if erd_diag
            else database_generator.database_to_mermaid_erd(database_schema)
        ),
        updated_at=project.updated_at,
    )


def get_artifacts_bundle(db: Session, project: Project) -> ArtifactBundleResponse:
    """Return persisted artifacts, diagrams, and API contracts for a project."""
    artifacts = list(
        db.scalars(
            select(Artifact)
            .where(Artifact.project_id == project.id)
            .order_by(Artifact.created_at.asc())
        ).all()
    )
    diagrams = list(
        db.scalars(
            select(Diagram)
            .where(Diagram.project_id == project.id)
            .order_by(Diagram.created_at.asc())
        ).all()
    )
    contracts = list(
        db.scalars(
            select(APIContract)
            .where(APIContract.project_id == project.id)
            .order_by(APIContract.created_at.asc())
        ).all()
    )
    return ArtifactBundleResponse(
        project_id=project.id,
        artifacts=[ArtifactResponse.model_validate(a) for a in artifacts],
        diagrams=[DiagramResponse.model_validate(d) for d in diagrams],
        api_contracts=[APIContractResponse.model_validate(c) for c in contracts],
    )


def get_latest_validation_report(db: Session, project: Project) -> ValidationReport:
    """Return the latest persisted validation report for a project."""
    report = db.scalar(
        select(ValidationReport)
        .where(ValidationReport.project_id == project.id)
        .order_by(ValidationReport.created_at.desc())
        .limit(1)
    )
    if report is None:
        raise NotFoundError("ValidationReport", str(project.id))
    return report


def revalidate_persisted_blueprint(db: Session, project: Project) -> ValidationReport:
    """Re-run cross-artifact validation on the currently persisted blueprint."""
    (
        architecture,
        database_schema,
        endpoints,
        repository,
        technology_stack,
        _diagrams,
        _report,
    ) = _load_blueprint_artifacts(db, project)

    spec = db.scalar(
        select(ProjectSpecification)
        .where(ProjectSpecification.project_id == project.id)
        .order_by(ProjectSpecification.version.desc())
        .limit(1)
    )
    if spec is None:
        raise NotFoundError("ProjectSpecification", str(project.id))

    validation = validate_blueprint_consistency(
        spec=spec,
        architecture=architecture,
        database_schema=database_schema,
        api_contracts=APIContractSet(endpoints=endpoints),
        repository=repository,
        technology_stack=technology_stack,
    )
    findings_list = [
        f.model_dump()
        for f in [*validation.errors, *validation.warnings, *validation.suggestions]
    ]
    report = ValidationReport(
        project_id=project.id,
        report_type="cross_artifact",
        status=validation.status,
        score=validation.score,
        summary=validation.summary,
        findings=findings_list,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def update_architecture_graph(
    db: Session,
    project: Project,
    payload: ArchitectureUpdateRequest,
) -> BlueprintResponse:
    """Persist user edits to the canonical architecture graph and synchronize Mermaid source."""
    arch_artifact = db.scalar(
        select(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "architecture.json",
        )
    )
    if arch_artifact is None:
        raise NotFoundError("Blueprint", str(project.id))

    existing_data: dict[str, Any] = arch_artifact.structured_data or {}
    updated_graph = architecture_generator.validate_architecture_graph(
        ArchitectureGraph(
            nodes=payload.nodes,
            connections=payload.connections,
            rationale=existing_data.get("rationale"),
        )
    )
    mermaid_src = architecture_generator.architecture_to_mermaid(updated_graph)

    arch_artifact.structured_data = updated_graph.model_dump()
    arch_artifact.content = mermaid_src
    db.add(arch_artifact)

    arch_diagram = db.scalar(
        select(Diagram).where(
            Diagram.project_id == project.id,
            Diagram.diagram_type == DiagramType.SYSTEM_ARCHITECTURE,
        )
    )
    if arch_diagram is not None:
        arch_diagram.source = mermaid_src
        db.add(arch_diagram)

    db.commit()
    return get_blueprint(db, project)
