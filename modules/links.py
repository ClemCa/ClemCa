import re
from hashlib import sha256
from html import escape
from pathlib import Path
from typing import Literal, NotRequired, TypedDict
from unicodedata import east_asian_width

from .shared import ASSETS, THEMES

TYPE = "links"


class Links(TypedDict):
    style: NotRequired[Literal["text", "button"]]
    button_width: NotRequired[int]
    gap: NotRequired[int]
    items: dict[str, str]


Value = Links | dict[str, str]


def options(value: Value) -> tuple[str, dict[str, str], int, int]:
    if not isinstance(value, dict):
        raise ValueError("Expected a table of links.")
    width = gap = 0
    if isinstance(value.get("items"), dict):
        style = value.get("style", "text")
        if set(value) - {"items", "style", "button_width", "gap"} or style not in ("text", "button"):
            raise ValueError('Expected items, optional button_width, gap and style "text" or "button".')
        if "button_width" in value:
            width = value["button_width"]
            if type(width) is not int or not 80 <= width <= 764:
                raise ValueError("button_width must be between 80 and 764 pixels.")
        gap = value.get("gap", 0)
        if type(gap) is not int or not 0 <= gap <= 64:
            raise ValueError("gap must be an integer from 0 to 64 pixels.")
        value = value["items"]
    else:
        style = "text"
    if not all(label.strip() and isinstance(url, str)
               and (url.startswith(("https://", "http://")) or re.fullmatch(r"mailto:[^\s@?]+@[^\s@?]+(?:\?\S*)?", url))
               for label, url in value.items()):
        raise ValueError("Expected labels mapped to HTTP, HTTPS or mailto links.")
    return style, value, width, gap


def button_id(label: str, width: int) -> str:
    key = sha256(label.encode()).hexdigest()[:16]
    return f"{key}-{width}" if width else key


def render(value: Value) -> str:
    style, items, width, gap = options(value)
    separator = f'<img width="{gap}" height="1" src="{ASSETS}/buttons/spacer.svg">' if gap else ""
    if style == "text":
        links = [f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in items.items()]
        return (separator or " · ").join(links)
    buttons = []
    for label, url in items.items():
        src = f"{ASSETS}/buttons/{button_id(label, width)}"
        buttons.append(
            f'<a href="{escape(url)}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg">'
            f'<img src="{src}-light.svg" alt="{escape(label)}"></picture></a>'
        )
    return (separator or " ").join(buttons)


def button(label: str, theme: str, width: int) -> str:
    _, _, _, _, pink, tint = THEMES[theme]
    width = max(width, 50 + 8 * sum(2 if east_asian_width(c) in "WF" else 1 for c in label))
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
    spaced = False
    for group in groups:
        style, items, width, gap = options(group)
        spaced = spaced or gap > 0
        if style != "button":
            continue
        folder.mkdir(exist_ok=True)
        for label in items:
            for theme in THEMES:
                path = folder / f"{button_id(label, width)}-{theme}.svg"
                path.write_text(button(label, theme, width), encoding="utf-8", newline="\n")
                generated.add(path)
    spacer = folder / "spacer.svg"
    if spaced:
        folder.mkdir(exist_ok=True)
        spacer.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>\n', encoding="utf-8", newline="\n")
        generated.add(spacer)
    for path in folder.glob("*-*.svg"):
        if path not in generated:
            path.unlink()
    if not spaced:
        spacer.unlink(missing_ok=True)
