from fastapi.testclient import TestClient

from app.main import app
from app.security import ReviewerContext, reviewer_context


def test_health_endpoint() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_requires_supabase_token() -> None:
    response = TestClient(app).post(
        "/analyze",
        json={
            "workspace_id": "workspace-test",
            "title": "Test request",
            "raw_request": "Check a policy.",
        },
    )
    assert response.status_code == 401


def test_analyze_rejects_workspace_mismatch() -> None:
    app.dependency_overrides[reviewer_context] = lambda: ReviewerContext(
        user_id="user-test",
        workspace_id="workspace-allowed",
        role="reviewer",
        client=None,  # type: ignore[arg-type] - the route rejects before using the client
    )
    try:
        response = TestClient(app).post(
            "/analyze",
            headers={"X-Workspace-ID": "workspace-allowed"},
            json={
                "workspace_id": "workspace-other",
                "title": "Test request",
                "raw_request": "Check a policy.",
            },
        )
    finally:
        app.dependency_overrides.pop(reviewer_context, None)
    assert response.status_code == 403
