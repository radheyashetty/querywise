import pytest
from fastapi.testclient import TestClient

from backend import gemini
from backend.catalog import wants_overview
from backend.main import app

client = TestClient(app)

dump = b"""
CREATE DATABASE IF NOT EXISTS demo;
USE demo;
DROP TABLE IF EXISTS items;
CREATE TABLE items (itemId INT(11), photo MEDIUMBLOB, PRIMARY KEY (itemId));
CREATE TABLE sales (
  saleId INT, itemId INT, PRIMARY KEY (saleId, itemId),
  FOREIGN KEY (itemId) REFERENCES items (itemId)
);
INSERT INTO items VALUES (1, 'private; CREATE TABLE fake(id INT);');
"""


@pytest.mark.parametrize("text", [
    "explain this file", "what does this sql file have ?", "List all tables",
])
def test_explain_dump_locally(monkeypatch, text):
    monkeypatch.setattr(gemini, "generate", lambda *args: pytest.fail("unexpected Gemini request"))
    upload = client.post("/api/upload", files={"file": ("example.sql", dump)})
    assert upload.status_code == 200
    assert upload.headers["X-Schema-Source"] == "mysql"
    assert "private" not in upload.text and "fake" not in upload.text
    tables = upload.json()
    assert [t["name"] for t in tables] == ["items", "sales"]
    assert tables[0]["columns"][0]["name"] == "itemId"
    assert tables[0]["columns"][1]["type"] == "BYTEA"
    result = client.post("/api/ask", json=dict(tables=tables, text=text, consent=False)).json()
    assert result["status"] == "schema_overview"
    assert result["sql"] is None
    assert "2 tables, 4 columns and 1 foreign key relationship" in result["message"]
    assert "Links to items" in result["message"]


def test_overview_does_not_capture_normal_queries():
    assert not wants_overview("List all orders for this customer")
    assert not wants_overview("What does this customer owe?")
