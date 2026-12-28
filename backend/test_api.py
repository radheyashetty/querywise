from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_sample():
    assert len(client.get("/api/sample").json()) == 2


def test_upload():
    file = ("school.sql", b"CREATE TABLE courses (title text)")
    result = client.post("/api/upload", files={"file": file})
    assert result.json()[0]["name"] == "courses"


def test_mixed_file():
    file = ("mixed.sql", b"CREATE TABLE courses (id int); SELECT 1")
    assert client.post("/api/upload", files={"file": file}).status_code == 400


def test_invalid_connection():
    result = client.post("/api/connect", json={"port": -1, "password": "sample-secret"})
    assert result.status_code == 422
    assert "sample-secret" not in result.text


def test_ranking_requires_both_answers():
    path = "/api/sample/ranking"
    assert client.post(path, json={}).json()["sql"] is None
    partial = client.post(path, json={"metric": "orders"}).json()
    assert partial["sql"] is None
    assert [q["id"] for q in partial["questions"]] == ["period"]
    result = client.post(path, json={"metric": "orders", "period": "month"}).json()
    assert "COUNT(o.id)" in result["sql"]
    assert "30 days" in result["sql"]
    assert client.post(path, json={"metric": "profit"}).status_code == 422
