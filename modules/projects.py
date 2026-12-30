"""Repository grids and their light and dark SVG cards."""

import json
import re
import subprocess
from html import escape
from pathlib import Path
from textwrap import wrap
from typing import NamedTuple, NotRequired, TypedDict

from .shared import ASSETS, OWNER, THEMES, width_share

TYPE = "projects"
CARD_URL = f"{ASSETS}/cards"


class Grid(TypedDict):
    repos: list[str]
    headlines: NotRequired[list[str]]
    columns: NotRequired[int]
    width: NotRequired[int | str]
    gap: NotRequired[int]


Value = Grid | list[str]


class Tile(NamedTuple):
    name: str
    columns: int
    rows: int
    row: int
    column: int
    span: int

    @property
    def filename(self) -> str:
        return f"{self.name}-{self.columns}x{self.rows}-{self.row}-{self.column}-{self.span}"


class Layout(NamedTuple):
    width: int | str
    full_width: int | str
    gap: int
    tiles: list[Tile]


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


def card(repo: dict, tile: Tile, theme: str, *, narrow: bool = False) -> str:
    bg, border, text, muted, pink, tint = THEMES[theme]
    description = repo["description"] or ""
    row, column = tile.row, tile.column
    units = 1 if narrow else min(tile.span, 2)
    width = 400 * units
    name = escape(repo["name"])
    lang = repo["primaryLanguage"] or {}
    license_id = (repo["licenseInfo"] or {}).get("spdxId")
    if "GLWTS" in ((repo["license"] or {}).get("text") or "")[:200]:
        license_id = "GLWTS"
    if not license_id or license_id == "NOASSERTION":
        license_id = ""
    lines = wrap(description, width=49 * units, max_lines=3, placeholder="…")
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
    transform = ("matrix(1 0 0 1 0 0)" if tile.span > 1
                 else f"matrix({tile.columns} 0 0 {tile.rows} {-column} {-row})")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="152" viewBox="0 0 {width} 152">
  <title>{name}{' — ' + escape(description) if description else ''}</title>
  <defs>
    <radialGradient id="tint" cx=".5" cy=".5" r=".62"
        gradientTransform="{transform}">
      <stop stop-color="{tint}"/><stop offset="1" stop-color="{bg}"/>
    </radialGradient>
  </defs>
  <rect x=".5" y=".5" width="{width-1}" height="143" rx="8" fill="url(#tint)" stroke="{border}"/>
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
      <text x="{width-18}" y="123" text-anchor="end">{escape(license_id)}</text>
    </g>
  </g>
</svg>
"""


def layout(value: Value) -> Layout:
    grid = {"repos": value} if isinstance(value, list) else value
    if not isinstance(grid, dict) or set(grid) - {"repos", "headlines", "columns", "width", "gap"}:
        raise ValueError("Expected repos, headlines, columns, width and gap.")
    names = grid.get("repos")
    headlines = grid.get("headlines", [])
    columns = grid.get("columns", 2)
    width = grid.get("width", 764)
    gap = grid.get("gap", 6)
    if type(columns) is not int or not 1 <= columns <= 6:
        raise ValueError("columns must be an integer from 1 to 6.")
    if type(gap) is not int or not 0 <= gap <= 64:
        raise ValueError("gap must be an integer from 0 to 64 pixels.")
    if not isinstance(names, list) or not all(
        isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_.-]+", name) for name in names
    ):
        raise ValueError("Expected a list of repository names.")
    if len(set(map(str.lower, names))) != len(names):
        raise ValueError("Duplicate repository in this group.")
    if not isinstance(headlines, list) or not all(
        isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_.-]+", name) for name in headlines
    ):
        raise ValueError("headlines must be a list of repository names.")
    if len(set(map(str.lower, headlines))) != len(headlines):
        raise ValueError("Duplicate headline in this group.")
    known = set(map(str.lower, names))
    missing = [name for name in headlines if name.lower() not in known]
    if missing:
        raise ValueError(f"headlines must also appear in repos: {', '.join(missing)}")
    headline_names = set(map(str.lower, headlines))
    placements = []
    row = column = 0
    for name in names:
        span = columns if name.lower() in headline_names else 1
        if span > 1 and column:
            row += 1
            column = 0
        placements.append((name, row, column, span))
        if span > 1:
            row += 1
            column = 0
        else:
            column += 1
            if column == columns:
                row += 1
                column = 0
    rows = row + (1 if column else 0)
    tiles = [Tile(name, columns, rows, r, c, span) for name, r, c, span in placements]
    return Layout(width_share(width, columns, gap), width_share(width), gap, tiles)


def render(value: Value) -> str:
    grid = layout(value)
    links = []
    previous = -1
    narrow = "(max-width: 640px)"
    stack = grid.full_width == width_share("full") and grid.width != grid.full_width
    for tile in grid.tiles:
        if links:
            if tile.row > previous:
                links.append("<br>\n")
            elif grid.gap:
                spacer = f'<img width="{grid.gap}" height="1" src="{CARD_URL}/spacer.svg">'
                if stack:
                    spacer = (f'<picture><source media="{narrow}" width="0" srcset="{CARD_URL}/spacer.svg">'
                              f'{spacer}</picture>')
                links.append(spacer)
        url = f"{CARD_URL}/{tile.filename}"
        width = grid.full_width if tile.span > 1 else grid.width
        # A width on the selected source overrides the desktop width on the img.
        mobile = ""
        if stack:
            small = f"{url}-narrow" if tile.span > 1 else url
            mobile = (
                f'<source media="{narrow} and (prefers-color-scheme: dark)" width="100%" srcset="{small}-dark.svg">'
                f'<source media="{narrow}" width="100%" srcset="{small}-light.svg">'
            )
        links.append(
            f'<a href="https://github.com/{OWNER}/{tile.name}"><picture>{mobile}'
            f'<source media="(prefers-color-scheme: dark)" srcset="{url}-dark.svg">'
            f'<img width="{width}" src="{url}-light.svg" alt="{escape(tile.name)}"></picture></a>'
        )
        previous = tile.row
    return '<p align="left">\n' + "".join(links) + "\n</p>" if links else ""


def generate_assets(groups: list[Value], worktree: Path) -> None:
    # Fetch each repository once, even when it appears in multiple grids.
    tiles = {}
    for group in groups:
        grid = layout(group)
        for tile in grid.tiles:
            tiles[tile.filename] = tile, False
            if tile.span > 1 and grid.full_width == width_share("full"):
                tiles[f"{tile.filename}-narrow"] = tile, True
    names = list(dict.fromkeys(tile.name for tile, _ in tiles.values()))
    cards = worktree / "cards"
    repos = repositories(names) if names else {}
    cards.mkdir(exist_ok=True)
    if tiles:
        (cards / "spacer.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>\n', encoding="utf-8", newline="\n"
        )
    generated = set()
    for filename, (tile, narrow) in tiles.items():
        for theme in THEMES:
            path = cards / f"{filename}-{theme}.svg"
            path.write_text(card(repos[tile.name], tile, theme, narrow=narrow), encoding="utf-8", newline="\n")
            generated.add(path)
    for path in cards.glob("*-*.svg"):
        if path not in generated and path.stem.rsplit("-", 1)[-1] in THEMES:
            path.unlink()
