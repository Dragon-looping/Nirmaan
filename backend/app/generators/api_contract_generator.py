"""API contract generator and structural validator."""

from __future__ import annotations

import json

from app.ai.base import AIProvider
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import (
    APIContractSet,
    ArchitectureGraph,
    DatabaseSchemaDesign,
)
from app.utils.exceptions import AppException

ALLOWED_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}


def validate_api_contracts(
    contracts: APIContractSet,
    architecture: ArchitectureGraph,
) -> APIContractSet:
    """Validate API endpoints for uniqueness, REST methods, and valid service references."""
    if not contracts.endpoints:
        raise AppException(
            "Generated API contract set contains no endpoints.",
            code="INVALID_API_CONTRACTS",
        )

    service_ids = {n.id for n in architecture.nodes}
    seen_ids: set[str] = set()
    seen_routes: set[tuple[str, str]] = set()

    for ep in contracts.endpoints:
        ep.method = ep.method.strip().upper()
        if ep.method not in ALLOWED_HTTP_METHODS:
            raise AppException(
                f"Unsupported HTTP method '{ep.method}' on '{ep.path}'.",
                code="INVALID_API_CONTRACTS",
            )
        if ep.id in seen_ids:
            raise AppException(
                f"Duplicate API endpoint ID '{ep.id}'.",
                code="INVALID_API_CONTRACTS",
            )
        seen_ids.add(ep.id)

        route_key = (ep.method, ep.path.strip())
        if route_key in seen_routes:
            raise AppException(
                f"Duplicate API route '{ep.method} {ep.path}'.",
                code="INVALID_API_CONTRACTS",
            )
        seen_routes.add(route_key)

        if ep.related_service_id not in service_ids:
            raise AppException(
                f"API endpoint '{ep.method} {ep.path}' references unknown service '{ep.related_service_id}'.",
                code="INVALID_API_CONTRACTS",
            )

    return contracts


def generate_api_contracts(
    project: Project,
    spec: ProjectSpecification,
    architecture: ArchitectureGraph,
    database_schema: DatabaseSchemaDesign,
    provider: AIProvider,
) -> APIContractSet:
    """Generate implementation-ready REST API contracts from spec, architecture, and DB schema."""
    prompt = (
        "You are a Senior API Architect. Design implementation-ready REST API contracts "
        "consistent with the approved specification, architecture services, and database tables.\n"
        "Use clean REST conventions, avoid duplicate method+path pairs, and map each endpoint "
        "to an existing architecture node ID.\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "endpoints": [\n'
        "    {\n"
        '      "id": "ep_create_item",\n'
        '      "method": "GET|POST|PUT|PATCH|DELETE",\n'
        '      "path": "/api/v1/items",\n'
        '      "summary": "Short endpoint summary",\n'
        '      "description": "Detailed behavior",\n'
        '      "auth_required": true,\n'
        '      "path_params": [{"name": "id", "type": "uuid", "required": true}],\n'
        '      "query_params": [{"name": "limit", "type": "integer", "required": false}],\n'
        '      "request_schema": {"field": "type"},\n'
        '      "response_schema": {"id": "uuid"},\n'
        '      "success_status": 200,\n'
        '      "error_responses": [{"status": 404, "description": "Not found"}],\n'
        '      "related_service_id": "existing_architecture_node_id"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Architecture Nodes: {json.dumps([{'id': n.id, 'name': n.name, 'type': n.component_type.value} for n in architecture.nodes])}\n"
        f"Database Tables: {json.dumps([t.name for t in database_schema.tables])}\n"
        f"Approved Specification:\n{json.dumps(spec.spec_payload or {}, ensure_ascii=False)}"
    )

    contracts = provider.generate_structured_json(prompt, APIContractSet, max_retries=2)
    return validate_api_contracts(contracts, architecture)
