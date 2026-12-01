"""Architecture graph generator and canonical Mermaid serializer."""

from __future__ import annotations

import json
import re

from app.ai.base import AIProvider
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import (
    ArchitectureGraph,
    map_component_to_canvas_kind,
)
from app.utils.exceptions import AppException


def _escape_mermaid_label(value: str) -> str:
    """Escape characters that break Mermaid node/edge labels."""
    return "".join(
        ch if re.match(r"[\w .\-]", ch, re.UNICODE) else f"#{ord(ch)};"
        for ch in value
    )


def architecture_to_mermaid(graph: ArchitectureGraph) -> str:
    """Generate canonical Mermaid flowchart source from an ArchitectureGraph."""
    lines = ["flowchart LR"]
    for node in graph.nodes:
        lines.append(f'  {node.id}["{_escape_mermaid_label(node.name)}"]')
    for conn in graph.connections:
        label = _escape_mermaid_label(conn.relationship_type)
        lines.append(f"  {conn.source} -->|{label}| {conn.target}")
    return "\n".join(lines)


def validate_architecture_graph(graph: ArchitectureGraph) -> ArchitectureGraph:
    """Validate and normalize an ArchitectureGraph, raising AppException on structural errors."""
    if not graph.nodes:
        raise AppException(
            "Generated architecture contains no components.",
            code="INVALID_ARCHITECTURE_GRAPH",
        )

    seen_ids: set[str] = set()
    for idx, node in enumerate(graph.nodes):
        if node.id in seen_ids:
            raise AppException(
                f"Duplicate architecture node ID '{node.id}'.",
                code="INVALID_ARCHITECTURE_GRAPH",
            )
        seen_ids.add(node.id)
        if node.kind is None:
            node.kind = map_component_to_canvas_kind(node.component_type)
        if not node.responsibilities:
            node.responsibilities = [node.description]

    # Assign clean grid coordinates if the provider left all positions at origin.
    if all(n.x == 0 and n.y == 0 for n in graph.nodes):
        col_x = {"client": 0.0, "service": 250.0, "storage": 500.0, "worker": 500.0}
        lane_counts: dict[str, int] = {}
        for node in graph.nodes:
            kind_key = (node.kind.value if node.kind else "service")
            row = lane_counts.get(kind_key, 0)
            lane_counts[kind_key] = row + 1
            node.x = col_x.get(kind_key, 250.0)
            node.y = float(row * 160 + (20 if kind_key != "worker" else 180))

    seen_conn_ids: set[str] = set()
    for conn in graph.connections:
        if conn.id in seen_conn_ids:
            raise AppException(
                f"Duplicate architecture connection ID '{conn.id}'.",
                code="INVALID_ARCHITECTURE_GRAPH",
            )
        seen_conn_ids.add(conn.id)
        if conn.source not in seen_ids or conn.target not in seen_ids:
            raise AppException(
                f"Dangling architecture connection '{conn.id}' ({conn.source} -> {conn.target}).",
                code="INVALID_ARCHITECTURE_GRAPH",
            )
        if conn.source == conn.target:
            raise AppException(
                f"Self-referencing architecture connection '{conn.id}' on '{conn.source}'.",
                code="INVALID_ARCHITECTURE_GRAPH",
            )

    for node in graph.nodes:
        for dep in node.dependencies:
            if dep not in seen_ids:
                raise AppException(
                    f"Node '{node.id}' declares unknown dependency '{dep}'.",
                    code="INVALID_ARCHITECTURE_GRAPH",
                )

    return graph


def generate_architecture(
    project: Project,
    spec: ProjectSpecification,
    provider: AIProvider,
) -> ArchitectureGraph:
    """Generate and validate the system architecture graph from an approved specification."""
    prompt = (
        "You are a Senior Software Architect. Design a right-sized, maintainable system "
        "architecture for the approved project specification below.\n"
        "Only include components justified by the requirements—do not invent unnecessary "
        "microservices.\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "rationale": "string",\n'
        '  "nodes": [\n'
        "    {\n"
        '      "id": "lowercase_snake_id",\n'
        '      "name": "Human Readable Service Name",\n'
        '      "component_type": "frontend|backend|api_gateway|authentication|database|ai_ml_service|external_integration|storage|queue|monitoring",\n'
        '      "description": "Clear purpose",\n'
        '      "technology": "e.g. React, FastAPI, PostgreSQL",\n'
        '      "responsibilities": ["..."],\n'
        '      "inputs": ["..."],\n'
        '      "outputs": ["..."],\n'
        '      "dependencies": ["other_node_id"],\n'
        '      "x": 0,\n'
        '      "y": 100\n'
        "    }\n"
        "  ],\n"
        '  "connections": [\n'
        "    {\n"
        '      "id": "conn_1",\n'
        '      "source": "source_node_id",\n'
        '      "target": "target_node_id",\n'
        '      "relationship_type": "HTTPS|SQL|QUEUE|RPC|EVENT",\n'
        '      "description": "What flows across this connection"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Target Stack / Constraints: {json.dumps(spec.tech_stack or project.target_stack or {})}\n"
        f"Approved Specification:\n{json.dumps(spec.spec_payload or {}, ensure_ascii=False)}"
    )

    graph = provider.generate_structured_json(prompt, ArchitectureGraph, max_retries=2)
    return validate_architecture_graph(graph)
