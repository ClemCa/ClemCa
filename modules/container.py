from collections.abc import Callable
from typing import Literal, NotRequired, TypedDict

TYPE = "container"


class Value(TypedDict):
    align: NotRequired[Literal["left", "center", "right"]]
    modules: list[dict]


def render(value: Value, render_children: Callable[[list[dict]], str]) -> str:
    if not isinstance(value, dict) or set(value) - {"align", "modules"} or not isinstance(value.get("modules"), list):
        raise ValueError("Expected a list of modules and an optional alignment.")
    align = value.get("align", "left")
    if align not in ("left", "center", "right"):
        raise ValueError("Expected left, center or right alignment.")
    body = render_children(value["modules"])
    return f'<div align="{align}">\n\n{body}\n\n</div>' if body else ""
