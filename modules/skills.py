"""Theme-aware badges with optional, locally bundled Devicon logos."""

import re
from hashlib import sha256
from html import escape
from pathlib import Path
from shutil import copyfile
from typing import TypedDict
from unicodedata import east_asian_width

from .shared import ASSETS, THEMES

TYPE = "skills"
ICONS = Path(__file__).with_name("devicon")
ALIASES = {
    "c#": "csharp", "c++": "cplusplus", ".net": "dotnetcore", "asp.net": "dotnetcore",
    "node.js": "nodejs", "next.js": "nextjs",
}
LABEL_COLORS = {"light": "#761443", "dark": "#ffd7ec"}


class Group(TypedDict):
    items: list[str]
    collapsed: bool


Value = dict[str, list[str] | Group]


def groups(value: Value):
    if not isinstance(value, dict):
        raise ValueError("Expected category names mapped to lists of skills.")
    for name, group in value.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Expected a non-empty category name.")
        collapsed = False
        if isinstance(group, dict):
            if set(group) != {"items", "collapsed"} or not isinstance(group["collapsed"], bool):
                raise ValueError(f"{name}: expected items and a boolean collapsed setting.")
            collapsed, group = group["collapsed"], group["items"]
        if not isinstance(group, list) or not all(isinstance(s, str) and s.strip() for s in group):
            raise ValueError(f"{name}: expected a list of non-empty labels.")
        if group:
            yield name, group, collapsed


def badge_id(label: str) -> str:
    return sha256(label.encode()).hexdigest()[:16]


def render(value: Value) -> str:
    sections = []
    for name, labels, collapsed in groups(value):
        badges = []
        for label in labels:
            src = f"{ASSETS}/skills/{badge_id(label)}"
            badges.append(
                f'<picture><source media="(prefers-color-scheme: dark)" srcset="{src}-dark.svg">'
                f'<img src="{src}-light.svg" alt="{escape(label)}"></picture>'
            )
        row = " ".join(badges)
        if collapsed:
            sections.append(f"<details><summary>{escape(name)}</summary>\n\n{row}\n\n</details>")
        else:
            sections.append(f"<strong>{escape(name)}</strong><br>{row}")
    return "\n\n".join(sections)


def icon(label: str, theme: str) -> str:
    key = label.lower().replace(" ", "")
    if key == "opencode":
        # Simple Icons (CC0), icons/opencode.svg. Use the badge ink for contrast.
        return (f'<svg x="10" y="7" width="18" height="18" viewBox="0 0 24 24" fill="{LABEL_COLORS[theme]}">'
                '<path d="M22 24H2V0h20zM17 4.8H7v14.4h10z"/></svg>')
    slug = ALIASES.get(key, key)
    if not re.fullmatch("[a-z0-9]+", slug):
        return ""
    path = ICONS / f"{slug}-original.svg"
    if not path.is_file():
        return ""
    # Give dark marks and the cut-out lettering in .NET a light backdrop.
    backing = ""
    if slug == "dotnetcore":
        backing = '<circle cx="19" cy="16" r="9" fill="#fff"/>'
    elif theme == "dark" and slug in {"unity", "express"}:
        backing = '<rect x="8" y="5" width="22" height="22" rx="5" fill="#fff"/>'
    svg = path.read_text(encoding="utf-8").strip()
    return backing + svg.replace("<svg ", '<svg x="10" y="7" width="18" height="18" ', 1)


def badge(label: str, theme: str) -> str:
    _, _, _, _, pink, tint = THEMES[theme]
    logo = icon(label, theme)
    inset = 25 if logo else 0
    # Approximate the advance of 14px semibold text without requiring system fonts.
    width = 22 + inset + sum(
        14 if east_asian_width(c) in "WF" else 12 if c in "MWmw" else 4 if c in " .ilI'" else 9 if c.isupper() else 8
        for c in label
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="36" viewBox="0 0 {width} 36">
  <title>{escape(label)}</title>
  <rect x=".5" y=".5" width="{width-1}" height="31" rx="8" fill="{tint}" stroke="{pink}" stroke-opacity=".5"/>
  {logo}
  <text x="{(width+inset)/2}" y="21" text-anchor="middle" fill="{LABEL_COLORS[theme]}" font-size="14"
        font-family="Segoe UI, Helvetica, Arial, sans-serif" font-weight="600">{escape(label)}</text>
</svg>
"""


def generate_assets(values: list[Value], worktree: Path) -> None:
    folder = worktree / "skills"
    labels = {label for value in values for _, items, _ in groups(value) for label in items}
    generated = set()
    if labels:
        folder.mkdir(exist_ok=True)
        copyfile(ICONS / "LICENSE", folder / "LICENSE")
    else:
        (folder / "LICENSE").unlink(missing_ok=True)
    for label in labels:
        for theme in THEMES:
            path = folder / f"{badge_id(label)}-{theme}.svg"
            path.write_text(badge(label, theme), encoding="utf-8", newline="\n")
            generated.add(path)
    for path in folder.glob("*-*.svg"):
        if path not in generated:
            path.unlink()
