"""Project CRUD, schema validation, error handling, and contract tests."""

import uuid

from fastapi.testclient import TestClient


def test_project_crud_lifecycle(client: TestClient) -> None:
    # Create
    create_resp = client.post(
        "/api/v1/projects",
        json={
            "name": "Nirmaan Demo",
            "description": "AI Blueprint Generator",
            "target_stack": {"backend": "FastAPI", "frontend": "React"},
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    project_id = created["id"]
    assert created["name"] == "Nirmaan Demo"
    assert created["slug"] == "nirmaan-demo"
    assert created["status"] == "draft"

    # List
    list_resp = client.get("/api/v1/projects")
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["total"] == 1
    assert len(listed["items"]) == 1

    # Get
    get_resp = client.get(f"/api/v1/projects/{project_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == project_id

    # Update
    patch_resp = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"description": "Updated description", "status": "specified"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["description"] == "Updated description"
    assert patch_resp.json()["status"] == "specified"

    # Delete
    del_resp = client.delete(f"/api/v1/projects/{project_id}")
    assert del_resp.status_code == 204

    # Confirm 404 with structured error envelope
    missing_resp = client.get(f"/api/v1/projects/{project_id}")
    assert missing_resp.status_code == 404
    err = missing_resp.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert "timestamp" in err


def test_validation_error_envelope(client: TestClient) -> None:
    resp = client.post("/api/v1/projects", json={"name": "A"})
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert isinstance(err["details"], list)


def test_unimplemented_contract_endpoints_return_501(client: TestClient) -> None:
    create_resp = client.post("/api/v1/projects", json={"name": "Contract Check"})
    project_id = create_resp.json()["id"]

    evaluate_resp = client.post(
        f"/api/v1/projects/{project_id}/evaluate",
        json={},
    )
    assert evaluate_resp.status_code == 501
    assert evaluate_resp.json()["error"]["code"] == "NOT_IMPLEMENTED"

    # Non-existent project still returns 404 before 501
    missing_id = str(uuid.uuid4())
    missing_resp = client.post(
        f"/api/v1/projects/{missing_id}/evaluate",
        json={},
    )
    assert missing_resp.status_code == 404


def test_openapi_schema_contains_all_contracts(client: TestClient) -> None:
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    expected_paths = [
        "/health",
        "/api/v1/health",
        "/api/v1/projects",
        "/api/v1/projects/{project_id}",
        "/api/v1/projects/{project_id}/inputs/text",
        "/api/v1/projects/{project_id}/inputs/pdf",
        "/api/v1/projects/{project_id}/analyze",
        "/api/v1/projects/{project_id}/specification",
        "/api/v1/projects/{project_id}/blueprint",
        "/api/v1/projects/{project_id}/architecture",
        "/api/v1/projects/{project_id}/artifacts",
        "/api/v1/projects/{project_id}/validation",
        "/api/v1/projects/{project_id}/validate",
        "/api/v1/projects/{project_id}/repository",
        "/api/v1/projects/{project_id}/prompts",
        "/api/v1/projects/{project_id}/sprints",
        "/api/v1/projects/{project_id}/evaluate",
        "/api/v1/projects/{project_id}/deployment",
        "/api/v1/projects/{project_id}/export",
        "/api/v1/jobs/{job_id}",
    ]
    for path in expected_paths:
        assert path in paths, f"Missing OpenAPI path: {path}"
