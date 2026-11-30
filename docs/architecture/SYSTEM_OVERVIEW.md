# NIRMAAN — System Overview

## 1. Purpose

**NIRMAAN** is an AI-powered **Project Blueprint Generator** that transforms raw project ideas (text or PDF specifications) into structured engineering specifications, system architecture blueprints, Mermaid diagrams, API contracts, repository scaffolds, coding prompts, sprint plans, judge evaluations, deployment blueprints, and exportable bundles.

## 2. High-Level Architecture

```
+-------------------------------------------------------------------+
|                        Frontend (Prompt 02+)                      |
|         React / Next.js / Vite + TypeScript + Tailwind            |
+---------------------------------+---------------------------------+
                                  | HTTP/REST (JSON + Multipart)
                                  v
+-------------------------------------------------------------------+
|                    FastAPI Backend (backend/app)                  |
|                                                                   |
|  +------------------+   +------------------+   +---------------+  |
|  |   API Layer      |-->|  Service Layer   |-->|  AI / Engine  |  |
|  |  api/v1/*.py     |   |  services/*.py   |   |  ai/          |  |
|  |  Pydantic v2     |   |  CRUD & Jobs     |   |  generators/  |  |
|  +------------------+   +------------------+   |  validators/  |  |
|                                 |              +---------------+  |
|                                 v                                 |
|  +-------------------------------------------------------------+  |
|  |               Persistence Layer (database/ & models/)       |  |
|  |         SQLAlchemy 2.0 ORM  --->  SQLite (nirmaan.db)       |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
```

## 3. Core Architectural Principles

1. **Contract-First API Design**: All endpoints, request payloads, response envelopes, and error structures are strictly typed with Pydantic v2 and exposed via FastAPI's OpenAPI schema (`/openapi.json`, `/docs`).
2. **Asynchronous Job Lifecycle**: Long-running AI operations (`analyze`, `blueprint`, `repository`, `prompts`, `export`) return `202 Accepted` with a `GenerationJob` record so the frontend can poll `/api/v1/jobs/{job_id}` cleanly without blocking HTTP requests.
3. **Strict Separation of Concerns**:
   - `api/` handles HTTP routing, validation, and dependency injection.
   - `services/` coordinates business logic and database transactions.
   - `models/` defines SQLAlchemy 2.0 ORM entities and relationships.
   - `schemas/` defines Pydantic request/response contracts.
   - `ai/`, `generators/`, and `validators/` isolate LLM orchestration, artifact generation, and architecture validation from HTTP and DB plumbing.
4. **Centralized Exception Handling**: Domain exceptions (`AppException`, `NotFoundError`, `ConflictError`, `NotImplementedFeatureError`) and FastAPI validation/HTTP errors serialize into a single consistent `ErrorResponse` JSON envelope.

## 4. Database Entity Relationships

All entities use UUID primary keys and UTC `created_at` / `updated_at` timestamps. `Project` is the root aggregate with cascading deletes to child records:

- `Project` 1 -> N `ProjectInput` (text or PDF inputs)
- `Project` 1 -> N `ProjectSpecification` (versioned structured specs)
- `Project` 1 -> N `TeamMember` (project roles & sprint capacity)
- `Project` 1 -> N `Task` (sprint tasks, optionally assigned to `TeamMember`)
- `Project` 1 -> N `Artifact` (blueprint, repo, prompt, deployment, evaluation outputs)
- `Project` 1 -> N `Diagram` (Mermaid architecture, ERD, sequence, deployment diagrams)
- `Project` 1 -> N `APIContract` (generated endpoint contracts)
- `Project` 1 -> N `ValidationReport` (architecture validation & judge evaluation reports)
- `Project` 1 -> N `GenerationJob` (async job status, progress, errors, result payload)
- `Project` 1 -> N `Export` (packaged ZIP/Markdown/JSON/PDF bundles)

## 5. Foundation Phase Scope (Prompt 01)

In Prompt 01, the backend foundation, database models, configuration, exception handling, health endpoint, Project CRUD, and typed API contracts are established. AI generation, PDF parsing, and export packaging endpoints return `501 Not Implemented` until their respective implementation phases so no fake AI outputs are produced.
