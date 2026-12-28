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


def wants_overview(text: str) -> bool:
    """Recognize questions about the structure, without intercepting row queries."""
    text = " ".join(text.lower().split()).strip(" ?!.,")
    text = re.sub(r"^(?:(?:can you|could you|please|would you) )+", "", text)
    source = r"(?:(?:my|the|this|that|uploaded|current) )*(?:sql |mysql )?(?:file|database|schema|dump|db)"
    return bool(re.fullmatch(
        rf"(?:explain|describe|summarize|summarise|tell me about|give me an overview of) {source}"
        rf"|what (?:does {source} (?:have|contain|include)|(?:is|are) in {source})"
        rf"|what's in {source}|(?:list|show)(?: me)? (?:all |the )?tables(?: in {source})?"
        rf"|(?:what|which|how many) tables (?:are (?:there )?in {source}|does {source} have)"
        rf"|(?:explain|describe) (?:these|the) tables|schema overview", text,
    ))


def schema_overview(tables: list[Table]) -> dict:
    count = sum(len(t.columns) for t in tables)
    links = []
    details = []
    for table in tables:
        rules = [*table.constraints, *(r for c in table.columns for r in c.constraints)]
        targets = []
        for rule in rules:
            ref = re.search(r'\bREFERENCES\s+([^\s(]+)', rule, re.I)
            if ref:
                targets.append(ref[1])
                links.append((table.name, ref[1]))
        names = [c.name for c in table.columns]
        fields = ", ".join(names[:4])
        if len(names) > 4:
            fields += f" and {len(names) - 4} more"
        detail = f"{table.name} ({len(names)} fields): {fields}."
        if targets:
            detail += " Links to " + ", ".join(dict.fromkeys(targets)) + "."
        details.append(detail)

    def number(n, noun):
        return f"{n} {noun}" + ("" if n == 1 else "s")

    summary = (f"This schema contains {number(len(tables), 'table')}, {number(count, 'column')} "
               f"and {number(len(links), 'foreign key relationship')}.")
    if links:
        summary += " Foreign keys show how records in different tables connect."
    return {"status": "schema_overview", "message": summary + "\n\n" + "\n".join(details),
            "sql": None, "questions": [], "definitions_used": [], "assumptions_used": []}
