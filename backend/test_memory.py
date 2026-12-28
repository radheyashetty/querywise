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


def test_only_matching_rules_go_to_model(conversation):
    data, sent = conversation
    data["text"] = "Show my VIP customers and inactive customers"
    vip = dict(term="VIP_customer", meaning="Spend above 5000",
               expression="SUM(orders.total_amount) > 5000")
    data["glossary"] = [vip, dict(term="active", meaning="Secret unrelated definition")]
    assert client.post("/api/ask", json=data).status_code == 200
    assert sent[-1]["glossary"] == [vip]


def test_do_not_repeat_glossary_period(conversation, monkeypatch):
    data, _ = conversation
    rule = dict(term="best customer", meaning="Highest spend over all time",
                expression="SUM(orders.total_amount)")
    data.update(text="Top 2 best customers", history=[], glossary=[rule])

    def generate(*args):
        return Plan(status="success", confidence=1, questions=[], message="Ranked",
                    used_terms=["Best customer", "invented"],
                    sql="SELECT customer_id, SUM(total_amount) FROM orders GROUP BY customer_id ORDER BY 2 DESC LIMIT 2")

    monkeypatch.setattr(gemini, "generate", generate)
    result = client.post("/api/ask", json=data).json()
    assert result["status"] == "success"
    assert result["definitions_used"] == [rule]
    assert result["assumptions_used"][0]["answer"] == rule["meaning"]


def test_bad_expression_never_sent(conversation):
    data, sent = conversation
    rule = dict(term="top", meaning="Gross profit", expression="SUM(orders.missing)")
    data["glossary"] = [rule]
    response = client.post("/api/glossary/validate", json={"definition": rule, "tables": data["tables"]})
    assert response.status_code == 422
    assert client.post("/api/ask", json=data).status_code == 422
    assert sent == []


def test_duplicate_glossary_entries_are_rejected(conversation):
    data, sent = conversation
    data["glossary"] = [dict(term="top", meaning="spend"), dict(term="TOP", meaning="visits")]
    assert client.post("/api/ask", json=data).status_code == 422
    assert sent == []
