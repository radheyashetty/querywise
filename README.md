# QueryWise

Ask a question about a PostgreSQL schema, clarify what you mean and review the SQL before running it.

For example, upload [courses.sql](samples/courses.sql) and ask **Which are the top 3 courses?** You might mean the highest average grade or the most students with recorded grades. Pick a metric, specify a time window and review the resulting query. You can type a definition if the suggestions don't fit.

## Run locally

Use Python 3.14 and Node 24. In PowerShell, start in the project root.

    python -m venv .venv
    .venv/Scripts/python -m pip install -r backend/requirements.txt
    npm.cmd --prefix frontend ci
    npm.cmd --prefix frontend run build
    .venv/Scripts/python -m uvicorn backend.main:app

Open http://127.0.0.1:8000. Keep the server on loopback. There is no user authentication. For frontend development, run npm run dev in frontend while the API is on port 8000.

The schema explorer and the shop's offline ranking example work without an API key. To ask your own questions, set GOOGLE_API_KEY for the backend or copy .env.example to .env and fill in the key. GEMINI_API_KEY also works. Process variables take priority over the file. Within each source GOOGLE_API_KEY wins. The default model is gemini-3.1-flash-lite.

## Choose a source

- **SQL file** — Upload UTF-8 PostgreSQL CREATE TABLE definitions, optionally followed by ALTER TABLE ADD CONSTRAINT. Limit files to 5 MB and 50 tables. Omit data, permissions and unrelated dump commands. Uploaded SQL is parsed locally and never executed.
- **PostgreSQL** — Use a dedicated read-only account and choose a schema with up to 50 readable tables. Remote hosts require a trusted TLS certificate. The backend reads metadata, closes the connection and keeps no database password. Reconnect to refresh the snapshot.
- **Sample shop** — Try “Who are the top five customers this year?” or expand the offline example.

## Ask and refine

Ask Gemini sends the question, previous clarifications for that question, table and column names, types and key information to Google. Use only non-sensitive schemas and questions. The app does not send database rows, credentials or the raw file. The combined model input is limited to 100,000 characters.

Review the suggested expressions or type custom answers, then choose **Confirm and send**. Suggestions are never accepted automatically. Editing the question or changing sources clears the choices.

The backend checks candidate expressions and SQL with SQLGlot. It rejects unknown tables, unresolved columns, multiple statements and unsupported operations. These are static checks. They cannot establish business meaning, guarantee correct joins or replace PostgreSQL type checking. Generated SQL is a preview only. The application does not execute it or return database rows.

## Test

    .venv/Scripts/python -m pytest -q
    npm.cmd --prefix frontend run build

Tests mock Gemini. To try the two paths manually, upload the courses sample, then connect to a development database containing the same tables. Try a clear request such as “Show the average score per course ID over all time” and compare it with “Which courses are best?” Switch sources and check that earlier answers disappear.
