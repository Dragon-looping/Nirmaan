"""Comprehensive tests for the Phase 04 Blueprint Generation Engine."""

from __future__ import annotations

from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.base import AIProvider, AnalysisContext
from app.ai.schemas import AnalysisResult
from app.api.deps import get_ai_provider_dep
from app.database.session import get_db
from app.generators.api_contract_generator import validate_api_contracts
from app.generators.architecture_generator import (
    architecture_to_mermaid,
    validate_architecture_graph,
)
from app.generators.database_generator import validate_database_schema
from app.main import create_app
from app.models.blueprint import APIContract, Artifact, Diagram, ValidationReport
from app.models.enums import JobStatus, JobType, ProjectStatus, ValidationStatus
from app.models.execution import GenerationJob
from app.models.project import Project
from app.schemas.blueprint_engine import (
    APIContractSet,
    ArchitectureComponentType,
    ArchitectureConnection,
    ArchitectureGraph,
    ArchitectureNode,
    DatabaseColumn,
    DatabaseForeignKey,
    DatabaseRelationship,
    DatabaseSchemaDesign,
    DatabaseTable,
    GeneratedAPIEndpoint,
    RepositoryEntry,
    RepositoryStructure,
    TechnologyRecommendation,
    TechnologyStackPlan,
)
from app.utils.exceptions import AIProviderError, AppException
from app.validators.blueprint_validator import validate_blueprint_consistency

TModel = TypeVar("TModel", bound=BaseModel)


class StubBlueprintProvider(AIProvider):
    """Deterministic AI provider returning valid structured objects for every blueprint stage."""

    def analyze_project(self, context: AnalysisContext) -> AnalysisResult:
        return AnalysisResult(
            problem_statement=f"Coordinate {context.project_name} workflows.",
            target_users=["Students", "Team Leads"],
            user_needs=["Clear task tracking"],
            functional_requirements=["Create and list records", "Persist data"],
            non_functional_requirements=["Fast response under 500ms"],
            core_features=["Dashboard", "API backend"],
            optional_features=["Email alerts"],
            constraints=["24h hackathon"],
            risks=["Scope creep"],
            assumptions=["Web browser access"],
            proposed_solution="React + FastAPI + PostgreSQL web app.",
        )

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        if schema_cls is ArchitectureGraph:
            return schema_cls.model_validate(
                ArchitectureGraph(
                    rationale="Right-sized 3-tier web architecture.",
                    nodes=[
                        ArchitectureNode(
                            id="web_client",
                            name="Web Client",
                            component_type=ArchitectureComponentType.FRONTEND,
                            description="Interactive React workspace",
                            technology="React + TypeScript",
                            responsibilities=["Render UI", "Call REST API"],
                            inputs=["User actions"],
                            outputs=["HTTPS requests"],
                            dependencies=["api_server"],
                            x=0,
                            y=100,
                        ),
                        ArchitectureNode(
                            id="api_server",
                            name="API Server",
                            component_type=ArchitectureComponentType.BACKEND,
                            description="FastAPI application backend",
                            technology="FastAPI",
                            responsibilities=["Validate requests", "Persist records"],
                            inputs=["HTTPS requests"],
                            outputs=["JSON responses", "SQL queries"],
                            dependencies=["postgres_db"],
                            x=250,
                            y=100,
                        ),
                        ArchitectureNode(
                            id="postgres_db",
                            name="PostgreSQL DB",
                            component_type=ArchitectureComponentType.DATABASE,
                            description="Primary relational store",
                            technology="PostgreSQL",
                            responsibilities=["Store records reliably"],
                            inputs=["SQL queries"],
                            outputs=["Rows"],
                            dependencies=[],
                            x=500,
                            y=100,
                        ),
                    ],
                    connections=[
                        ArchitectureConnection(
                            id="c1",
                            source="web_client",
                            target="api_server",
                            relationship_type="HTTPS",
                            description="REST API calls",
                        ),
                        ArchitectureConnection(
                            id="c2",
                            source="api_server",
                            target="postgres_db",
                            relationship_type="SQL",
                            description="Relational persistence",
                        ),
                    ],
                ).model_dump()
            )
        if schema_cls is DatabaseSchemaDesign:
            return schema_cls.model_validate(
                DatabaseSchemaDesign(
                    dialect="PostgreSQL",
                    tables=[
                        DatabaseTable(
                            name="users",
                            description="Application users",
                            columns=[
                                DatabaseColumn(name="id", data_type="UUID", primary_key=True, nullable=False),
                                DatabaseColumn(name="email", data_type="VARCHAR(255)", nullable=False, unique=True),
                            ],
                            indexes=["idx_users_email"],
                        ),
                        DatabaseTable(
                            name="items",
                            description="Tracked project items",
                            columns=[
                                DatabaseColumn(name="id", data_type="UUID", primary_key=True, nullable=False),
                                DatabaseColumn(name="owner_id", data_type="UUID", nullable=False),
                                DatabaseColumn(name="title", data_type="VARCHAR(200)", nullable=False),
                            ],
                            foreign_keys=[
                                DatabaseForeignKey(
                                    column="owner_id",
                                    references_table="users",
                                    references_column="id",
                                )
                            ],
                            indexes=["idx_items_owner_id"],
                        ),
                    ],
                    relationships=[
                        DatabaseRelationship(
                            source_table="items",
                            source_column="owner_id",
                            target_table="users",
                            target_column="id",
                            cardinality="many-to-one",
                        )
                    ],
                ).model_dump()
            )
        if schema_cls is APIContractSet:
            return schema_cls.model_validate(
                APIContractSet(
                    endpoints=[
                        GeneratedAPIEndpoint(
                            id="ep_list_items",
                            method="GET",
                            path="/api/v1/items",
                            summary="List items",
                            description="Return all items",
                            auth_required=True,
                            request_schema=None,
                            response_schema={"items": "array"},
                            success_status=200,
                            error_responses=[{"status": 401, "description": "Unauthorized"}],
                            related_service_id="api_server",
                        ),
                        GeneratedAPIEndpoint(
                            id="ep_create_item",
                            method="POST",
                            path="/api/v1/items",
                            summary="Create item",
                            description="Persist a new item",
                            auth_required=True,
                            request_schema={"title": "string"},
                            response_schema={"id": "uuid", "title": "string"},
                            success_status=201,
                            error_responses=[{"status": 422, "description": "Validation error"}],
                            related_service_id="api_server",
                        ),
                    ]
                ).model_dump()
            )
        if schema_cls is RepositoryStructure:
            return schema_cls.model_validate(
                RepositoryStructure(
                    stack_summary="React + TypeScript + FastAPI + PostgreSQL",
                    entries=[
                        RepositoryEntry(
                            name="README.md",
                            path="README.md",
                            entry_type="file",
                            description="Project setup guide",
                            related_module="docs",
                            responsibility="Onboarding instructions",
                            content="# Project Blueprint\n",
                        ),
                        RepositoryEntry(
                            name="main.py",
                            path="backend/app/main.py",
                            entry_type="file",
                            description="FastAPI entry point",
                            related_module="api_server",
                            responsibility="Mount API routers",
                            content="from fastapi import FastAPI\napp = FastAPI()\n",
                        ),
                        RepositoryEntry(
                            name="tests",
                            path="backend/tests",
                            entry_type="directory",
                            description="Backend test suite",
                            related_module="api_server",
                            responsibility="Automated verification",
                        ),
                        RepositoryEntry(
                            name="App.tsx",
                            path="frontend/src/App.tsx",
                            entry_type="file",
                            description="React root component",
                            related_module="web_client",
                            responsibility="Client routing and views",
                            content="export function App() { return null; }\n",
                        ),
                    ],
                ).model_dump()
            )
        if schema_cls is TechnologyStackPlan:
            return schema_cls.model_validate(
                TechnologyStackPlan(
                    recommendations=[
                        TechnologyRecommendation(
                            technology="React + TypeScript",
                            category="Frontend",
                            reason="Type-safe component UI",
                            alternatives=["Vue 3"],
                            trade_offs="Requires build step",
                            related_component_id="web_client",
                        ),
                        TechnologyRecommendation(
                            technology="FastAPI",
                            category="Backend",
                            reason="Fast typed Python APIs",
                            alternatives=["Django"],
                            trade_offs="Fewer built-in batteries than Django",
                            related_component_id="api_server",
                        ),
                        TechnologyRecommendation(
                            technology="PostgreSQL",
                            category="Database",
                            reason="ACID relational integrity",
                            alternatives=["SQLite"],
                            trade_offs="Requires hosted DB instance",
                            related_component_id="postgres_db",
                        ),
                    ]
                ).model_dump()
            )
        raise AssertionError(f"Unexpected schema {schema_cls}")


class FailingBlueprintProvider(StubBlueprintProvider):
    """Simulates an AI provider failure during blueprint generation."""

    def generate_structured_json(
        self,
        prompt: str,
        schema_cls: type[TModel],
        *,
        max_retries: int = 2,
    ) -> TModel:
        if schema_cls is DatabaseSchemaDesign:
            raise AIProviderError("Malformed JSON from AI provider.")
        return super().generate_structured_json(prompt, schema_cls, max_retries=max_retries)


def _setup_project_with_spec(
    client: TestClient,
    *,
    approve: bool,
) -> tuple[str, str]:
    p_resp = client.post("/api/v1/projects", json={"name": "Blueprint Demo"})
    assert p_resp.status_code == 201
    project_id = p_resp.json()["id"]

    in_resp = client.post(
        f"/api/v1/projects/{project_id}/inputs/text",
        json={"raw_text": "Build an issue tracker with FastAPI and React."},
    )
    assert in_resp.status_code == 201

    an_resp = client.post(f"/api/v1/projects/{project_id}/analyze", json={})
    assert an_resp.status_code == 202

    spec_resp = client.get(f"/api/v1/projects/{project_id}/specification")
    assert spec_resp.status_code == 200
    spec = spec_resp.json()

    if approve:
        put_resp = client.put(
            f"/api/v1/projects/{project_id}/specification",
            json={
                "title": "Blueprint Demo",
                "problem_statement": spec["problem_statement"],
                "functional_requirements": spec["functional_requirements"],
                "non_functional_requirements": spec["non_functional_requirements"],
                "constraints": spec["constraints"],
                "spec_payload": spec["spec_payload"],
            },
        )
        assert put_resp.status_code == 200
    return project_id, spec["id"]


def test_generation_requires_approved_specification(test_db_session: Session) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubBlueprintProvider()

    with TestClient(app) as client:
        project_id, spec_id = _setup_project_with_spec(client, approve=False)
        resp = client.post(
            f"/api/v1/projects/{project_id}/blueprint",
            json={"specification_id": spec_id},
        )
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "CONFLICT"


def test_successful_blueprint_generation_persistence_edit_and_regeneration(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: StubBlueprintProvider()

    with TestClient(app) as client:
        project_id, spec_id = _setup_project_with_spec(client, approve=True)

        gen_resp = client.post(
            f"/api/v1/projects/{project_id}/blueprint",
            json={"specification_id": spec_id},
        )
        assert gen_resp.status_code == 202
        job = gen_resp.json()
        assert job["status"] == "succeeded"
        assert job["progress_percent"] == 100

        # GET /blueprint
        bp_resp = client.get(f"/api/v1/projects/{project_id}/blueprint")
        assert bp_resp.status_code == 200
        bp = bp_resp.json()
        assert len(bp["architecture"]["nodes"]) == 3
        assert len(bp["database_schema"]["tables"]) == 2
        assert len(bp["api_contracts"]) == 2
        assert len(bp["repository"]["entries"]) == 4
        assert len(bp["technology_stack"]["recommendations"]) == 3
        assert bp["validation"]["status"] == "passed"
        assert "flowchart LR" in bp["mermaid_architecture"]
        assert "erDiagram" in bp["mermaid_erd"]

        # GET /artifacts and GET /validation
        art_resp = client.get(f"/api/v1/projects/{project_id}/artifacts")
        assert art_resp.status_code == 200
        assert len(art_resp.json()["diagrams"]) == 2
        assert len(art_resp.json()["api_contracts"]) == 2

        val_resp = client.get(f"/api/v1/projects/{project_id}/validation")
        assert val_resp.status_code == 200
        assert val_resp.json()["status"] == "passed"

        # Rename architecture node via PUT /architecture and verify Mermaid sync
        edited_nodes = bp["architecture"]["nodes"]
        edited_nodes[1]["name"] = "Core API Gateway"
        put_arch = client.put(
            f"/api/v1/projects/{project_id}/architecture",
            json={
                "nodes": edited_nodes,
                "connections": bp["architecture"]["connections"],
            },
        )
        assert put_arch.status_code == 200
        assert "Core API Gateway" in put_arch.json()["mermaid_architecture"]

        # Re-run POST /validate on edited blueprint
        reval = client.post(f"/api/v1/projects/{project_id}/validate", json={})
        assert reval.status_code == 200
        assert reval.json()["status"] == "passed"

        # Regenerate blueprint and ensure no uncontrolled duplicate artifacts
        regen = client.post(
            f"/api/v1/projects/{project_id}/blueprint",
            json={"specification_id": spec_id},
        )
        assert regen.status_code == 202

    assert len(list(test_db_session.scalars(select(Diagram)).all())) == 2
    assert len(list(test_db_session.scalars(select(APIContract)).all())) == 2


def test_ai_failure_marks_job_failed_without_partial_blueprint(
    test_db_session: Session,
) -> None:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: test_db_session
    app.dependency_overrides[get_ai_provider_dep] = lambda: FailingBlueprintProvider()

    with TestClient(app) as client:
        project_id, spec_id = _setup_project_with_spec(client, approve=True)
        resp = client.post(
            f"/api/v1/projects/{project_id}/blueprint",
            json={"specification_id": spec_id},
        )
        assert resp.status_code == 502
        assert resp.json()["error"]["code"] == "AI_PROVIDER_ERROR"

    jobs = list(
        test_db_session.scalars(
            select(GenerationJob).where(GenerationJob.job_type == JobType.BLUEPRINT)
        ).all()
    )
    assert len(jobs) == 1
    assert jobs[0].status == JobStatus.FAILED
    assert len(list(test_db_session.scalars(select(Artifact)).all())) == 0
    project = test_db_session.scalar(select(Project))
    assert project is not None and project.status == ProjectStatus.FAILED


def test_deterministic_validators_catch_dangling_and_invalid_structures() -> None:
    # Dangling connection
    bad_graph = ArchitectureGraph(
        nodes=[
            ArchitectureNode(
                id="a",
                name="A",
                component_type=ArchitectureComponentType.BACKEND,
                description="Backend",
                technology="FastAPI",
                responsibilities=["Serve API"],
            )
        ],
        connections=[
            ArchitectureConnection(
                id="c1",
                source="a",
                target="missing",
                relationship_type="SQL",
                description="Broken link",
            )
        ],
    )
    try:
        validate_architecture_graph(bad_graph)
        assert False, "Expected AppException for dangling connection"
    except AppException as exc:
        assert exc.code == "INVALID_ARCHITECTURE_GRAPH"

    # Missing primary key
    bad_db = DatabaseSchemaDesign(
        tables=[
            DatabaseTable(
                name="logs",
                description="Logs",
                columns=[DatabaseColumn(name="message", data_type="TEXT", primary_key=False)],
            )
        ]
    )
    try:
        validate_database_schema(bad_db)
        assert False, "Expected AppException for missing primary key"
    except AppException as exc:
        assert exc.code == "INVALID_DATABASE_SCHEMA"

    # Duplicate route
    valid_graph = validate_architecture_graph(
        ArchitectureGraph(nodes=bad_graph.nodes, connections=[])
    )
    assert "flowchart LR" in architecture_to_mermaid(valid_graph)
    dup_api = APIContractSet(
        endpoints=[
            GeneratedAPIEndpoint(
                id="e1",
                method="GET",
                path="/items",
                summary="List",
                description="List",
                related_service_id="a",
            ),
            GeneratedAPIEndpoint(
                id="e2",
                method="GET",
                path="/items",
                summary="List again",
                description="List again",
                related_service_id="a",
            ),
        ]
    )
    try:
        validate_api_contracts(dup_api, valid_graph)
        assert False, "Expected AppException for duplicate route"
    except AppException as exc:
        assert exc.code == "INVALID_API_CONTRACTS"

    # Cross-artifact validator catches unmapped endpoint when called directly
    from app.models.project import ProjectSpecification

    dummy_spec = ProjectSpecification(title="S", functional_requirements=["R1"])
    report = validate_blueprint_consistency(
        spec=dummy_spec,
        architecture=valid_graph,
        database_schema=DatabaseSchemaDesign(
            tables=[
                DatabaseTable(
                    name="items",
                    description="Items",
                    columns=[DatabaseColumn(name="id", data_type="UUID", primary_key=True)],
                )
            ]
        ),
        api_contracts=APIContractSet(
            endpoints=[
                GeneratedAPIEndpoint(
                    id="e1",
                    method="GET",
                    path="/items",
                    summary="List",
                    description="List",
                    related_service_id="unknown_service",
                )
            ]
        ),
        repository=RepositoryStructure(
            stack_summary="FastAPI",
            entries=[
                RepositoryEntry(
                    name="main.py",
                    path="main.py",
                    entry_type="file",
                    description="Entry",
                    related_module="a",
                    responsibility="Serve",
                )
            ],
        ),
        technology_stack=TechnologyStackPlan(
            recommendations=[
                TechnologyRecommendation(
                    technology="FastAPI",
                    category="Backend",
                    reason="Typed",
                    alternatives=[],
                    trade_offs="None",
                    related_component_id="a",
                )
            ]
        ),
    )
    assert report.status == ValidationStatus.FAILED
    assert len(report.errors) >= 1
