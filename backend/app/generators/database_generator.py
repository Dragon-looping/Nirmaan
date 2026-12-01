"""Database schema generator and Mermaid ERD serializer."""

from __future__ import annotations

import json
import re

from app.ai.base import AIProvider
from app.models.project import Project, ProjectSpecification
from app.schemas.blueprint_engine import ArchitectureGraph, DatabaseSchemaDesign
from app.utils.exceptions import AppException


def _erd_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name.strip())
    return cleaned or "entity"


def database_to_mermaid_erd(schema: DatabaseSchemaDesign) -> str:
    """Serialize a validated DatabaseSchemaDesign into Mermaid erDiagram syntax."""
    lines = ["erDiagram"]
    for rel in schema.relationships:
        src = _erd_ident(rel.source_table).upper()
        tgt = _erd_ident(rel.target_table).upper()
        card = rel.cardinality.strip()
        connector = "}o--||" if "many" in card.lower() or "n" in card.lower() else "||--o{"
        lines.append(f"  {src} {connector} {tgt} : {rel.source_column}")

    for table in schema.tables:
        tname = _erd_ident(table.name).upper()
        fk_cols = {fk.column for fk in table.foreign_keys}
        lines.append(f"  {tname} {{")
        for col in table.columns:
            dtype = re.sub(r"[^A-Za-z0-9_]", "_", col.data_type.lower())
            cname = _erd_ident(col.name)
            markers: list[str] = []
            if col.primary_key:
                markers.append("PK")
            if col.name in fk_cols:
                markers.append("FK")
            suffix = f" {','.join(markers)}" if markers else ""
            lines.append(f"    {dtype} {cname}{suffix}")
        lines.append("  }")
    return "\n".join(lines)


def validate_database_schema(schema: DatabaseSchemaDesign) -> DatabaseSchemaDesign:
    """Validate table uniqueness, primary keys, foreign keys, and relationships."""
    if not schema.tables:
        raise AppException(
            "Generated database schema contains no tables.",
            code="INVALID_DATABASE_SCHEMA",
        )

    table_columns: dict[str, set[str]] = {}
    for table in schema.tables:
        if table.name in table_columns:
            raise AppException(
                f"Duplicate database table '{table.name}'.",
                code="INVALID_DATABASE_SCHEMA",
            )
        col_names: set[str] = set()
        has_pk = False
        for col in table.columns:
            if col.name in col_names:
                raise AppException(
                    f"Duplicate column '{col.name}' in table '{table.name}'.",
                    code="INVALID_DATABASE_SCHEMA",
                )
            col_names.add(col.name)
            if col.primary_key:
                has_pk = True
        if not has_pk:
            raise AppException(
                f"Table '{table.name}' is missing a primary key column.",
                code="INVALID_DATABASE_SCHEMA",
            )
        table_columns[table.name] = col_names

    for table in schema.tables:
        src_cols = table_columns[table.name]
        for fk in table.foreign_keys:
            if fk.column not in src_cols:
                raise AppException(
                    f"Foreign key column '{table.name}.{fk.column}' does not exist.",
                    code="INVALID_DATABASE_SCHEMA",
                )
            if fk.references_table not in table_columns:
                raise AppException(
                    f"Foreign key on '{table.name}.{fk.column}' references unknown table '{fk.references_table}'.",
                    code="INVALID_DATABASE_SCHEMA",
                )
            if fk.references_column not in table_columns[fk.references_table]:
                raise AppException(
                    f"Foreign key on '{table.name}.{fk.column}' references unknown column '{fk.references_table}.{fk.references_column}'.",
                    code="INVALID_DATABASE_SCHEMA",
                )

    for rel in schema.relationships:
        if rel.source_table not in table_columns or rel.target_table not in table_columns:
            raise AppException(
                f"Relationship '{rel.source_table} -> {rel.target_table}' references unknown table.",
                code="INVALID_DATABASE_SCHEMA",
            )
        if (
            rel.source_column not in table_columns[rel.source_table]
            or rel.target_column not in table_columns[rel.target_table]
        ):
            raise AppException(
                f"Relationship '{rel.source_table}.{rel.source_column} -> {rel.target_table}.{rel.target_column}' references unknown column.",
                code="INVALID_DATABASE_SCHEMA",
            )

    return schema


def generate_database_schema(
    project: Project,
    spec: ProjectSpecification,
    architecture: ArchitectureGraph,
    provider: AIProvider,
) -> DatabaseSchemaDesign:
    """Generate and validate the database schema from the approved specification."""
    prompt = (
        "You are a Senior Database Architect. Design a clean, normalized relational database "
        "schema strictly justified by the approved specification and architecture below.\n"
        "Every table must have a primary key, valid foreign keys, and appropriate indexes.\n\n"
        "Return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "dialect": "PostgreSQL|SQLite|MySQL",\n'
        '  "tables": [\n'
        "    {\n"
        '      "name": "snake_case_table",\n'
        '      "description": "Purpose of this table",\n'
        '      "columns": [\n'
        "        {\n"
        '          "name": "id",\n'
        '          "data_type": "UUID|VARCHAR(255)|TEXT|INTEGER|BOOLEAN|TIMESTAMPTZ|JSONB",\n'
        '          "primary_key": true,\n'
        '          "nullable": false,\n'
        '          "unique": true,\n'
        '          "default": null,\n'
        '          "description": "Primary key"\n'
        "        }\n"
        "      ],\n"
        '      "foreign_keys": [\n'
        "        {\n"
        '          "column": "user_id",\n'
        '          "references_table": "users",\n'
        '          "references_column": "id",\n'
        '          "on_delete": "CASCADE"\n'
        "        }\n"
        "      ],\n"
        '      "indexes": ["idx_table_col"]\n'
        "    }\n"
        "  ],\n"
        '  "relationships": [\n'
        "    {\n"
        '      "source_table": "orders",\n'
        '      "source_column": "user_id",\n'
        '      "target_table": "users",\n'
        '      "target_column": "id",\n'
        '      "cardinality": "many-to-one"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        f"Project Name: {project.name}\n"
        f"Architecture Nodes: {json.dumps([n.model_dump() for n in architecture.nodes], ensure_ascii=False)}\n"
        f"Approved Specification:\n{json.dumps(spec.spec_payload or {}, ensure_ascii=False)}"
    )

    schema = provider.generate_structured_json(prompt, DatabaseSchemaDesign, max_retries=2)
    return validate_database_schema(schema)
