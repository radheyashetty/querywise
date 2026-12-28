# QueryWise

What does “top customer” mean? The person who spent the most, or the one who placed the most orders?

I'm building a PostgreSQL assistant that can ask that question before writing a query. The first step is reading the tables available to it.

## Run the tests

From the project root, with Python 3.14 and an activated virtual environment:

    python -m pip install -r backend/requirements.txt
    python -m pytest

The example in samples/shop.sql contains two tables and no customer data.
