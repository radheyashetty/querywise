from pathlib import Path

import pytest

from backend.schema_reader import read_schema


def test_shop():
    sample = Path(__file__).parents[1] / "samples/shop.sql"
    customers, orders = read_schema(sample.read_text())
    assert customers["name"] == "customers"
    assert "PRIMARY KEY" in customers["columns"][0]["constraints"]
    assert "REFERENCES customers (id)" in orders["columns"][1]["constraints"]


@pytest.mark.parametrize("sql", [
    "",
    "SELECT 1",
    "CREATE TABLE t(id int); INSERT INTO t VALUES (1)",
    "CREATE TABLE t(id int, ID text)",
    "CREATE TABLE t(id int); CREATE TABLE T(id text)",
    "CREATE TABLE x AS SELECT 1",
])
def test_reject_unsupported_input(sql):
    with pytest.raises(ValueError):
        read_schema(sql)
