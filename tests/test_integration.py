import pytest
from unittest.mock import AsyncMock
from fastapi.testclient import TestClient

from app.main import app


# These tests exercise the FastAPI HTTP routes end-to-end with the real app wiring
# (routing, request validation, and template rendering) while mocking external
# boundaries (Auth service and outbound email provider). This keeps tests fast
# and deterministic without requiring external services.


@pytest.fixture(scope="module")
def client():
    """Provide a TestClient bound to the real FastAPI app for HTTP-level tests."""
    return TestClient(app)


def test_health_check(client):
    # Simple liveness probe for the service
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"] == "Service is up and running"
    assert data["data"] is None
    assert data["error"] is None


def test_cors_preflight_comment_update(client):
    """CORS middleware should respond to preflight with permissive headers per config."""
    origin = "https://example.com"
    resp = client.options(
        "/send/comment-update",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code in (200, 204)
    # With allow_credentials=True, Starlette echoes the Origin instead of '*'
    assert resp.headers.get("access-control-allow-origin") in ("*", origin)
    allow_methods = resp.headers.get("access-control-allow-methods", "")
    assert "POST" in allow_methods or allow_methods == "*"


def test_cors_preflight_prediction_update(client):
    origin = "https://example.com"
    resp = client.options(
        "/send/prediction-update",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert resp.status_code in (200, 204)
    assert resp.headers.get("access-control-allow-origin") in ("*", origin)


@pytest.mark.asyncio
async def test_send_comment_update_success(client, mocker):
    # Stub auth call to avoid real network
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=(
        "user@example.com", "Jane Doe"
    )))

    # Validate that template rendered by inspecting the MessageSchema passed to send_email
    async def _fake_send_email(message, background_tasks):
        assert message.subject == "New Comment on Your Post 🌱"
        # Ensure key data is present in the rendered HTML body
        assert "Jane Doe" in message.body
        assert "My Post" in message.body
        assert "A great comment" in message.body
        # Check important headers are set to prevent auto replies
        assert message.headers.get("Reply-To") == "no-reply@leafscan.com"
        assert message.headers.get("X-Auto-Response-Suppress") == "All"
        # Recipients should include the resolved user email
        assert message.recipients == ["user@example.com"]
        return {"status": "Email sent successfully"}

    mocker.patch("app.controllers.email.send_email", new=AsyncMock(side_effect=_fake_send_email))

    payload = {
        "user_id": "user-123",
        "post_title": "My Post",
        "comment": "A great comment",
        "link": "https://example.com/post/1"
    }

    resp = client.post("/send/comment-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Email sent successfully"
    assert body["data"] is None
    assert body["errors"] is None


@pytest.mark.asyncio
async def test_send_comment_update_auth_failure(client, mocker):
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(side_effect=Exception("Auth down")))

    payload = {
        "user_id": "user-404",
        "post_title": "My Post",
        "comment": "A comment",
        "link": "https://example.com/post/1"
    }

    resp = client.post("/send/comment-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "failed to fetch user details"
    assert body["data"] is None
    assert "Auth down" in body["errors"]


@pytest.mark.asyncio
async def test_send_comment_update_send_failure(client, mocker):
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=(
        "user@example.com", "Jane Doe"
    )))

    mocker.patch("app.controllers.email.send_email", new=AsyncMock(side_effect=Exception("SMTP error")))

    payload = {
        "user_id": "user-123",
        "post_title": "My Post",
        "comment": "A comment",
        "link": "https://example.com/post/1"
    }

    resp = client.post("/send/comment-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Failed to send email"
    assert body["data"] is None
    assert "SMTP error" in body["errors"]


@pytest.mark.asyncio
async def test_send_prediction_update_success(client, mocker):
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=(
        "user@example.com", "John Doe"
    )))

    async def _fake_send_email(message, background_tasks):
        assert message.subject == "Your Plant Disease Diagnosis is Ready 🌿"
        # Basic content checks from template
        assert "Tomato" in message.body
        assert "Leaf Spot" in message.body
        assert "0.9" in message.body or "90" in message.body
        # Verify recipients and headers are present
        assert message.recipients == ["user@example.com"]
        assert message.headers.get("Auto-Submitted") == "auto-generated"
        return {"status": "Email sent successfully"}

    mocker.patch("app.controllers.email.send_email", new=AsyncMock(side_effect=_fake_send_email))

    payload = {
        "user_id": "user-789",
        "diseaseData": {
            "causes": "Fungal",
            "care_advices": "Apply fungicide",
            "description": "Common disease",
            "disease_name": "Leaf Spot",
            "plant_name": "Tomato",
            "spread_mechanisms": "Wind",
            "symptoms": "Brown spots",
            "confidence": 0.9
        },
        "image_url": "https://example.com/image.jpg"
    }

    resp = client.post("/send/prediction-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Email sent successfully"
    assert body["data"] is None
    assert body["errors"] is None


@pytest.mark.asyncio
async def test_send_prediction_update_auth_failure(client, mocker):
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(side_effect=Exception("Auth not reachable")))

    payload = {
        "user_id": "user-000",
        "diseaseData": {
            "causes": "Fungal",
            "care_advices": "Apply fungicide",
            "description": "Common disease",
            "disease_name": "Leaf Spot",
            "plant_name": "Tomato",
            "spread_mechanisms": "Wind",
            "symptoms": "Brown spots",
            "confidence": 0.9
        },
        "image_url": "https://example.com/image.jpg"
    }

    resp = client.post("/send/prediction-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "failed to fetch user details"
    assert body["data"] is None
    assert "Auth not reachable" in body["errors"]


@pytest.mark.asyncio
async def test_send_prediction_update_send_failure(client, mocker):
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=(
        "user@example.com", "John Doe"
    )))

    mocker.patch("app.controllers.email.send_email", new=AsyncMock(side_effect=Exception("Email provider timeout")))

    payload = {
        "user_id": "user-789",
        "diseaseData": {
            "causes": "Fungal",
            "care_advices": "Apply fungicide",
            "description": "Common disease",
            "disease_name": "Leaf Spot",
            "plant_name": "Tomato",
            "spread_mechanisms": "Wind",
            "symptoms": "Brown spots",
            "confidence": 0.9
        },
        "image_url": "https://example.com/image.jpg"
    }

    resp = client.post("/send/prediction-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Failed to send email"
    assert body["data"] is None
    assert "Email provider timeout" in body["errors"]


@pytest.mark.asyncio
async def test_send_comment_update_template_missing_returns_500(client, mocker):
    """If template rendering fails before send_email, the exception is unhandled -> 500."""
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=(
        "user@example.com", "Jane Doe"
    )))
    # Force create_html_content to raise, simulating missing template files
    mocker.patch("app.controllers.email.create_html_content", side_effect=FileNotFoundError("No templates found"))

    payload = {
        "user_id": "user-123",
        "post_title": "My Post",
        "comment": "A comment",
        "link": "https://example.com/post/1"
    }

    # Use a client that doesn't re-raise server exceptions so we can assert 500
    with TestClient(app, raise_server_exceptions=False) as c:
        resp = c.post("/send/comment-update", json=payload)
        # Unhandled exception yields 500 Internal Server Error
        assert resp.status_code == 500


def test_send_comment_update_validation_error_422(client):
    """Missing required field should trigger FastAPI/Pydantic validation error (422)."""
    # Missing 'comment' field
    payload = {
        "user_id": "user-123",
        "post_title": "My Post",
        "link": "https://example.com/post/1"
    }
    resp = client.post("/send/comment-update", json=payload)
    assert resp.status_code == 422


def test_send_prediction_update_missing_diseaseData_422(client):
    """Missing diseaseData should yield 422 validation error."""
    payload = {
        "user_id": "user-789",
        # "diseaseData" omitted
        "image_url": "https://example.com/image.jpg"
    }
    resp = client.post("/send/prediction-update", json=payload)
    assert resp.status_code == 422


def test_send_prediction_update_bad_confidence_type_422(client):
    """Wrong type for confidence (expects float) should return 422."""
    payload = {
        "user_id": "user-789",
        "diseaseData": {
            "causes": "Fungal",
            "care_advices": "Apply fungicide",
            "description": "Common disease",
            "disease_name": "Leaf Spot",
            "plant_name": "Tomato",
            "spread_mechanisms": "Wind",
            "symptoms": "Brown spots",
            "confidence": "high"  # invalid type
        },
        "image_url": "https://example.com/image.jpg"
    }
    resp = client.post("/send/prediction-update", json=payload)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_send_comment_update_default_user_name_used(client, mocker):
    """If auth returns empty email and default name, template should still render 'User'."""
    # Use a valid email to satisfy MessageSchema validators but keep default name
    mocker.patch("app.controllers.email.get_user_details", new=AsyncMock(return_value=("user@example.com", "User")))

    async def _fake_send_email(message, background_tasks):
        # controller uses the email returned by auth
        assert message.recipients == ["user@example.com"]
        # default user name appears in the template
        assert "User" in message.body
        return {"status": "Email sent successfully"}

    mocker.patch("app.controllers.email.send_email", new=AsyncMock(side_effect=_fake_send_email))

    payload = {
        "user_id": "user-123",
        "post_title": "My Post",
        "comment": "A comment",
        "link": "https://example.com/post/1"
    }

    resp = client.post("/send/comment-update", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"] == "Email sent successfully"
