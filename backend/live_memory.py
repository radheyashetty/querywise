"""Optional live regression checks. Run with python -m pytest backend/live_memory.py -s.

Uses Gemini for synthetic shop questions. Kept out of normal test discovery.
"""

import time

import pytest
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
last_year = {
    "text": "Count all orders last year.",
    "sql": "SELECT COUNT(*) FROM orders WHERE EXTRACT(YEAR FROM ordered_at) = EXTRACT(YEAR FROM CURRENT_DATE) - 1",
}
ranked = {
    "text": "Rank customers by total spending this year, highest first.",
    "answers": [{"question": "Period?", "answer": "Current year"}],
    "sql": (
        "SELECT customer_id, SUM(total_amount) AS spend FROM orders "
        "WHERE EXTRACT(YEAR FROM ordered_at) = EXTRACT(YEAR FROM CURRENT_DATE) "
        "GROUP BY customer_id ORDER BY spend DESC"
    ),
}


def ask(text, history):
    start = time.monotonic()
    response = client.post("/api/ask", json={
        "tables": client.get("/api/sample").json(),
        "text": text, "history": history, "consent": True,
    })
    data = response.json()
    print(text, f"{time.monotonic() - start:.2f}s", data.get("status"), data.get("detail", ""))
    assert response.status_code == 200
    return data


@pytest.mark.parametrize("question", [
    "Show the top 3 customers by spend.",
    "Now show the top 3 customers by total order value.",
])
def test_unrelated_year_does_not_leak(question):
    data = ask(question, [last_year])
    assert data["status"] == "clarification_needed"
    assert data["sql"] is None
    titles = " ".join(q["title"] for q in data["questions"]).lower()
    assert any(word in titles for word in ("time", "date", "period", "window", "range")), titles


def test_follow_up_keeps_filter_while_adding_a_column():
    data = ask("Can you add customer names to that ranking, keeping the same time period?", [ranked])
    assert data["status"] == "success", data["questions"]
    sql = data["sql"].lower()
    assert all(word in sql for word in ("name", "ordered_at", "year", "sum", "order by")), sql


def test_explicit_override_wins():
    data = ask("Change that ranking to all time instead. Keep the same metric.", [ranked])
    assert data["status"] == "success", data["questions"]
    sql = data["sql"].lower()
    assert "ordered_at" not in sql and "sum" in sql and "order by" in sql, sql
