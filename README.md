# QueryWise

What does “top customer” mean? The person who spent the most, or the one who placed the most orders?

I'm building a PostgreSQL assistant that can ask that question before writing a query. The first step is reading the tables available to it.

## Run the tests

From the project root, with Python 3.14 and an activated virtual environment:

    python -m pip install -r backend/requirements.txt
    python -m pytest

The example in samples/shop.sql contains two tables and no customer data.

## Try the schema explorer

Use Node 24 and Python 3.14. From the root of the checkout in PowerShell:

    python -m venv .venv
    .venv/Scripts/python -m pip install -r backend/requirements.txt
    npm.cmd --prefix frontend ci
    npm.cmd --prefix frontend run build
    .venv/Scripts/python -m uvicorn backend.main:app

Open http://127.0.0.1:8000. For frontend development, run npm run dev in frontend with the API on port 8000.

- Try the example shop or upload a UTF-8 PostgreSQL file (CREATE TABLE only, 5 MB, 50 tables). The parser displays definitions without running the file. It does not check every PostgreSQL constraint.
- To inspect a development database, enter a dedicated read-only account and a schema name. Remote hosts need a trusted TLS certificate. The backend reads metadata and closes the connection. It does not fetch rows or save the password.
- Run this locally on loopback only. There is no user authentication. No Gemini key is needed for schema inspection.

## Try the ranking example

Click **Try the clarification demo** under the sample shop. Choose how to rank customers and a time period in either order. The API only returns a SQL preview after both choices. Try changing the metric and compare SUM with COUNT.

The offline example uses fixed choices. It does not call any external service.

## Optional Gemini setup

Expose GOOGLE_API_KEY to the backend process before starting it. Alternatively, copy .env.example to .env in the project root and fill in one key. Environment variables take priority over .env. Within each source, GOOGLE_API_KEY takes priority over GEMINI_API_KEY. The default model is gemini-3.1-flash-lite. Use a free-tier project and keep the key out of Git.

Try asking “Who are the top 5 customers this year?” using Send to Gemini. The model should pick up the time period and leave the ranking metric open. The server builds the preview locally from allowed choices. It does not execute the query.

Only top-five customer rankings on the sample shop are supported. The question and fixed sample schema are sent to Google. Use synthetic questions only. Tests use fake provider responses so they run without an API key.
