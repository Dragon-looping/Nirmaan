# NIRMAAN — Project Structure

```text
Nirmaan/
├── .gitignore
├── README.md
├── frontend/                  # Reserved for Prompt 02+ (Astra & Codex)
│   └── README.md
├── backend/
│   ├── .env.example           # Environment variable template
│   ├── requirements.txt       # Python dependencies
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py            # FastAPI application entry point & lifespan
│   │   ├── config.py          # Pydantic Settings configuration
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── deps.py        # FastAPI dependency injection (DB, Settings, Project)
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py  # Aggregates v1 routers
│   │   │       ├── health.py  # Health check endpoint
│   │   │       ├── projects.py# Project CRUD endpoints
│   │   │       └── blueprint.py# Input, analysis, blueprint, validation, export contracts
│   │   ├── ai/                # LLM provider & prompt orchestration (Phase 3+)
│   │   ├── services/          # Business logic & DB orchestration
│   │   │   ├── __init__.py
│   │   │   └── project_service.py
│   │   ├── schemas/           # Pydantic v2 request/response contracts
│   │   │   ├── __init__.py
│   │   │   ├── common.py
│   │   │   ├── project.py
│   │   │   └── generation.py
│   │   ├── models/            # SQLAlchemy 2.0 ORM models
│   │   │   ├── __init__.py
│   │   │   ├── enums.py
│   │   │   ├── project.py     # Project, ProjectInput, ProjectSpecification
│   │   │   ├── planning.py    # TeamMember, Task
│   │   │   ├── blueprint.py   # Artifact, Diagram, APIContract, ValidationReport
│   │   │   └── execution.py   # GenerationJob, Export
│   │   ├── database/          # SQLAlchemy engine, session, base, init_db
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── session.py
│   │   │   └── init_db.py
│   │   ├── generators/        # Blueprint, repo, prompt, deployment generators (Phase 3+)
│   │   ├── validators/        # Architecture & contract validators (Phase 3+)
│   │   └── utils/             # Shared helpers & centralized exception handling
│   │       ├── __init__.py
│   │       └── exceptions.py
│   └── tests/                 # Pytest suite
│       ├── conftest.py
│       ├── test_health.py
│       ├── test_models.py
│       └── test_projects.py
└── docs/
    ├── architecture/
    │   └── SYSTEM_OVERVIEW.md
    ├── api/
    │   └── API_CONTRACTS.md
    └── development/
        ├── PROJECT_STRUCTURE.md
        └── IMPLEMENTATION_ROADMAP.md
```
