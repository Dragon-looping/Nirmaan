"""API contracts for inputs, analysis, blueprint generation, validation, planning, and export.

Note: In Prompt 01 (Foundation), these endpoints validate request payloads and verify project
existence, then return 501 Not Implemented instead of fake AI output.
"""

import uuid

from fastapi import APIRouter, File, UploadFile, status

from app.api.deps import (
    AppSettings,
    ConfiguredAIProvider,
    CurrentProject,
    DBSession,
)
from app.models.execution import GenerationJob
from app.schemas.blueprint_engine import (
    ArchitectureUpdateRequest,
    BlueprintResponse,
)
from app.schemas.common import ErrorResponse
from app.schemas.generation import (
    AnalyzeProjectRequest,
    ArtifactBundleResponse,
    BlueprintGenerateRequest,
    DeploymentBlueprintRequest,
    DeploymentBlueprintResponse,
    ExportRequest,
    ExportResponse,
    GenerationJobResponse,
    JudgeEvaluateRequest,
    JudgeEvaluationResponse,
    PromptGenerateRequest,
    RepositoryGenerateRequest,
    SprintPlanRequest,
    SprintPlanResponse,
    ValidationReportResponse,
    ValidationRequest,
)
from app.schemas.project import (
    ProjectInputResponse,
    ProjectInputTextCreate,
    ProjectSpecificationResponse,
    ProjectSpecificationUpsert,
)
from app.services import (
    analysis_service,
    blueprint_orchestrator,
    input_service,
    specification_service,
)
from app.utils.exceptions import NotFoundError, NotImplementedFeatureError

router = APIRouter(tags=["Blueprint & Generation"])


@router.post(
    "/projects/{project_id}/inputs/text",
    response_model=ProjectInputResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Attach text input to a project",
)
def create_text_input(
    project: CurrentProject,
    payload: ProjectInputTextCreate,
    db: DBSession,
) -> ProjectInputResponse:
    """Attach raw text requirements to a project."""
    record = input_service.create_text_input(db, project, payload)
    return ProjectInputResponse.model_validate(record)


@router.post(
    "/projects/{project_id}/inputs/pdf",
    response_model=ProjectInputResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        413: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
    summary="Upload PDF input for a project",
)
async def upload_pdf_input(
    project: CurrentProject,
    db: DBSession,
    settings: AppSettings,
    file: UploadFile = File(...),
) -> ProjectInputResponse:
    """Upload a PDF document for validation and text extraction."""
    record = await input_service.ingest_pdf_input(
        db=db,
        project=project,
        file=file,
        max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
    return ProjectInputResponse.model_validate(record)


@router.post(
    "/projects/{project_id}/analyze",
    response_model=GenerationJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
    summary="Analyze project inputs",
)
def analyze_project(
    project: CurrentProject,
    payload: AnalyzeProjectRequest,
    db: DBSession,
    provider: ConfiguredAIProvider,
) -> GenerationJobResponse:
    """Run AI analysis on the project's inputs and persist a structured specification."""
    job = analysis_service.analyze_project(
        db=db,
        project=project,
        payload=payload,
        provider=provider,
    )
    return GenerationJobResponse.model_validate(job)


@router.get(
    "/projects/{project_id}/specification",
    response_model=ProjectSpecificationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get project specification",
)
def get_specification(
    project: CurrentProject,
    db: DBSession,
) -> ProjectSpecificationResponse:
    """Retrieve the latest structured specification for a project."""
    spec = specification_service.get_latest_specification(db, project)
    return ProjectSpecificationResponse.model_validate(spec)


@router.put(
    "/projects/{project_id}/specification",
    response_model=ProjectSpecificationResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Create or update project specification",
)
def upsert_specification(
    project: CurrentProject,
    payload: ProjectSpecificationUpsert,
    db: DBSession,
) -> ProjectSpecificationResponse:
    """Create or update the structured specification for a project."""
    spec = specification_service.upsert_specification(db, project, payload)
    return ProjectSpecificationResponse.model_validate(spec)


@router.post(
    "/projects/{project_id}/blueprint",
    response_model=GenerationJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        504: {"model": ErrorResponse},
    },
    summary="Generate project blueprint",
)
def generate_blueprint(
    project: CurrentProject,
    payload: BlueprintGenerateRequest,
    db: DBSession,
    provider: ConfiguredAIProvider,
) -> GenerationJobResponse:
    """Generate and validate architecture, database schema, API contracts, repo plan, and tech stack."""
    job = blueprint_orchestrator.generate_blueprint(
        db=db,
        project=project,
        payload=payload,
        provider=provider,
    )
    return GenerationJobResponse.model_validate(job)


@router.get(
    "/projects/{project_id}/blueprint",
    response_model=BlueprintResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get generated project blueprint",
)
def get_blueprint(
    project: CurrentProject,
    db: DBSession,
) -> BlueprintResponse:
    """Retrieve the complete persisted blueprint for a project."""
    return blueprint_orchestrator.get_blueprint(db, project)


@router.put(
    "/projects/{project_id}/architecture",
    response_model=BlueprintResponse,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
    summary="Update project architecture graph",
)
def update_architecture(
    project: CurrentProject,
    payload: ArchitectureUpdateRequest,
    db: DBSession,
) -> BlueprintResponse:
    """Persist edits to the canonical architecture graph and synchronize Mermaid source."""
    return blueprint_orchestrator.update_architecture_graph(db, project, payload)


@router.get(
    "/projects/{project_id}/artifacts",
    response_model=ArtifactBundleResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Retrieve generated artifacts",
)
def get_artifacts(
    project: CurrentProject,
    db: DBSession,
) -> ArtifactBundleResponse:
    """Retrieve generated artifacts, diagrams, and API contracts for a project."""
    return blueprint_orchestrator.get_artifacts_bundle(db, project)


@router.get(
    "/projects/{project_id}/validation",
    response_model=ValidationReportResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get latest architecture validation report",
)
def get_validation(
    project: CurrentProject,
    db: DBSession,
) -> ValidationReportResponse:
    """Retrieve the latest cross-artifact validation report for a project."""
    report = blueprint_orchestrator.get_latest_validation_report(db, project)
    return ValidationReportResponse.model_validate(report)


@router.post(
    "/projects/{project_id}/validate",
    response_model=ValidationReportResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Validate project architecture",
)
def validate_architecture(
    project: CurrentProject,
    payload: ValidationRequest,
    db: DBSession,
) -> ValidationReportResponse:
    """Re-run cross-artifact consistency checks on the persisted blueprint."""
    _ = payload
    report = blueprint_orchestrator.revalidate_persisted_blueprint(db, project)
    return ValidationReportResponse.model_validate(report)


@router.post(
    "/projects/{project_id}/repository",
    response_model=GenerationJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Generate repository scaffold",
)
def generate_repository(
    project: CurrentProject,
    payload: RepositoryGenerateRequest,
) -> GenerationJobResponse:
    """Generate starter repository structure and boilerplate files."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Repository generation")


@router.post(
    "/projects/{project_id}/prompts",
    response_model=GenerationJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Generate coding prompts",
)
def generate_prompts(
    project: CurrentProject,
    payload: PromptGenerateRequest,
) -> GenerationJobResponse:
    """Generate implementation prompts tailored to the project blueprint."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Prompt generation")


@router.post(
    "/projects/{project_id}/sprints",
    response_model=SprintPlanResponse,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Generate sprint plan",
)
def plan_sprints(
    project: CurrentProject,
    payload: SprintPlanRequest,
) -> SprintPlanResponse:
    """Generate sprint breakdown and task assignments."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Sprint planning")


@router.post(
    "/projects/{project_id}/evaluate",
    response_model=JudgeEvaluationResponse,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Run judge evaluation",
)
def evaluate_project(
    project: CurrentProject,
    payload: JudgeEvaluateRequest,
) -> JudgeEvaluationResponse:
    """Evaluate the project blueprint against a judging rubric."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Judge evaluation")


@router.post(
    "/projects/{project_id}/deployment",
    response_model=DeploymentBlueprintResponse,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Generate deployment blueprint",
)
def generate_deployment(
    project: CurrentProject,
    payload: DeploymentBlueprintRequest,
) -> DeploymentBlueprintResponse:
    """Generate deployment topology, CI/CD, and infrastructure recommendations."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Deployment blueprint generation")


@router.post(
    "/projects/{project_id}/export",
    response_model=ExportResponse,
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"model": ErrorResponse}, 501: {"model": ErrorResponse}},
    summary="Export project blueprint bundle",
)
def export_project(
    project: CurrentProject,
    payload: ExportRequest,
) -> ExportResponse:
    """Package project blueprint, diagrams, and artifacts for download."""
    _ = (project, payload)
    raise NotImplementedFeatureError("Project export")


@router.get(
    "/jobs/{job_id}",
    response_model=GenerationJobResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get generation job status",
)
def get_job_status(job_id: uuid.UUID, db: DBSession) -> GenerationJobResponse:
    """Retrieve the status and progress of an asynchronous generation job."""
    job = db.get(GenerationJob, job_id)
    if job is None:
        raise NotFoundError("GenerationJob", str(job_id))
    return GenerationJobResponse.model_validate(job)
