"""First clarification example, limited to the sample shop."""

from typing import Literal

from pydantic import BaseModel


class Ranking(BaseModel):
    metric: Literal["value", "orders"] | None = None
    period: Literal["all", "month", "year"] | None = None


metrics = {
    "value": ("Total order value", "SUM(o.total_amount)"),
    "orders": ("Number of orders", "COUNT(o.id)"),
}
periods = {
    "all": ("All time", ""),
    "month": ("Last 30 days", "WHERE o.ordered_at >= now() - INTERVAL '30 days' AND o.ordered_at <= now()"),
    "year": ("Current year", "WHERE o.ordered_at >= date_trunc('year', now()) AND o.ordered_at <= now()"),
}


def question(key, title, choices, default):
    return {
        "id": key, "title": title, "default_option_id": default,
        "options": [{"id": key, "label": value[0]} for key, value in choices.items()],
    }


def rank_customers(request: Ranking):
    questions = []
    if not request.metric:
        questions.append(question("metric", "Rank by", metrics, "value"))
    if not request.period:
        questions.append(question("period", "Time period", periods, "all"))
    if questions:
        return {"status": "clarification_needed", "questions": questions, "sql": None}

    # Both fragments come from fixed lists, never from raw user text.
    label, aggregate = metrics[request.metric]
    period, condition = periods[request.period]
    sql = f"""SELECT c.id, c.name, {aggregate} AS score
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.id
{condition}
GROUP BY c.id, c.name
ORDER BY score DESC, c.id
LIMIT 5;"""
    return {"status": "success", "sql": sql.replace("\n\n", "\n"),
            "assumptions_used": [label, period]}
