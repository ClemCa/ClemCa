"""Repository grids and their light and dark SVG cards."""

import json
import re
import subprocess
from html import escape
from pathlib import Path
from textwrap import wrap
from typing import NamedTuple, NotRequired, TypedDict

from .shared import ASSETS, OWNER, THEMES

TYPE = "projects"
CARD_URL = f"{ASSETS}/cards"


class Grid(TypedDict):
    repos: list[str]
    columns: NotRequired[int]
    width: NotRequired[int | str]


Value = Grid | list[str]

# Named widths are percentages of the available column, not a guessed pixel width.
FRACTIONS = {"full": 100, "half": 50, "third": 100 / 3, "quarter": 25}
GAP = 1.5  # Percentage points reserved for whitespace between inline cards.


class Tile(NamedTuple):
    name: str
    columns: int
    rows: int
    index: int

    @property
    def filename(self) -> str:
        return f"{self.name}-{self.columns}x{self.rows}-{self.index}"


def repositories(names: list[str]) -> dict:
    # Request only the selected names. Never expose a private repository.
    fields = """
        name isPrivate description stargazerCount forkCount
        primaryLanguage { name color }
        licenseInfo { spdxId }
        license: object(expression:"HEAD:LICENSE") { ... on Blob { text } }
    """
    queries = [
        f'r{i}: repository(owner:"{OWNER}", name:{json.dumps(name)}) {{ {fields} }}'
        for i, name in enumerate(names)
    ]
    query = "query {" + "\n".join(queries) + "}"
    data = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", f"query={query}"]))["data"]
    repos = {r["name"]: r for r in data.values() if r and not r["isPrivate"]}
    missing = [name for name in names if name not in repos]
    if missing:
        raise SystemExit(f"Check public repository names and capitalization: {', '.join(missing)}")
    return repos


def card(repo: dict, tile: Tile, theme: str) -> str:
    bg, border, text, muted, pink, tint = THEMES[theme]
    description = repo["description"] or ""
    row, column = divmod(tile.index, tile.columns)
    name = escape(repo["name"])
    lang = repo["primaryLanguage"] or {}
    license_id = (repo["licenseInfo"] or {}).get("spdxId")
    if "GLWTS" in ((repo["license"] or {}).get("text") or "")[:200]:
        license_id = "GLWTS"
    if not license_id or license_id == "NOASSERTION":
        license_id = ""
    lines = wrap(description, width=49, max_lines=3, placeholder="…")
    body = "".join(f'    <text x="17" y="{59+i*18}">{escape(line)}</text>\n' for i, line in enumerate(lines))
    language = escape(lang.get("name", ""))
    color = lang.get("color") or muted
    stats = ""
    x = 133 if language else 17
    for count, icon in (
        (repo["stargazerCount"], '<path d="m8 1 2.2 4.6 5 .7-3.6 3.6.9 5L8 12.5 3.5 15l.9-5L.8 6.3l5-.7Z"/>'),
        (repo["forkCount"], '<circle cx="3" cy="3" r="2"/><circle cx="13" cy="3" r="2"/>'
         '<circle cx="8" cy="13" r="2"/><path d="M3 5v1q0 2 2 2h6q2 0 2-2V5M8 8v3"/>'),
    ):
        if count:
            stats += f'''<g transform="translate({x} 111)">
        <g stroke="{muted}" fill="none" stroke-width="1.3" stroke-linejoin="round">{icon}</g>
        <text x="22" y="12">{count}</text>
      </g>'''
            x += 51 + 7 * len(str(count))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="152" viewBox="0 0 400 152">
  <title>{name}{' — ' + escape(description) if description else ''}</title>
  <defs>
    <radialGradient id="tint" cx=".5" cy=".5" r=".62"
        gradientTransform="matrix({tile.columns} 0 0 {tile.rows} {-column} {-row})">
      <stop stop-color="{tint}"/><stop offset="1" stop-color="{bg}"/>
    </radialGradient>
  </defs>
  <rect x=".5" y=".5" width="399" height="143" rx="8" fill="url(#tint)" stroke="{border}"/>
  <g transform="translate(17 18)" fill="none" stroke="{pink}" stroke-width="1.5" stroke-linejoin="round">
    <path d="M2 14V3a2 2 0 0 1 2-2h10v11H4a2 2 0 0 0 0 4h1m6 0h3v-4M5 4v5"/>
    <path d="M7 14v4l1.5-1 1.5 1v-4" fill="{pink}" stroke="none"/>
  </g>
  <g font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="13" fill="{text}">
    <text x="42" y="32" fill="{pink}" font-size="16" font-weight="600">{name}</text>
{body}    <g font-size="12" fill="{muted}">
      <circle cx="23" cy="119" r="5.5" fill="{color}" opacity="{1 if language else 0}"/>
      <text x="35" y="123">{language}</text>
      {stats}
      <text x="382" y="123" text-anchor="end">{escape(license_id)}</text>
    </g>
  </g>
</svg>
"""


def layout(value: Value) -> tuple[int | str, list[Tile]]:
    grid = {"repos": value} if isinstance(value, list) else value
    if not isinstance(grid, dict) or set(grid) - {"repos", "columns", "width"}:
        raise ValueError("Expected repos, columns and width.")
    names = grid.get("repos")
    columns = grid.get("columns", 2)
    width = grid.get("width", 764)
    if type(columns) is not int or not 1 <= columns <= 6:
        raise ValueError("columns must be an integer from 1 to 6.")
    if isinstance(width, str):
        if width not in FRACTIONS:
            raise ValueError(f"width must be pixels or one of: {', '.join(FRACTIONS)}.")
        card_width: int | str = f"{(FRACTIONS[width] - GAP * (columns - 1)) / columns:.2f}%"
    elif type(width) is int and 240 <= width <= 1600:
        card_width = (width - 4 * (columns - 1)) // columns
    else:
        raise ValueError("width must be an integer from 240 to 1600 pixels or a named fraction.")
    if not isinstance(names, list) or not all(
        isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_.-]+", name) for name in names
    ):
        raise ValueError("Expected a list of repository names.")
    if len(set(map(str.lower, names))) != len(names):
        raise ValueError("Duplicate repository in this group.")
    rows = (len(names) + columns - 1) // columns
    return card_width, [Tile(name, columns, rows, i) for i, name in enumerate(names)]


def render(value: Value) -> str:
    width, tiles = layout(value)
    links = []
    for tile in tiles:
        url = f"{CARD_URL}/{tile.filename}"
        if tile.index:
            links.append("<br>\n" if tile.index % tile.columns == 0 else "\n")
        links.append(
            f'<a href="https://github.com/{OWNER}/{tile.name}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{url}-dark.svg">'
            f'<img width="{width}" src="{url}-light.svg" alt="{escape(tile.name)}"></picture></a>'
        )
    return '<p align="left">\n' + "".join(links) + "\n</p>" if links else ""


def generate_assets(groups: list[Value], worktree: Path) -> None:
    # Fetch each repository once, even when it appears in multiple grids.
    tiles = dict.fromkeys(tile for group in groups for tile in layout(group)[1])
    names = list(dict.fromkeys(tile.name for tile in tiles))
    cards = worktree / "cards"
    repos = repositories(names) if names else {}
    cards.mkdir(exist_ok=True)
    generated = set()
    for tile in tiles:
        for theme in THEMES:
            path = cards / f"{tile.filename}-{theme}.svg"
            path.write_text(card(repos[tile.name], tile, theme), encoding="utf-8", newline="\n")
            generated.add(path)
    for path in cards.glob("*-*.svg"):
        if path not in generated and path.stem.rsplit("-", 1)[-1] in THEMES:
            path.unlink()
