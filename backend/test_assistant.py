import json

import pytest
from fastapi.testclient import TestClient

from backend import gemini
from backend.assistant import Plan
from backend.main import app

client = TestClient(app)


@pytest.fixture
def ask(monkeypatch):
    tables = client.post("/api/upload", files={
        "file": ("marks.sql", b"CREATE TABLE grades(score int, note text DEFAULT 'private')")
    }).json()

    def send(plan, answers=None, consent=True):
        def generate(system, text, output):
            assert "private" not in text
            assert "unrelated" not in text
            assert json.loads(text)["confirmed"] == (answers or [])
            return Plan.model_validate(plan)

        monkeypatch.setattr(gemini, "generate", generate)
        return client.post("/api/ask", json={
            "text": "Best grades?", "tables": tables, "answers": answers or [],
            "consent": consent, "password": "unrelated",
        })

    return send


preview = dict(status="success", confidence=1, message="Highest grade",
               questions=[], sql="SELECT MAX(score) FROM grades")


def test_consent_required(ask):
    assert ask({}, consent=False).status_code == 400


def test_follow_up(ask):
    result = ask(preview, [{"question": "Which metric?", "answer": "Highest score"}]).json()
    assert "MAX(score)" in result["sql"]
    assert result["assumptions_used"][0]["answer"] == "Highest score"


def test_no_guessing(ask):
    result = ask(dict(preview, confidence=0.89)).json()
    assert result["sql"] is None
    assert result["questions"][0]["default_option_id"] == "custom"


def test_hide_missing_fields_and_override_early_sql(ask):
    questions = [{"title": "Which metric?", "options": [
        {"label": "Fees", "expression": "SUM(grades.fees)"},
        {"label": "Highest", "expression": "MAX(grades.score)"},
        {"label": "Average", "expression": "AVG(grades.score)"},
    ]}]
    result = ask(dict(preview, questions=questions)).json()
    assert result["status"] == "clarification_needed" and result["sql"] is None
    question = result["questions"][0]
    assert [o["label"] for o in question["options"]] == ["Highest", "Average"]
    assert question["default_option_id"] == question["options"][0]["id"]


@pytest.mark.parametrize("status", ["unsupported_request", "insufficient_schema"])
def test_no_query_on_failure(ask, status):
    assert ask(dict(preview, status=status)).json()["sql"] is None


def test_hallucinated_field(ask):
    result = ask(dict(preview, sql="SELECT g.fee FROM grades g")).json()
    assert result["sql"] is None
    assert result["status"] == "validation_failed"


def test_event_ranking_requires_period(monkeypatch):
    monkeypatch.setattr(gemini, "generate", lambda *args: Plan(**preview))
    file = ("grades.sql", b"CREATE TABLE grades(score int, graded_at date)")
    tables = client.post("/api/upload", files={"file": file}).json()
    data = dict(text="Highest score?", tables=tables, consent=True)
    result = client.post("/api/ask", json=data).json()
    assert result["sql"] is None
    assert len(result["questions"][0]["options"]) == 3
    data["answers"] = [{"question": "Period?", "answer": "All time"}]
    assert client.post("/api/ask", json=data).json()["status"] == "success"
