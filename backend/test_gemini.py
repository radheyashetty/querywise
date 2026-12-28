import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import gemini
from backend.main import app

client = TestClient(app)
path = "/api/sample/ask"
question = {"text": "Who are the top 5 customers?", "consent": True}


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.setattr(gemini, "env_file", tmp_path / ".env")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("unexpected API call"))


def test_missing_key_and_consent(monkeypatch):
    assert client.post(path, json={**question, "consent": False}).status_code == 400
    monkeypatch.delenv("GEMINI_API_KEY")
    assert client.post(path, json=question).status_code == 503


@pytest.mark.parametrize("code", [402, 429, 502])
def test_provider_error(monkeypatch, code):
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Response(
        code, request=httpx.Request("POST", url), text="private provider details"))
    result = client.post(path, json=question)
    assert result.status_code == code
    assert "private" not in result.text
    if code == 402:
        assert "free-tier" in result.json()["detail"]


@pytest.mark.parametrize("metric,period,confidence,remaining", [
    (None, None, 1, 2), ("orders", None, 1, 1),
    ("value", "year", 0.6, 2), ("orders", "month", 0.99, 0)
])
def test_clarification(monkeypatch, metric, period, confidence, remaining):
    intent = dict(supported=True, metric=metric, period=period, confidence=confidence)

    def respond(url, **kwargs):
        assert "test-only" not in url + str(kwargs["json"])
        part = {"text": json.dumps(intent)}
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"candidates": [{"content": {"parts": [part]}}]})

    monkeypatch.setattr(httpx, "post", respond)
    result = client.post(path, json=question).json()
    assert len(result.get("questions", [])) == remaining
    assert bool(result["sql"]) == (remaining == 0)


def test_google_env_key_takes_priority(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "vault-placeholder")
    gemini.env_file.write_text("GEMINI_API_KEY=local-placeholder")

    def respond(url, **kwargs):
        assert kwargs["headers"]["x-goog-api-key"] == "vault-placeholder"
        return httpx.Response(429, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", respond)
    result = client.post(path, json=question)
    assert result.status_code == 429
    assert "vault-placeholder" not in result.text


def test_timeout_is_distinct_from_invalid_output(monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("sensitive details")

    monkeypatch.setattr(httpx, "post", timeout)
    result = client.post(path, json=question)
    assert result.status_code == 504
    assert "sensitive" not in result.text
