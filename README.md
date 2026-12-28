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

- **SQL file** — Upload UTF-8 PostgreSQL CREATE TABLE definitions, optionally followed by ALTER TABLE ADD CONSTRAINT. Limit files to 5 MB and 50 tables. The importer also recognizes common MySQL dumps with USE, backtick-quoted CREATE TABLE or ENGINE markers. It skips setup, DROP TABLE and INSERT statements in those dumps. This is a schema preview, not a full migration. Queries still target PostgreSQL. Uploaded SQL is parsed locally and never executed.
- **PostgreSQL** — Use a dedicated read-only account and choose a schema with up to 50 readable tables. Remote hosts require a trusted TLS certificate. The backend reads metadata, closes the connection and keeps no database password. Reconnect to refresh the snapshot.
- **Sample shop** — Try “Who are the top five customers this year?” or expand the offline example.

## Explain a file locally

Choose **Explain schema** or ask "explain this file" to list tables, columns and links. This overview requires no Gemini key and does not inspect the values in inserted rows.

## Ask and refine

Ask Gemini sends the question, confirmed choices, matching definitions, up to six previous turns including SQL, table and column names, types and key information to Google. Use only non-sensitive schemas and questions. The app does not send database rows, credentials or the raw file. The combined model input is limited to 100,000 characters.

Review the suggested expressions or type custom answers, then choose **Confirm and send**. Suggestions are never accepted automatically. Editing a draft clears unsubmitted choices. Changing sources starts a new chat.

The backend checks candidate expressions and SQL with SQLGlot. It rejects unknown tables, unresolved columns, multiple statements and unsupported operations. These are static checks. They cannot establish business meaning, guarantee correct joins or replace PostgreSQL type checking. Generated SQL is a preview only. The application does not execute it or return database rows.

## Try a follow-up

1. Open **Business glossary** on the example shop and choose **Add term**.
2. Define **VIP customer** as a customer whose total lifetime order value exceeds 5000. The optional SQL expression is `SUM(orders.total_amount) > 5000`.
3. Save it and ask "List VIP customers with names and total spend, highest spend first."
4. Ask "Now show just the top 3." Compare the previews. The threshold should remain and the query should add `LIMIT 3`.
5. Try "For this query only, use a threshold of 8000." A one-off override leaves the saved definition unchanged.

After answering a clarification, choose **Save as term** to reuse your choice. Use the saved phrase in future questions. Matching ignores case, accepts underscores as spaces and handles a trailing plural s. Synonyms may need clarification.

## What gets remembered

- Conversation history stays in the open page. QueryWise sends up to six related turns to Gemini for follow-ups. A new standalone question starts with no earlier turns. A simple request like "Change that to the top 3" updates the outer limit locally when the previous query has an ordering and no offset. Click an earlier question to see its SQL. Check every preview because a model can misinterpret a follow-up.
- **This chat only** terms clear along with the conversation on New chat, reload or source change. Editing a definition does not erase old messages. Start a new chat to discard previous context.
- **This source in this browser** stores definitions in local storage for this browser profile and site address. Use only non-sensitive terms on trusted devices. Uploads are grouped by filename. Use distinct names for unrelated files, especially with identical schemas. Connections are grouped by host, port, database, schema and user.
- When the imported structure changes, review and re-save paused definitions. Optional SQL expressions are checked against the active schema. Plain-English meanings are interpreted by the model.

## Test

    .venv/Scripts/python -m pytest -q
    npm.cmd --prefix frontend run build

The default tests mock Gemini. Run `python -m pytest backend/live_memory.py -s` separately to check topic changes and overrides using the configured Gemini key and synthetic shop data. This uses API quota. To try the two paths manually, upload the courses sample, then connect to a development database containing the same tables. Try a clear request such as “Show the average score per course ID over all time” and compare it with “Which courses are best?” Switch sources and check that earlier answers disappear.
