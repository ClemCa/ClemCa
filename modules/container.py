from collections.abc import Callable
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from .shared import ASSETS, THEMES

TYPE = "container"


class Value(TypedDict):
    align: NotRequired[Literal["left", "center", "right"]]
    style: NotRequired[Literal["plain", "divider", "panel", "quote"]]
    modules: list[dict]


def render(value: Value, render_children: Callable[[list[dict]], str]) -> str:
    if not isinstance(value, dict) or set(value) - {"align", "style", "modules"} or not isinstance(value.get("modules"), list):
        raise ValueError("Expected modules with optional align and style settings.")
    align = value.get("align", "left")
    if align not in ("left", "center", "right"):
        raise ValueError("Expected left, center or right alignment.")
    style = value.get("style", "plain")
    if style not in ("plain", "divider", "panel", "quote"):
        raise ValueError("Expected plain, divider, panel or quote style.")
    body = render_children(value["modules"])
    if not body:
        return ""
    if style == "panel":
        body = f'<table><tr><td align="{align}">\n\n{body}\n\n</td></tr></table>'
    elif style == "quote":
        body = f"<blockquote>\n\n{body}\n\n</blockquote>"
    elif style == "divider":
        body += (
            f'\n\n<picture><source media="(prefers-color-scheme: dark)" srcset="{ASSETS}/divider-dark.svg">'
            f'<img src="{ASSETS}/divider-light.svg" alt=""></picture>'
        )
    return f'<div align="{align}">\n\n{body}\n\n</div>'


def generate_assets(groups: list[Value], worktree: Path) -> None:
    divider = any(group.get("style") == "divider" for group in groups)
    for theme, (_, _, _, _, pink, _) in THEMES.items():
        path = worktree / f"divider-{theme}.svg"
        if not divider:
            path.unlink(missing_ok=True)
            continue
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="764" height="4" viewBox="0 0 764 4">
  <defs>
    <linearGradient id="fade" gradientUnits="userSpaceOnUse" x2="764">
      <stop stop-color="{pink}" stop-opacity="0"/>
      <stop offset=".5" stop-color="{pink}" stop-opacity=".65"/>
      <stop offset="1" stop-color="{pink}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <path d="M0 2.5H764" stroke="url(#fade)"/>
  <rect x="362" y="1" width="40" height="3" rx="1.5" fill="{pink}"/>
</svg>
"""
        path.write_text(svg, encoding="utf-8", newline="\n")
