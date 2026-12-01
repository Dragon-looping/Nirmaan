"""Deterministic cross-artifact consistency validator for generated blueprints."""

from __future__ import annotations

from app.models.enums import ValidationStatus
from app.models.project import ProjectSpecification
from app.schemas.blueprint_engine import (
    APIContractSet,
    ArchitectureComponentType,
    ArchitectureGraph,
    CrossArtifactFinding,
    CrossArtifactValidationReport,
    DatabaseSchemaDesign,
    RepositoryStructure,
    TechnologyStackPlan,
)


def validate_blueprint_consistency(
    spec: ProjectSpecification,
    architecture: ArchitectureGraph,
    database_schema: DatabaseSchemaDesign,
    api_contracts: APIContractSet,
    repository: RepositoryStructure,
    technology_stack: TechnologyStackPlan,
) -> CrossArtifactValidationReport:
    """Run all 9 cross-artifact consistency rules and return a structured report."""
    errors: list[CrossArtifactFinding] = []
    warnings: list[CrossArtifactFinding] = []
    suggestions: list[CrossArtifactFinding] = []

    node_map = {n.id: n for n in architecture.nodes}
    seen_nodes: set[str] = set()

    # 1 & 6 & 8: Every architecture service has a purpose, valid dependencies, no duplicate IDs.
    for node in architecture.nodes:
        if node.id in seen_nodes:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="duplicate_id",
                    message=f"Duplicate architecture node ID '{node.id}'.",
                    affected_artifact="architecture",
                    suggested_correction=f"Rename duplicate node ID '{node.id}' to a unique identifier.",
                )
            )
        seen_nodes.add(node.id)

        if not node.description.strip() or not node.responsibilities:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="service_purpose",
                    message=f"Architecture service '{node.name}' lacks a clear purpose or responsibilities.",
                    affected_artifact="architecture",
                    suggested_correction=f"Add description and responsibilities to '{node.id}'.",
                )
            )

        for dep in node.dependencies:
            if dep not in node_map:
                errors.append(
                    CrossArtifactFinding(
                        severity="error",
                        category="invalid_dependency",
                        message=f"Service '{node.id}' depends on unknown component '{dep}'.",
                        affected_artifact="architecture",
                        suggested_correction=f"Remove '{dep}' or add the missing component.",
                    )
                )

    # 7: No dangling graph connections.
    for conn in architecture.connections:
        if conn.source not in node_map or conn.target not in node_map:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="dangling_connection",
                    message=f"Connection '{conn.id}' references missing node ({conn.source} -> {conn.target}).",
                    affected_artifact="architecture",
                    suggested_correction="Ensure both source and target nodes exist in the architecture graph.",
                )
            )

    # 2 & 8: Every API endpoint maps to a valid service; no duplicate (method, path).
    seen_routes: set[tuple[str, str]] = set()
    for ep in api_contracts.endpoints:
        route = (ep.method.upper(), ep.path.strip())
        if route in seen_routes:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="duplicate_endpoint",
                    message=f"Duplicate API endpoint '{route[0]} {route[1]}'.",
                    affected_artifact="api_contracts",
                    suggested_correction="Remove or rename the duplicate endpoint.",
                )
            )
        seen_routes.add(route)

        if ep.related_service_id not in node_map:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="unmapped_endpoint",
                    message=f"Endpoint '{ep.method} {ep.path}' maps to unknown service '{ep.related_service_id}'.",
                    affected_artifact="api_contracts",
                    suggested_correction="Map related_service_id to an existing backend/gateway node.",
                )
            )

    # 3 & 8: Database tables justified, valid PK/FKs, no duplicates.
    table_cols: dict[str, set[str]] = {}
    for table in database_schema.tables:
        if table.name in table_cols:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="duplicate_table",
                    message=f"Duplicate database table '{table.name}'.",
                    affected_artifact="database_schema",
                    suggested_correction=f"Merge or rename duplicate table '{table.name}'.",
                )
            )
        cols = {c.name for c in table.columns}
        table_cols[table.name] = cols
        if not any(c.primary_key for c in table.columns):
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="missing_primary_key",
                    message=f"Database table '{table.name}' has no primary key.",
                    affected_artifact="database_schema",
                    suggested_correction=f"Add an 'id' primary key column to '{table.name}'.",
                )
            )
        if not table.description.strip():
            warnings.append(
                CrossArtifactFinding(
                    severity="warning",
                    category="entity_justification",
                    message=f"Table '{table.name}' has an empty description.",
                    affected_artifact="database_schema",
                    suggested_correction="Document which requirement this entity supports.",
                )
            )

    for table in database_schema.tables:
        for fk in table.foreign_keys:
            if fk.references_table not in table_cols or fk.references_column not in table_cols[fk.references_table]:
                errors.append(
                    CrossArtifactFinding(
                        severity="error",
                        category="invalid_foreign_key",
                        message=f"Foreign key '{table.name}.{fk.column}' references missing '{fk.references_table}.{fk.references_column}'.",
                        affected_artifact="database_schema",
                        suggested_correction="Fix the foreign key target table/column.",
                    )
                )

    # 5: Technology recommendations agree with architecture.
    for rec in technology_stack.recommendations:
        if rec.related_component_id not in node_map:
            errors.append(
                CrossArtifactFinding(
                    severity="error",
                    category="technology_mismatch",
                    message=f"Technology '{rec.technology}' references unknown component '{rec.related_component_id}'.",
                    affected_artifact="technology_stack",
                    suggested_correction="Link recommendation to a valid architecture node.",
                )
            )
        else:
            node = node_map[rec.related_component_id]
            if (
                rec.technology.lower() not in node.technology.lower()
                and node.technology.lower() not in rec.technology.lower()
            ):
                warnings.append(
                    CrossArtifactFinding(
                        severity="warning",
                        category="technology_alignment",
                        message=(
                            f"Component '{node.name}' specifies '{node.technology}', while "
                            f"technology recommendation lists '{rec.technology}'."
                        ),
                        affected_artifact="technology_stack",
                        suggested_correction="Align component technology with the recommended stack.",
                    )
                )

    # 4: Repository structure supports selected technologies.
    repo_text = " ".join(
        f"{e.path} {e.description} {e.responsibility}".lower()
        for e in repository.entries
    )
    if not repository.entries:
        errors.append(
            CrossArtifactFinding(
                severity="error",
                category="empty_repository",
                message="Repository structure contains no files or directories.",
                affected_artifact="repository",
                suggested_correction="Generate practical directories and starter files.",
            )
        )
    elif len(repository.entries) < 4:
        warnings.append(
            CrossArtifactFinding(
                severity="warning",
                category="sparse_repository",
                message="Repository structure has fewer than 4 entries.",
                affected_artifact="repository",
                suggested_correction="Include frontend, backend, database, and README entries.",
            )
        )

    # 9: Cross-artifact contradictions (e.g., DB tables without DB node, APIs without backend/gateway node).
    has_db_node = any(
        n.component_type in {ArchitectureComponentType.DATABASE, ArchitectureComponentType.STORAGE}
        for n in architecture.nodes
    )
    if database_schema.tables and not has_db_node:
        warnings.append(
            CrossArtifactFinding(
                severity="warning",
                category="artifact_contradiction",
                message="Database schema defines tables, but architecture has no database/storage node.",
                affected_artifact="architecture",
                suggested_correction="Add a database component to the architecture graph.",
            )
        )

    has_backend_node = any(
        n.component_type in {ArchitectureComponentType.BACKEND, ArchitectureComponentType.API_GATEWAY}
        for n in architecture.nodes
    )
    if api_contracts.endpoints and not has_backend_node:
        warnings.append(
            CrossArtifactFinding(
                severity="warning",
                category="artifact_contradiction",
                message="API contracts exist, but architecture has no backend or API gateway node.",
                affected_artifact="architecture",
                suggested_correction="Add a backend or API gateway node.",
            )
        )

    if spec.functional_requirements and "test" not in repo_text:
        suggestions.append(
            CrossArtifactFinding(
                severity="suggestion",
                category="testing_readiness",
                message="Consider adding a dedicated tests/ directory to the repository plan.",
                affected_artifact="repository",
                suggested_correction="Add a tests/ directory matching your backend/frontend stack.",
            )
        )

    affected = sorted(
        {
            f.affected_artifact
            for f in [*errors, *warnings, *suggestions]
        }
    )

    if errors:
        status = ValidationStatus.FAILED
        score = max(0.0, 100.0 - len(errors) * 20.0 - len(warnings) * 5.0)
        summary = f"Validation failed with {len(errors)} error(s) and {len(warnings)} warning(s)."
    elif warnings:
        status = ValidationStatus.WARNINGS
        score = max(50.0, 100.0 - len(warnings) * 8.0)
        summary = f"Validation passed with {len(warnings)} warning(s)."
    else:
        status = ValidationStatus.PASSED
        score = 100.0
        summary = "All cross-artifact consistency checks passed."

    return CrossArtifactValidationReport(
        status=status,
        score=score,
        summary=summary,
        errors=errors,
        warnings=warnings,
        suggestions=suggestions,
        affected_artifacts=affected,
    )
