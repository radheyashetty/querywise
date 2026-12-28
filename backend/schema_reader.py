"""Read table definitions without running any uploaded SQL."""

import re

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers


def is_mysql_dump(sql: str) -> bool:
    return bool(re.search(
        r"(?im)^\s*(?:--\s*MySQL dump|USE\s+[`\w]+\s*;|"
        r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`|\)\s*ENGINE\s*=)",
        sql,
    ))


def mysql_definitions(sql: str):
    # The tokenizer keeps semicolons in strings and comments inside their tokens.
    # Skip INSERT payloads without building syntax trees for thousands of rows.
    first = None
    for token in sqlglot.tokenize(sql, read="mysql"):
        if token.token_type.name != "SEMICOLON":
            if first is None:
                first = token
            continue
        if first:
            yield from mysql_statement(first, sql[first.start:token.start])
            first = None
    if first:
        yield from mysql_statement(first, sql[first.start:])


def mysql_statement(first, text):
    if first.text.upper() in {"USE", "DROP", "INSERT", "SET", "LOCK", "UNLOCK"}:
        return
    statement = sqlglot.parse_one(text, read="mysql")
    if isinstance(statement, exp.Create) and statement.kind == "DATABASE":
        return
    # Preserve MySQL's mixed-case names in PostgreSQL previews.
    for ident in statement.find_all(exp.Identifier):
        if ident.name != ident.name.lower():
            ident.set("quoted", True)
    for dtype in list(statement.find_all(exp.DataType)):
        if dtype.this.name.endswith("BLOB"):
            dtype.replace(exp.DataType.build("BYTEA", dialect="postgres"))
        elif dtype.this.name in {"INT", "SMALLINT", "BIGINT", "TINYINT"}:
            dtype.set("expressions", [])
    yield statement


def read_schema(sql: str) -> list[dict]:
    tables = {}
    statements = mysql_definitions(sql) if is_mysql_dump(sql) else sqlglot.parse(sql, read="postgres")
    for statement in statements:
        if statement is None:
            continue
        if isinstance(statement, exp.Alter) and statement.kind == "TABLE":
            alter = normalize_identifiers(statement, dialect="postgres")
            name = alter.this.sql(dialect="postgres", comments=False)
            actions = alter.args.get("actions") or []
            if name not in tables or not actions or not all(
                isinstance(action, exp.AddConstraint) for action in actions
            ):
                raise ValueError("Only ADD CONSTRAINT on an imported table is supported.")
            for action in actions:
                tables[name]["constraints"].extend(
                    rule.sql(dialect="postgres", comments=False) for rule in action.expressions
                )
            continue

        if not (
            isinstance(statement, exp.Create)
            and statement.kind == "TABLE"
            and isinstance(statement.this, exp.Schema)
            and not statement.expression
        ):
            raise ValueError("Use CREATE TABLE and ALTER TABLE ADD CONSTRAINT only, without data.")

        definition = normalize_identifiers(statement.this, dialect="postgres")
        name = definition.this.sql(dialect="postgres", comments=False)
        if name in tables:
            raise ValueError(f"Duplicate table: {name}")
        if len(tables) >= 50:
            raise ValueError("Choose at most 50 tables.")

        columns = {}
        constraints = []
        for item in definition.expressions:
            if isinstance(item, exp.ColumnDef):
                if not item.kind or item.name in columns:
                    raise ValueError(f"Check the columns in {name}.")
                columns[item.name] = {
                    "name": item.name,
                    "type": item.kind.sql(dialect="postgres", comments=False),
                    "constraints": [c.sql(dialect="postgres", comments=False)
                                    for c in item.constraints],
                }
            else:
                constraints.append(item.sql(dialect="postgres", comments=False))
        if not columns:
            raise ValueError(f"No columns found in {name}.")
        tables[name] = {"name": name, "columns": list(columns.values()),
                        "constraints": constraints}
    if not tables:
        raise ValueError("No tables found. Try the sample shop schema.")
    return list(tables.values())
