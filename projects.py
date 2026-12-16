"""Run `python projects.py <generated-worktree>` with gh signed in."""

import argparse
import json
import re
import subprocess
from html import escape
from pathlib import Path
from textwrap import wrap

OWNER = "ClemCa"
ROOT = Path(__file__).resolve().parent
CARD_URL = f"https://raw.githubusercontent.com/{OWNER}/{OWNER}/generated/cards"
THEMES = {
    # Background, border, description, metadata, accent, tint
    "dark": ("#0d1117", "#30363d", "#c9d1d9", "#9198a1", "#ff91c6", "#301b2c"),
    "light": ("#ffffff", "#d1d9e0", "#3d444d", "#59636e", "#b32368", "#fff0f7"),
}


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


def card(repo: dict, description: str, theme: str) -> str:
    bg, border, text, muted, pink, tint = THEMES[theme]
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
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="152" viewBox="0 0 400 152">
  <title>{name}{' — ' + escape(description) if description else ''}</title>
  <defs>
    <radialGradient id="tint" cx="100%" cy="0%" r="52%">
      <stop stop-color="{tint}"/><stop offset="1" stop-color="{bg}"/>
    </radialGradient>
  </defs>
  <rect x=".5" y=".5" width="399" height="143" rx="8" fill="url(#tint)" stroke="{border}"/>
  <g fill="{pink}">
    <path d="M365 13 Q366 24 376 25 Q366 26 365 37 Q364 26 354 25 Q364 24 365 13Z"/>
    <path d="M379 9 Q380 15 385 15 Q380 16 379 22 Q378 16 373 15 Q378 15 379 9Z" opacity=".65"/>
    <circle cx="348" cy="16" r="1.7" opacity=".6"/>
  </g>
  <g transform="translate(17 18)" fill="none" stroke="{pink}" stroke-width="1.5" stroke-linejoin="round">
    <path d="M2 14V3a2 2 0 0 1 2-2h10v11H4a2 2 0 0 0 0 4h1m6 0h3v-4M5 4v5"/>
    <path d="M7 14v4l1.5-1 1.5 1v-4" fill="{pink}" stroke="none"/>
  </g>
  <g font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="13" fill="{text}">
    <text x="42" y="32" fill="{pink}" font-size="16" font-weight="600">{name}</text>
{body}    <g font-size="12" fill="{muted}">
      <circle cx="23" cy="119" r="5.5" fill="{color}" opacity="{1 if language else 0}"/>
      <text x="35" y="123">{language}</text>
      <g stroke="currentColor" color="{muted}" fill="none" stroke-width="1.3" stroke-linejoin="round">
        <path transform="translate(133 111)" d="m8 1 2.2 4.6 5 .7-3.6 3.6.9 5L8 12.5 3.5 15l.9-5L.8 6.3l5-.7Z"/>
        <g transform="translate(202 111)">
          <circle cx="3" cy="3" r="2"/><circle cx="13" cy="3" r="2"/><circle cx="8" cy="13" r="2"/>
          <path d="M3 5v1q0 2 2 2h6q2 0 2-2V5M8 8v3"/>
        </g>
      </g>
      <text x="155" y="123">{repo["stargazerCount"]}</text>
      <text x="224" y="123">{repo["forkCount"]}</text>
      <text x="382" y="123" text-anchor="end">{escape(license_id)}</text>
    </g>
  </g>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path, help="Checkout of the generated branch")
    worktree = parser.parse_args().worktree.resolve()
    if worktree == ROOT or subprocess.check_output(
        ["git", "-C", str(worktree), "branch", "--show-current"], text=True
    ).strip() != "generated":
        parser.error("Use a separate worktree on the generated branch.")
    cards = worktree / "cards"
    names = json.loads((ROOT / "projects.json").read_text(encoding="utf-8"))
    if not isinstance(names, list) or not all(
        isinstance(name, str) and re.fullmatch(r"[a-zA-Z0-9_.-]+", name) for name in names
    ):
        raise SystemExit("projects.json must be a list of repository names.")
    if len(set(map(str.lower, names))) != len(names):
        raise SystemExit("Each repository should appear only once in projects.json.")
    repos = repositories(names) if names else {}
    cards.mkdir(exist_ok=True)
    links = []
    generated = set()
    for name in names:
        repo = repos[name]
        description = repo["description"] or ""
        for theme in THEMES:
            path = cards / f"{name}-{theme}.svg"
            path.write_text(card(repo, description, theme), encoding="utf-8", newline="\n")
            generated.add(path)
        links.append(
            f'<a href="https://github.com/{OWNER}/{name}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{CARD_URL}/{name}-dark.svg">'
            f'<img width="380" src="{CARD_URL}/{name}-light.svg" alt="{escape(name)}"></picture></a>'
        )
    for path in cards.glob("*-*.svg"):
        if path not in generated and path.stem.rsplit("-", 1)[-1] in THEMES:
            path.unlink()
    readme = '### Selected projects\n\n<p align="left">\n' + "\n".join(links) + "\n</p>\n"
    path = ROOT / "README.md"
    if not path.exists() or path.read_text(encoding="utf-8") != readme:
        path.write_text(readme, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
