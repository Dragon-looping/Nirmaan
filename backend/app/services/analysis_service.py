"""Service layer for AI-powered project analysis and specification generation."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider, AnalysisContext
from app.database.base import utc_now
from app.models.enums import JobStatus, JobType, ProjectStatus
from app.models.execution import GenerationJob
from app.models.project import Project, ProjectInput, ProjectSpecification
from app.schemas.generation import AnalyzeProjectRequest
from app.utils.exceptions import AIProviderError, AppException, InvalidUploadError


def analyze_project(
    db: Session,
    project: Project,
    payload: AnalyzeProjectRequest,
    provider: AIProvider,
) -> GenerationJob:
    """Analyze project inputs with the configured AI provider and persist a specification."""
    stmt = select(ProjectInput).where(ProjectInput.project_id == project.id)
    if payload.input_ids:
        stmt = stmt.where(ProjectInput.id.in_(payload.input_ids))
    stmt = stmt.order_by(ProjectInput.created_at.asc())
    inputs = list(db.scalars(stmt).all())

    if not inputs:
        raise InvalidUploadError(
            "No project inputs found to analyze. Attach text or upload a PDF first."
        )

    combined_text = "\n\n---\n\n".join(
        text
        for item in inputs
        if (text := (item.extracted_text or item.raw_text or "").strip())
    )
    if not combined_text:
        raise InvalidUploadError(
            "Project inputs contain no extractable text to analyze."
        )

    job = GenerationJob(
        project_id=project.id,
        job_type=JobType.ANALYZE,
        status=JobStatus.RUNNING,
        progress_percent=15,
        current_step="Analyzing project inputs with AI",
        started_at=utc_now(),
    )
    project.status = ProjectStatus.ANALYZING
    db.add(job)
    db.add(project)
    db.commit()
    db.refresh(job)

    context = AnalysisContext(
        project_name=project.name,
        project_description=project.description,
        source_text=combined_text,
        target_stack=payload.override_stack or project.target_stack,
        focus_areas=payload.focus_areas,
    )

    try:
        result = provider.analyze_project(context)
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
        job.error_message = f"Unexpected analysis failure: {exc}"
        job.completed_at = utc_now()
        project.status = ProjectStatus.FAILED
        db.add(job)
        db.add(project)
        db.commit()
        raise AIProviderError(job.error_message) from exc

    max_version = (
        db.scalar(
            select(func.max(ProjectSpecification.version)).where(
                ProjectSpecification.project_id == project.id
            )
        )
        or 0
    )

    spec = ProjectSpecification(
        project_id=project.id,
        version=max_version + 1,
        title=project.name,
        problem_statement=result.problem_statement,
        functional_requirements=result.functional_requirements,
        non_functional_requirements=result.non_functional_requirements,
        constraints=result.constraints,
        tech_stack=payload.override_stack or project.target_stack or {},
        spec_payload={**result.to_spec_payload(), "approved": False},
    )
    db.add(spec)
    db.flush()

    project.status = ProjectStatus.SPECIFIED
    job.status = JobStatus.SUCCEEDED
    job.progress_percent = 100
    job.current_step = "Analysis complete"
    job.result_payload = {
        "specification_id": str(spec.id),
        "version": spec.version,
    }
    job.completed_at = utc_now()

    db.add(project)
    db.add(job)
    db.commit()
    db.refresh(job)
    return job
