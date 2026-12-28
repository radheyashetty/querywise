from pathlib import Path

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr
from sqlglot.errors import SqlglotError

from backend.assistant import AskRequest, answer_question
from backend.glossary import DefinitionRequest, validate_definition
from backend.gemini import Question, ask_shop
from backend.ranking import Ranking, rank_customers
from backend.schema_reader import is_mysql_dump, read_schema

app = FastAPI(title="QueryWise")
root = Path(__file__).parents[1]
max_bytes = 5_000_000


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    # Avoid reflecting a submitted password in validation errors.
    return JSONResponse({"detail": "Check the request fields, schema size and required values."}, 422)


@app.get("/api/sample")
def sample():
    return read_schema((root / "samples/shop.sql").read_text())


@app.post("/api/upload")
def upload(file: UploadFile, response: Response):
    if not (file.filename or "").lower().endswith(".sql"):
        raise HTTPException(400, "Choose a .sql file.")
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, "File exceeds 5 MB.")
    try:
        sql = data.decode("utf-8-sig")
        if is_mysql_dump(sql):
            response.headers["X-Schema-Source"] = "mysql"
        return read_schema(sql)
    except UnicodeError:
        raise HTTPException(400, "Save your SQL file as UTF-8 and upload it again.")
    except (SqlglotError, RecursionError):
        raise HTTPException(400, "Could not parse the SQL. Try exporting just the CREATE TABLE definitions.")
    except ValueError as error:
        raise HTTPException(400, str(error))


class Connection(BaseModel):
    host: str = Field(min_length=1, pattern=r"^[a-zA-Z0-9.:-]+$")
    port: int = Field(default=5432, ge=1, le=65535)
    database: str = Field(min_length=1)
    username: str = Field(min_length=1)
    password: SecretStr
    namespace: str = "public"


@app.post("/api/connect")
def inspect_database(settings: Connection):
    local = settings.host in {"127.0.0.1", "::1", "localhost"}
    try:
        with psycopg.connect(
            host=settings.host, port=settings.port, dbname=settings.database,
            user=settings.username, password=settings.password.get_secret_value(),
            sslmode="prefer" if local else "verify-full", connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=5000 -c search_path=pg_catalog",
        ) as db:
            return get_tables(db, settings.namespace)
    except psycopg.Error:
        raise HTTPException(400, "Check the connection, access permissions and SSL settings.")


def get_tables(db, namespace):
    rows = db.execute("""
        SELECT c.oid, quote_ident(n.nspname) || '.' || quote_ident(c.relname)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = %s AND c.relkind IN ('r', 'p')
          AND has_table_privilege(c.oid, 'SELECT')
        ORDER BY c.relname LIMIT 51
    """, (namespace,)).fetchall()
    if not rows:
        raise HTTPException(400, "No readable tables in this schema.")
    if len(rows) > 50:
        raise HTTPException(400, "Choose a schema with at most 50 tables.")

    tables = []
    for oid, name in rows:
        columns = db.execute("""
            SELECT attname, format_type(atttypid, atttypmod), attnotnull
            FROM pg_attribute
            WHERE attrelid = %s AND attnum > 0 AND NOT attisdropped
            ORDER BY attnum
        """, (oid,))
        constraints = db.execute("""
            SELECT pg_get_constraintdef(oid) FROM pg_constraint
            WHERE conrelid = %s AND contype IN ('p','f','u','c')
            ORDER BY conname
        """, (oid,))
        tables.append({
            "name": name,
            "columns": [{"name": col, "type": kind,
                         "constraints": ["NOT NULL"] if required else []}
                        for col, kind, required in columns],
            "constraints": [row[0] for row in constraints],
        })
    return tables


@app.post("/api/glossary/validate")
def validate_rule(request: DefinitionRequest):
    return validate_definition(request)


@app.post("/api/ask")
def query_schema(request: AskRequest):
    return answer_question(request)


@app.post("/api/sample/ask")
def ask(question: Question):
    return ask_shop(question)


@app.post("/api/sample/ranking")
def ranking(request: Ranking):
    return rank_customers(request)


build = root / "frontend/dist"
if build.exists():
    app.mount("/", StaticFiles(directory=build, html=True))


