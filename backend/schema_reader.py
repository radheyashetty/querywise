"""Read table definitions without running any uploaded SQL."""

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers


def read_schema(sql: str) -> list[dict]:
    tables = {}
    for statement in sqlglot.parse(sql, read="postgres"):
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
