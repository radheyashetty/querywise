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
