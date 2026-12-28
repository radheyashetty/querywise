"""Share only the structure needed to interpret a question."""

import re

from pydantic import BaseModel, Field


class Column(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    type: str = Field(min_length=1, max_length=256)
    constraints: list[str] = []


class Table(BaseModel):
    name: str = Field(min_length=1, max_length=512)
    columns: list[Column] = Field(min_length=1, max_length=1600)
    constraints: list[str] = []


def keys(constraints: list[str]) -> list[str]:
    result = []
    for rule in constraints:
        # Omit names, CHECK expressions and DEFAULT values, which can include data.
        rule = re.sub(r'^CONSTRAINT\s+(?:"(?:[^"]|"")*"|\S+)\s+', '', rule, flags=re.I)
        if re.match(r"^(PRIMARY KEY|FOREIGN KEY|REFERENCES|UNIQUE|NOT NULL)\b", rule, re.I):
            result.append(rule)
    return result


def describe(tables: list[Table]) -> list[dict]:
    return [
        {
            "table": table.name,
            "columns": {col.name: [col.type, *keys(col.constraints)] for col in table.columns},
            "keys": keys(table.constraints),
        }
        for table in tables
    ]
