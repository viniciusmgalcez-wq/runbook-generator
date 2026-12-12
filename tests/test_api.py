import asyncio

from fastapi.testclient import TestClient

from app.llm.openrouter import OpenRouterError
from app.main import app


def test_generate_sends_redacted_config_to_model(monkeypatch):
    received = {}

    async def fake_generate(configuration):
        received["configuration"] = configuration
        return "# Resumo\nDemo"

    monkeypatch.setattr("app.main.generate_runbook", fake_generate)
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            files=[("files", ("compose.yml", b"services:\n  db:\n    environment:\n      POSTGRES_PASSWORD: plaintext\n", "text/yaml"))],
        )

    assert response.status_code == 200
    assert response.json()["secrets_redacted"] is True
    assert "plaintext" not in received["configuration"]
    assert "[REDACTED]" in received["configuration"]


def test_generate_rejects_unsupported_upload_type():
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            files=[("files", ("script.py", b"print('no')", "text/plain"))],
        )

    assert response.status_code == 415


def test_generate_rejects_aggregate_upload_over_limit(monkeypatch):
    async def fake_generate(_configuration):
        return "# Resumo\nDemo"

    monkeypatch.setattr("app.main.generate_runbook", fake_generate)
    monkeypatch.setattr("app.main.MAX_TOTAL_UPLOAD_BYTES", 3)
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            files=[
                ("files", ("one.txt", b"aa", "text/plain")),
                ("files", ("two.txt", b"bb", "text/plain")),
            ],
        )

    assert response.status_code == 413


def test_generate_returns_retry_after_when_provider_is_rate_limited(monkeypatch):
    async def fake_generate(_configuration):
        raise OpenRouterError("Limite temporário.", status_code=503, retry_after=12)

    monkeypatch.setattr("app.main.generate_runbook", fake_generate)
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            files=[("files", ("compose.yml", b"services: {}", "text/yaml"))],
        )

    assert response.status_code == 503
    assert response.headers["retry-after"] == "12"
    assert response.json()["detail"] == "Limite temporário."


def test_generate_rejects_when_generation_slots_are_full(monkeypatch):
    monkeypatch.setattr("app.main.GENERATION_SEMAPHORE", asyncio.Semaphore(0))
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            files=[("files", ("compose.yml", b"services: {}", "text/yaml"))],
        )

    assert response.status_code == 503
    assert response.headers["retry-after"] == "5"


def test_generate_rejects_declared_oversized_request_body():
    with TestClient(app) as client:
        response = client.post(
            "/api/generate",
            content=b"x",
            headers={
                "Content-Type": "multipart/form-data; boundary=demo",
                "Content-Length": "99999999",
            },
        )

    assert response.status_code == 413
