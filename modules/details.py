from html import escape
from typing import TypedDict

TYPE = "details"


class Value(TypedDict):
    summary: str
    markdown: str


def render(value: Value) -> str:
    if not isinstance(value, dict) or set(value) != {"summary", "markdown"} or not all(
        isinstance(field, str) and field.strip() for field in value.values()
    ):
        raise ValueError("Expected non-empty summary and markdown strings.")
    summary = escape(value["summary"])
    body = value["markdown"].strip("\r\n")
    return f"<details><summary>{summary}</summary>\n\n{body}\n\n</details>"
