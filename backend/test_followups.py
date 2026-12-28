"""Regression cases from the shop benchmark. No external calls."""

import json

import pytest
from fastapi.testclient import TestClient

from backend import gemini
from backend.assistant import Plan
from backend.main import app

client = TestClient(app)
ranked = """
SELECT customer_id, SUM(total_amount) AS spend FROM orders
WHERE EXTRACT(YEAR FROM ordered_at) = EXTRACT(YEAR FROM CURRENT_DATE)
GROUP BY customer_id ORDER BY spend DESC LIMIT 8
"""
year = {
    "text": "Rank customers by spend for the current year",
    "sql": ranked,
    "answers": [{"question": "Which period?", "answer": "This year"}],
}
unrelated = {"text": "Count orders last year", "sql": "SELECT COUNT(*) FROM orders"}


@pytest.fixture
def ask(monkeypatch):
    sent = []

    def generate(system, payload, output):
        sent.append(json.loads(payload))
        return Plan(status="success", confidence=1, questions=[], message="Ranked",
                    sql="SELECT customer_id, SUM(total_amount) FROM orders GROUP BY customer_id ORDER BY 2 DESC LIMIT 3")

    monkeypatch.setattr(gemini, "generate", generate)

    def submit(text, history, answers=None):
        response = client.post("/api/ask", json={
            "text": text, "tables": client.get("/api/sample").json(),
            "history": history, "answers": answers or [], "consent": True,
        })
        assert response.status_code == 200
        return response.json(), sent

    return submit


@pytest.mark.parametrize("text", [
    "Now show the top 3 instead",
    "Can you change that to the top 3?",
    "Could you please show only the first 3?",
    "Limit those results to 3.",
    "Top 3 please",
])
def test_limit_only_keeps_the_actual_filter(ask, text):
    result, sent = ask(text, [year])
    assert result["status"] == "success"
    assert "CURRENT_DATE" in result["sql"]
    assert "LIMIT 3" in result["sql"] and "LIMIT 8" not in result["sql"]
    assert not sent


@pytest.mark.parametrize("text", [
    "Show the top 3 customers by spend",
    "Now show the top 3 customers by spend",
    "Top 3 customers by total order value",
])
def test_new_ranking_does_not_borrow_a_period(ask, text):
    result, sent = ask(text, [unrelated])
    assert result["status"] == "clarification_needed"
    assert result["sql"] is None
    assert sent[0]["conversation"] == []


def test_history_stops_at_the_last_independent_question(ask):
    new = {"text": "Show all orders", "sql": "SELECT * FROM orders"}
    result, sent = ask("Group those by customer", [year, new])
    assert [t["text"] for t in sent[0]["conversation"]] == [new["text"]]


def test_changed_period_reaches_model(ask):
    _, sent = ask("Change that to the top 3 for last month", [year])
    assert sent[0]["conversation"][0]["text"] == year["text"]


def test_no_order_is_not_a_ranking(ask):
    result, sent = ask("Can you change that to the top 3?", [unrelated])
    assert not sent
    assert result["sql"] is None
    assert "grouped" in result["questions"][0]["title"]
