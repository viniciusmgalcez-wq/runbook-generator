import asyncio

import httpx
import pytest

from app.llm.openrouter import OpenRouterError, generate_runbook


def test_provider_rate_limit_becomes_retryable_service_error(monkeypatch):
    class FakeClient:
        def __init__(self, *, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, *_args, **_kwargs):
            return httpx.Response(429, headers={"Retry-After": "9"})

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr("httpx.AsyncClient", FakeClient)
    with pytest.raises(OpenRouterError) as error:
        asyncio.run(generate_runbook("services: {}"))

    assert error.value.status_code == 503
    assert error.value.retry_after == 9


def test_invalid_provider_timeout_is_reported_as_configuration_error(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_TIMEOUT_SECONDS", "0")

    with pytest.raises(OpenRouterError) as error:
        asyncio.run(generate_runbook("services: {}"))

    assert error.value.status_code == 503
    assert "OPENROUTER_TIMEOUT_SECONDS" in str(error.value)


def test_generation_disables_reasoning_and_caps_output(monkeypatch):
    received = {}

    class FakeClient:
        def __init__(self, *, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def post(self, _url, **kwargs):
            received.update(kwargs["json"])
            return httpx.Response(200, json={"choices": [{"message": {"content": "# Resumo\nDemo"}}]})

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr("app.llm.openrouter.httpx.AsyncClient", FakeClient)
    result = asyncio.run(generate_runbook("services: {}"))

    assert result == "# Resumo\nDemo"
    assert received["max_tokens"] == 1400
    assert received["reasoning"] == {"enabled": False}
    assert received["include_reasoning"] is False
