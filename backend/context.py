"""Keep the conversation attached to the current question."""

import re

from sqlglot import exp, parse_one


def normalize(text: str) -> str:
    text = " ".join(text.lower().split()).strip(" ?!.,")
    return re.sub(r"^(?:(?:can you|could you|would you|please|now|then)[ ,]+)+", "", text)


def requested_limit(text: str) -> int | None:
    """Only accept a whole request to resize the result, with no new criteria."""
    match = re.fullmatch(
        r"(?:only |just )?(?:(?:show|give|list|return)(?: me)? |"
        r"(?:change|make|set|reduce|increase|limit|restrict) "
        r"(?:(?:that|it|this|those|the)(?: results| rows| limit)? )?(?:to )?)?"
        r"(?:only |just )?(?:the )?(?P<rank>top |first )?(?P<size>[1-9]\d{0,5})"
        r"(?: rows| results)?(?: instead| only)?(?: please)?",
        normalize(text),
    )
    if not match:
        return None
    # A bare number or "show 3" could be an ID, rather than a row count.
    if not match["rank"] and not re.search(r"\b(limit|rows|results|restrict)\b", match[0]):
        return None
    return int(match["size"])


def is_follow_up(text: str) -> bool:
    if requested_limit(text):
        return True
    phrase = normalize(text)
    if re.search(r"\b(those|them|these|same|previous|instead|again|the above|this query)\b", phrase):
        return True
    if re.search(r"\b(change|make|filter|sort|group|break|split|limit|show|compare) (it|that|this)\b", phrase):
        return True
    # Modifier fragments depend on an earlier result. "Now show the top 3
    # customers by spend" is a complete question even with a "now" prefix.
    return bool(re.match(
        r"^(and |also |(?:only|just) (?!show |list |give |top |bottom )|instead |"
        r"filter |group by |sort by |order by |"
        r"break down by |exclude |include |add |remove |compare with |"
        r"(?:what about |how about |for |in )?(?:last|this|current|past|all time|20\d\d)\b)",
        phrase,
    ))


def active_history(text, history):
    """Walk back to the start of the latest chain, never through another topic."""
    if not history or not is_follow_up(text):
        return []
    start = len(history) - 1
    while start > 0 and is_follow_up(history[start].text):
        start -= 1
    return history[start:]


def single_total(sql: str) -> bool:
    """An aggregate without groups has no individual entries to rank."""
    tree = parse_one(sql, read="postgres")
    return (isinstance(tree, exp.Select) and not tree.args.get("group")
            and not tree.find(exp.Window)
            and any(column.find(exp.AggFunc) for column in tree.expressions))


def resize_query(sql: str, limit: int) -> str | None:
    tree = parse_one(sql, read="postgres")
    # Never invent an ordering, discard a page offset or change FETCH WITH TIES.
    if not tree.args.get("order") or tree.args.get("offset"):
        return None
    old_limit = tree.args.get("limit")
    if old_limit and not isinstance(old_limit, exp.Limit):
        return None
    return tree.limit(limit).sql(dialect="postgres")
