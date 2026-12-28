"""Static checks for query previews. Nothing in this module executes SQL."""

from sqlglot import exp, parse, parse_one
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlglot.optimizer.qualify import qualify
from sqlglot.optimizer.scope import traverse_scope
from sqlglot.schema import MappingSchema

from .catalog import Table


def table_id(table: exp.Table) -> tuple[str, ...]:
    return tuple(part.name for part in table.parts)


def check_query(sql: str, tables: list[Table]) -> str:
    statements = parse(sql, read="postgres")
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.SetOperation)):
        raise ValueError("Expected a single SELECT.")
    tree = normalize_identifiers(statements[0], dialect="postgres")
    blocked = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock, exp.Anonymous,
               exp.UDTF, exp.Parameter, exp.Placeholder)
    if tree.find(*blocked) or any(cte.args.get("recursive") for cte in tree.find_all(exp.With)):
        raise ValueError("Unsupported statement or function.")

    catalog = {}
    for table in tables:
        name = parse_one(table.name, read="postgres", into=exp.Table)
        catalog[table_id(name)] = {c.name: "UNKNOWN" for c in table.columns}

    # Flatten names on a copy so mixed qualified and unqualified tables work.
    # Preserve original aliases for column resolution and leave the preview intact.
    copy = tree.copy()
    mapping = {}
    for scope in traverse_scope(copy):
        for _, source in scope.selected_sources.values():
            if not isinstance(source, exp.Table):
                continue
            key = table_id(source)
            if key not in catalog or not isinstance(source.this, exp.Identifier):
                raise ValueError("Unknown table.")
            alias = source.args.get("alias") or exp.TableAlias(this=source.this.copy())
            internal = f"__qw_{len(mapping)}"
            mapping[internal] = catalog[key]
            source.replace(exp.Table(this=exp.to_identifier(internal), alias=alias))
    if not mapping:
        raise ValueError("No imported table referenced.")
    for col in copy.find_all(exp.Column):
        if col.db:
            if (col.db, col.table) not in catalog or col.catalog:
                raise ValueError("Unknown schema.")
            col.set("db", None)
    qualify(copy, dialect="postgres", schema=MappingSchema(mapping, normalize=False),
            validate_qualify_columns=True, max_nodes=6000)
    return tree.sql(dialect="postgres", pretty=True, comments=False) + ";"


def check_expression(expression: str, tables: list[Table]):
    """Check a suggested metric or filter without accepting a whole query."""
    parts = parse("SELECT " + expression, read="postgres")
    if len(parts) != 1 or not isinstance(parts[0], exp.Select):
        raise ValueError("Expected one expression.")
    query = parts[0]
    if len(query.expressions) != 1 or any(v for k, v in query.args.items() if k != "expressions"):
        raise ValueError("Expected a standalone expression.")
    if query.expressions[0].find(exp.Query):
        raise ValueError("Subqueries cannot be used as options.")
    sources = ", ".join(table.name for table in tables)
    check_query(f"{query.sql(dialect='postgres', comments=False)} FROM {sources}", tables)
    return query.expressions[0]


def option_label(expression: exp.Expression, fallback: str) -> str:
    """Keep counts and rolling windows literal when the business meaning is unknown."""
    if isinstance(expression, exp.Count):
        target = expression.this
        if isinstance(target, exp.Star):
            return "Number of rows"
        if isinstance(target, exp.Column):
            return f"Rows with a non-null {target.name}"
        if isinstance(target, exp.Distinct) and len(target.expressions) == 1:
            column = target.expressions[0]
            if isinstance(column, exp.Column):
                return f"Distinct {column.name} values"
    if isinstance(expression, (exp.GTE, exp.GT)) and isinstance(expression.this, exp.Column):
        cutoff = expression.expression
        if isinstance(cutoff, exp.Sub) and isinstance(cutoff.this, (exp.CurrentDate, exp.CurrentTimestamp)):
            interval = cutoff.expression
            if isinstance(interval, exp.Interval) and interval.this.name.isdigit():
                count = interval.this.name
                unit = interval.text("unit").lower().rstrip("s")
                if unit:
                    suffix = "" if count == "1" else "s"
                    return f"Last {count} {unit}{suffix} by {expression.this.name}"
    return fallback
