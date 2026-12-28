import json

import pytest
from fastapi.testclient import TestClient

from backend import gemini
from backend.assistant import Plan
from backend.main import app

client = TestClient(app)


@pytest.fixture
def conversation(monkeypatch):
    sent = []
    tables = client.get("/api/sample").json()
    turn = {
        "text": "Who are my best customers?",
        "answers": [{"question": "Period?", "answer": "All time"}],
        "sql": "SELECT customer_id, SUM(total_amount) FROM orders GROUP BY customer_id",
    }

    def generate(system, text, output):
        sent.append(json.loads(text))
        return Plan(status="success", confidence=1, questions=[], message="Top two",
                    sql=turn["sql"] + " ORDER BY 2 DESC LIMIT 2")

    monkeypatch.setattr(gemini, "generate", generate)
    return dict(tables=tables, history=[turn.copy()], consent=True, text="Now just the top 2"), sent


def test_limit_change_preserves_window(conversation):
    data, sent = conversation
    response = client.post("/api/ask", json=data).json()
    assert "LIMIT 2" in response["sql"]
    assert sent[0]["conversation"] == data["history"]


def test_wrong_schema_never_sent(conversation):
    data, sent = conversation
    data["history"][0]["sql"] = "SELECT * FROM private_notes"
    assert client.post("/api/ask", json=data).status_code == 409
    assert sent == []


def test_new_chat_has_no_implicit_memory(conversation):
    data, sent = conversation
    client.post("/api/ask", json=data)
    data["history"] = []
    response = client.post("/api/ask", json=data).json()
    assert sent[-1]["conversation"] == []
    assert response["status"] == "clarification_needed"


def test_bound_history(conversation):
    data, sent = conversation
    data["history"] *= 7
    assert client.post("/api/ask", json=data).status_code == 422
    assert sent == []
