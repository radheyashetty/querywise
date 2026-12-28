"""Match whole business terms, including simple English plurals."""

import re

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlglot.errors import SqlglotError

from .catalog import Table
from .validation import check_expression


class Definition(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    term: str = Field(min_length=1, max_length=80)
    meaning: str = Field(min_length=1, max_length=1000)
    expression: str = Field(default="", max_length=500)


class DefinitionRequest(BaseModel):
    tables: list[Table] = Field(min_length=1, max_length=50)
    definition: Definition


def validate_definition(request: DefinitionRequest):
    rule = request.definition
    if rule.expression:
        try:
            check_expression(rule.expression, request.tables)
        except (ValueError, SqlglotError, RecursionError):
            raise HTTPException(422, "Check the SQL expression against the current table and column names.")
    return rule


def words(text: str) -> str:
    return " ".join(text.casefold().replace("_", " ").split())


def relevant_rules(text: str, rules: list[Definition], tables: list[Table]):
    matches = {}
    for rule in rules:
        name = words(rule.term)
        if not name or not re.search(r"(?<!\w)" + re.escape(name) + r"s?(?!\w)", words(text)):
            continue
        if name in matches:
            raise HTTPException(422, "Keep only one definition per term.")
        matches[name] = validate_definition(DefinitionRequest(tables=tables, definition=rule))
    return list(matches.values())
