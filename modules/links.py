from hashlib import sha256
from html import escape
from pathlib import Path
from typing import Literal, NotRequired, TypedDict
from unicodedata import east_asian_width

from .shared import ASSETS, THEMES

TYPE = "links"


class Links(TypedDict):
    style: NotRequired[Literal["text", "button"]]
    items: dict[str, str]


Value = Links | dict[str, str]


def options(value: Value) -> tuple[str, dict[str, str]]:
    if not isinstance(value, dict):
        raise ValueError("Expected a table of links.")
    if isinstance(value.get("items"), dict):
        style = value.get("style", "text")
        if set(value) - {"items", "style"} or style not in ("text", "button"):
            raise ValueError('Expected items and an optional style of "text" or "button".')
        value = value["items"]
    else:
        style = "text"
    if not all(label.strip() and isinstance(url, str) and url.startswith(("https://", "http://"))
               for label, url in value.items()):
        raise ValueError("Expected labels mapped to HTTP or HTTPS URLs.")
    return style, value


def button_id(label: str) -> str:
    return sha256(label.encode()).hexdigest()[:16]


def render(value: Value) -> str:
    style, items = options(value)
    if style == "text":
        return " · ".join(f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in items.items())
    buttons = []
    for label, url in items.items():
        src = f"{ASSETS}/buttons/{button_id(label)}"
        buttons.append(
            f'<a href="{escape(url)}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg">'
            f'<img src="{src}-light.svg" alt="{escape(label)}"></picture></a>'
        )
    return " ".join(buttons)


def button(label: str, theme: str) -> str:
    _, _, _, _, pink, tint = THEMES[theme]
    width = 54 + 8 * sum(2 if east_asian_width(c) in "WF" else 1 for c in label)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="36" viewBox="0 0 {width} 36">
  <title>{escape(label)}</title>
  <rect x=".5" y=".5" width="{width-1}" height="35" rx="8" fill="{tint}" stroke="{pink}" stroke-opacity=".55"/>
  <text x="{(width-20)/2}" y="23" text-anchor="middle" fill="{pink}" font-size="14"
        font-family="Segoe UI, Helvetica, Arial, sans-serif" font-weight="600">{escape(label)}</text>
  <path transform="translate({width-27} 13)" d="M0 10 10 0M1 0h9v9" fill="none" stroke="{pink}"
        stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def generate_assets(groups: list[Value], worktree: Path) -> None:
    folder = worktree / "buttons"
    generated = set()
    for group in groups:
        style, items = options(group)
        if style != "button":
            continue
        folder.mkdir(exist_ok=True)
        for label in items:
            for theme in THEMES:
                path = folder / f"{button_id(label)}-{theme}.svg"
                path.write_text(button(label, theme), encoding="utf-8", newline="\n")
                generated.add(path)
    for path in folder.glob("*-*.svg"):
        if path not in generated:
            path.unlink()
