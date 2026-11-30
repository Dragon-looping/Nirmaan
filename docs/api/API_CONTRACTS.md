# NIRMAAN — API Contracts & Shared Frontend Integration Guide

Base URL (local development): `http://localhost:8000`  
API v1 Prefix: `/api/v1`  
Interactive OpenAPI Docs: `http://localhost:8000/docs`

---

## 1. Standard Error Response Structure

All 4xx/5xx responses (including validation errors and `501 Not Implemented`) use a unified envelope:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Project '11111111-1111-1111-1111-111111111111' not found.",
    "details": {
      "resource": "Project",
      "identifier": "11111111-1111-1111-1111-111111111111"
    },
    "timestamp": "2026-11-30T14:15:00+00:00",
    "path": "/api/v1/projects/11111111-1111-1111-1111-111111111111"
  }
}
```

Common `error.code` values:
- `VALIDATION_ERROR` (HTTP `422`)
- `NOT_FOUND` (HTTP `404`)
- `CONFLICT` (HTTP `409`)
- `NOT_IMPLEMENTED` (HTTP `501`)
- `INTERNAL_SERVER_ERROR` (HTTP `500`)

---

## 2. Loading & Generation Job States

Long-running endpoints return `202 Accepted` with a `GenerationJobResponse` object.

| Job Status | UI State | Recommended Frontend Behavior |
|---|---|---|
| `queued` | Pending / Initializing | Show spinner + "Queued..." |
| `running` | In Progress | Poll `GET /api/v1/jobs/{job_id}` every 1.5–2s; render `progress_percent` and `current_step` |
| `succeeded` | Complete | Stop polling; fetch updated project artifacts/specification |
| `failed` | Error | Stop polling; display `error_message` with retry option |
| `cancelled` | Cancelled | Stop polling; return UI to idle state |

---

## 3. Endpoint Inventory

### Health
- `GET /health` and `GET /api/v1/health` -> `200 OK` (`HealthResponse`)

### Project CRUD (Implemented in Prompt 01)
- `POST /api/v1/projects` -> `201 Created` (`ProjectResponse`)
- `GET /api/v1/projects?limit=20&offset=0` -> `200 OK` (`ProjectListResponse`)
- `GET /api/v1/projects/{project_id}` -> `200 OK` (`ProjectResponse`)
- `PATCH /api/v1/projects/{project_id}` -> `200 OK` (`ProjectResponse`)
- `DELETE /api/v1/projects/{project_id}` -> `204 No Content`

### Inputs & Specification (Contract Defined; `501` in Prompt 01)
- `POST /api/v1/projects/{project_id}/inputs/text` -> `201 Created` (`ProjectInputResponse`)
- `POST /api/v1/projects/{project_id}/inputs/pdf` (`multipart/form-data`, field `file`) -> `201 Created` (`ProjectInputResponse`)
- `GET /api/v1/projects/{project_id}/specification` -> `200 OK` (`ProjectSpecificationResponse`)
- `PUT /api/v1/projects/{project_id}/specification` -> `200 OK` (`ProjectSpecificationResponse`)

### Analysis & Generation (Contract Defined; `501` in Prompt 01)
- `POST /api/v1/projects/{project_id}/analyze` -> `202 Accepted` (`GenerationJobResponse`)
- `POST /api/v1/projects/{project_id}/blueprint` -> `202 Accepted` (`GenerationJobResponse`)
- `GET /api/v1/projects/{project_id}/artifacts` -> `200 OK` (`ArtifactBundleResponse`)
- `POST /api/v1/projects/{project_id}/validate` -> `200 OK` (`ValidationReportResponse`)
- `POST /api/v1/projects/{project_id}/repository` -> `202 Accepted` (`GenerationJobResponse`)
- `POST /api/v1/projects/{project_id}/prompts` -> `202 Accepted` (`GenerationJobResponse`)
- `POST /api/v1/projects/{project_id}/sprints` -> `200 OK` (`SprintPlanResponse`)
- `POST /api/v1/projects/{project_id}/evaluate` -> `200 OK` (`JudgeEvaluationResponse`)
- `POST /api/v1/projects/{project_id}/deployment` -> `200 OK` (`DeploymentBlueprintResponse`)
- `POST /api/v1/projects/{project_id}/export` -> `202 Accepted` (`ExportResponse`)
- `GET /api/v1/jobs/{job_id}` -> `200 OK` (`GenerationJobResponse`)

---

## 4. Request & Response Examples

### Create Project (`POST /api/v1/projects`)
Request:
```json
{
  "name": "Campus Event Hub",
  "description": "University event discovery and RSVP platform.",
  "target_stack": {
    "frontend": "React + TypeScript",
    "backend": "FastAPI",
    "database": "PostgreSQL"
  }
}
```

Response (`201 Created`):
```json
{
  "id": "8b7d4c1a-2f54-4c6e-9f2a-1e8d3b9a4c10",
  "name": "Campus Event Hub",
  "slug": "campus-event-hub",
  "description": "University event discovery and RSVP platform.",
  "status": "draft",
  "target_stack": {
    "frontend": "React + TypeScript",
    "backend": "FastAPI",
    "database": "PostgreSQL"
  },
  "created_at": "2026-11-30T14:15:00Z",
  "updated_at": "2026-11-30T14:15:00Z"
}
```

### Health Check (`GET /health`)
Response (`200 OK`):
```json
{
  "status": "ok",
  "service": "NIRMAAN API",
  "version": "0.1.0",
  "environment": "development",
  "database": "connected",
  "timestamp": "2026-11-30T14:15:00Z"
}
```

---

## 5. Recommended TypeScript Interfaces (for Prompt 02 Frontend)

```ts
export type ProjectStatus =
  | "draft"
  | "analyzing"
  | "specified"
  | "generating"
  | "ready"
  | "failed"
  | "archived";

export type JobStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";

export type JobType =
  | "analyze"
  | "specification"
  | "blueprint"
  | "validate"
  | "repository"
  | "prompts"
  | "sprints"
  | "evaluate"
  | "deployment"
  | "export";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: unknown;
    timestamp: string;
    path: string | null;
  };
}

export interface Project {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  status: ProjectStatus;
  target_stack: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectCreateRequest {
  name: string;
  description?: string | null;
  target_stack?: Record<string, unknown> | null;
}

export interface ProjectListResponse {
  items: Project[];
  total: number;
  limit: number;
  offset: number;
}

export interface GenerationJob {
  id: string;
  project_id: string;
  job_type: JobType;
  status: JobStatus;
  progress_percent: number;
  current_step: string | null;
  error_message: string | null;
  result_payload: Record<string, unknown> | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Artifact {
  id: string;
  project_id: string;
  artifact_type: "blueprint" | "repository" | "prompt" | "deployment" | "judge_evaluation" | "other";
  name: string;
  format: string;
  content: string | null;
  structured_data: Record<string, unknown> | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface Diagram {
  id: string;
  project_id: string;
  diagram_type: "system_architecture" | "erd" | "sequence" | "deployment" | "flowchart";
  title: string;
  notation: string;
  source: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface ValidationReport {
  id: string;
  project_id: string;
  report_type: string;
  status: "pending" | "passed" | "warnings" | "failed";
  score: number | null;
  summary: string | null;
  findings: Array<{
    severity: string;
    category: string;
    message: string;
    recommendation?: string | null;
  }>;
  created_at: string;
  updated_at: string;
}
```
