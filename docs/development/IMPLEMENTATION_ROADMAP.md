# NIRMAAN — Implementation Roadmap

## Phase 1 (Prompt 01): Repository Foundation & Architecture — COMPLETED
- Inspect existing repository and preserve Git state.
- Establish clean `backend/`, `frontend/`, and `docs/` directory structure.
- Configure FastAPI, Pydantic Settings, SQLite + SQLAlchemy 2.0, CORS, dependency injection, and centralized exception handling.
- Define all 11 core database models with UUID keys, relationships, and timestamps.
- Implement `/health` and `/api/v1/projects` CRUD endpoints.
- Publish typed API contracts (`501 Not Implemented` stubs for AI features) and shared TypeScript integration contracts.
- Verify foundation with automated pytest suite.

## Phase 2 (Prompt 02): Frontend Workspace & Core UI (Astra & Codex)
- Initialize frontend application in `frontend/` (TypeScript + React/Vite or Next.js).
- Implement API client using `docs/api/API_CONTRACTS.md` types and error envelope handling.
- Build Project Dashboard (create, list, inspect, delete projects).
- Build Blueprint Workspace shell (input editor, specification viewer, diagram/artifact tabs, job progress polling UI).

## Phase 3: Input Ingestion & Specification Engine
- Implement text and PDF upload/extraction (`project_inputs`).
- Integrate LLM provider in `backend/app/ai/` to analyze inputs into `ProjectSpecification`.
- Implement background `GenerationJob` execution and progress updates.

## Phase 4: Blueprint, Diagram & API Contract Generation
- Implement `generators/` for system architecture, Mermaid diagrams (`Diagram`), and `APIContract` records.
- Implement `validators/` for architecture consistency checks (`ValidationReport`).

## Phase 5: Repo Scaffold, Prompt Pack, Sprint Planning & Judge Evaluation
- Implement repository structure generator and coding agent prompt pack generator.
- Implement team capacity & sprint task planner (`TeamMember`, `Task`).
- Implement hackathon/judge rubric evaluator and deployment blueprint generator.
- Implement `Export` packaging (ZIP / Markdown / JSON).
