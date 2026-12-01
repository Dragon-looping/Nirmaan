"""Skill-based, workload-balanced advisory role allocation engine."""

from __future__ import annotations

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.blueprint import Artifact
from app.models.enums import ArtifactType
from app.models.planning import TeamMember
from app.models.project import Project
from app.schemas.phase5 import RoleAllocationResponse, RoleRecommendation
from app.services import blueprint_orchestrator
from app.utils.exceptions import InvalidUploadError, NotFoundError

_ROLE_COMPONENT_AFFINITY: dict[str, set[str]] = {
    "frontend developer": {"frontend"},
    "ui/ux designer": {"frontend"},
    "backend developer": {"backend", "api_gateway", "authentication", "external_integration"},
    "database engineer": {"database", "storage"},
    "ai/ml engineer": {"ai_ml_service"},
    "devops engineer": {"monitoring", "queue", "storage"},
    "full-stack developer": {"frontend", "backend", "api_gateway", "database", "authentication"},
    "project lead": {"backend", "frontend", "api_gateway", "monitoring"},
}

_COMPONENT_REQUIRED_SKILLS: dict[str, list[str]] = {
    "frontend": ["react", "typescript", "css", "html", "ui", "frontend"],
    "backend": ["python", "fastapi", "api", "rest", "node", "backend"],
    "api_gateway": ["api", "rest", "http", "gateway", "routing"],
    "authentication": ["auth", "jwt", "oauth", "security"],
    "database": ["sql", "postgresql", "sqlite", "database", "schema"],
    "storage": ["storage", "s3", "files", "database"],
    "ai_ml_service": ["ai", "llm", "ml", "python", "prompts"],
    "queue": ["redis", "queue", "celery", "worker", "async"],
    "monitoring": ["docker", "ci/cd", "logging", "monitoring", "devops"],
    "external_integration": ["rest", "webhooks", "http", "integration"],
}

_EXP_WEIGHT = {
    "advanced": 1.2,
    "senior": 1.2,
    "intermediate": 1.0,
    "beginner": 0.85,
    "junior": 0.85,
}


def allocate_roles(db: Session, project: Project) -> RoleAllocationResponse:
    """Compute advisory, workload-balanced role and component allocations."""
    members = list(
        db.scalars(
            select(TeamMember)
            .where(TeamMember.project_id == project.id)
            .order_by(TeamMember.created_at.asc())
        ).all()
    )
    if not members:
        raise InvalidUploadError(
            "Add at least one team member before running role allocation."
        )

    blueprint = blueprint_orchestrator.get_blueprint(db, project)
    nodes = blueprint.architecture.nodes

    assigned_workload: dict[uuid.UUID, float] = {m.id: 0.0 for m in members}
    assigned_components: dict[uuid.UUID, list[str]] = {m.id: [] for m in members}
    matched_skills_map: dict[uuid.UUID, set[str]] = {m.id: set() for m in members}
    skill_gaps_map: dict[uuid.UUID, set[str]] = {m.id: set() for m in members}
    responsibilities_map: dict[uuid.UUID, list[str]] = {m.id: [] for m in members}
    unassigned: list[str] = []

    for node in nodes:
        comp_type = node.component_type.lower()
        tech_tokens = {
            tok.strip().lower()
            for tok in node.technology.replace("+", ",").replace("/", ",").split(",")
            if tok.strip()
        }
        expected_skills = set(_COMPONENT_REQUIRED_SKILLS.get(comp_type, [])) | tech_tokens
        est_hours = max(2.0, min(8.0, float(len(node.responsibilities or [1]) * 2.0)))

        best_member: TeamMember | None = None
        best_score = -1.0
        best_matched: set[str] = set()

        for member in members:
            member_skills = {
                s.strip().lower()
                for s in [*(member.skills or []), *(member.preferred_technologies or [])]
                if s.strip()
            }
            matched = member_skills & expected_skills
            # Partial substring match for stack names like "React + TypeScript" vs "react"
            for ms in member_skills:
                for es in expected_skills:
                    if ms in es or es in ms:
                        matched.add(ms)

            role_key = member.role.strip().lower()
            role_bonus = 3.0 if comp_type in _ROLE_COMPONENT_AFFINITY.get(role_key, set()) else 0.5
            exp_mult = _EXP_WEIGHT.get((member.experience_level or "intermediate").lower(), 1.0)
            raw_score = (len(matched) * 2.5 + role_bonus) * exp_mult

            # Balance workload relative to each member's availability_hours
            avail = max(1, int(member.availability_hours or 24))
            load_penalty = 1.0 + (assigned_workload[member.id] / avail) * 2.5
            balanced_score = raw_score / load_penalty

            if balanced_score > best_score:
                best_score = balanced_score
                best_member = member
                best_matched = matched

        if best_member is None:
            unassigned.append(node.name)
            continue

        assigned_components[best_member.id].append(node.name)
        assigned_workload[best_member.id] += est_hours
        matched_skills_map[best_member.id].update(sorted(best_matched))
        responsibilities_map[best_member.id].extend(node.responsibilities or [node.description])

        member_all_skills = {
            s.strip().lower()
            for s in [*(best_member.skills or []), *(best_member.preferred_technologies or [])]
        }
        missing = [t for t in sorted(tech_tokens) if not any(t in ms or ms in t for ms in member_all_skills)]
        skill_gaps_map[best_member.id].update(missing)

    recommendations: list[RoleRecommendation] = []
    for member in members:
        comps = assigned_components[member.id]
        matched_list = sorted(matched_skills_map[member.id])
        gaps_list = sorted(skill_gaps_map[member.id])
        exp_hours = round(assigned_workload[member.id], 2)

        if comps:
            why = (
                f"Selected for {', '.join(comps)} based on {member.role} alignment"
                + (f", matched skills ({', '.join(matched_list)})" if matched_list else "")
                + f", and balanced workload ({exp_hours}h / {member.availability_hours}h available)."
            )
        else:
            why = (
                f"Available for cross-cutting support, testing, and demo preparation "
                f"({member.availability_hours}h available)."
            )

        recommendations.append(
            RoleRecommendation(
                member_id=member.id,
                member_name=member.name,
                recommended_role=member.role,
                matched_skills=matched_list,
                responsibilities=responsibilities_map[member.id][:5],
                assigned_components=comps,
                expected_workload_hours=exp_hours,
                skill_gaps=gaps_list,
                why_selected=why,
            )
        )

    result = RoleAllocationResponse(
        project_id=project.id,
        recommendations=recommendations,
        unassigned_components=unassigned,
        summary=(
            f"Allocated {len(nodes) - len(unassigned)}/{len(nodes)} architecture components "
            f"across {len(members)} team member(s)."
        ),
    )

    db.execute(
        delete(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "team_allocation.json",
        )
    )
    db.add(
        Artifact(
            project_id=project.id,
            artifact_type=ArtifactType.BLUEPRINT,
            name="team_allocation.json",
            format="json",
            structured_data=result.model_dump(mode="json"),
        )
    )
    db.commit()
    return result


def get_saved_allocation(db: Session, project: Project) -> RoleAllocationResponse | None:
    """Return the latest saved role allocation if present."""
    art = db.scalar(
        select(Artifact).where(
            Artifact.project_id == project.id,
            Artifact.artifact_type == ArtifactType.BLUEPRINT,
            Artifact.name == "team_allocation.json",
        )
    )
    if art is None or not art.structured_data:
        return None
    return RoleAllocationResponse.model_validate(art.structured_data)


def reassign_member_role(
    db: Session,
    project: Project,
    member_id: uuid.UUID,
    new_role: str,
) -> TeamMember:
    """Manually override a team member's role."""
    member = db.scalar(
        select(TeamMember).where(
            TeamMember.id == member_id,
            TeamMember.project_id == project.id,
        )
    )
    if member is None:
        raise NotFoundError("TeamMember", str(member_id))
    member.role = new_role.strip()
    db.add(member)
    db.commit()
    db.refresh(member)
    return member
