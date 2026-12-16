"""Edit PROJECTS in display order, then run `python projects.py` with gh signed in."""

import json
import subprocess
from html import escape
from pathlib import Path
from textwrap import wrap

OWNER = "ClemCa"
# Use None for the GitHub description, or supply a shorter caption.
PROJECTS = {
    "world.execute-me-": "A language for describing facts, deriving evidence and trying changes. Inspired by Mili.",
    "ClemToken": None,
    "ClemSSH": None,
    "ClemWin": None,
    "FunTS": "TypeScript server framework with typed routes, middleware and request batching.",
    "ClemToken-Highlighter": None,
    "mouse-drift": "Small utility to measure mouse drift.",
    "opencode-queue": None,
    "python-prev": None,
    "qwze-arrows": "Arrow key shortcuts for QWERTY keyboards using an AZERTY layout.",
}

ROOT = Path(__file__).resolve().parent
CARDS = ROOT / "cards"
THEMES = {
    # Background, border, description, metadata, accent, tint
    "dark": ("#0d1117", "#30363d", "#c9d1d9", "#9198a1", "#ff91c6", "#301b2c"),
    "light": ("#ffffff", "#d1d9e0", "#3d444d", "#59636e", "#b32368", "#fff0f7"),
}


def repositories() -> dict:
    # Request only the selected names. Never expose a private repository.
    fields = """
        name isPrivate description stargazerCount forkCount
        primaryLanguage { name color }
        licenseInfo { spdxId }
        license: object(expression:"HEAD:LICENSE") { ... on Blob { text } }
    """
    queries = [
        f'r{i}: repository(owner:"{OWNER}", name:{json.dumps(name)}) {{ {fields} }}'
        for i, name in enumerate(PROJECTS)
    ]
    query = "query {" + "\n".join(queries) + "}"
    data = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", f"query={query}"]))["data"]
    return {r["name"]: r for r in data.values() if r and not r["isPrivate"]}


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
    body = "\n".join(f'<text x="17" y="{59+i*18}">{escape(line)}</text>' for i, line in enumerate(lines))
    language = escape(lang.get("name", ""))
    color = lang.get("color") or muted
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="152" viewBox="0 0 400 152">
  <title>{name} — {escape(description)}</title>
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
    {body}
    <g font-size="12" fill="{muted}">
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
    repos = repositories()
    CARDS.mkdir(exist_ok=True)
    links = []
    generated = set()
    for name, caption in PROJECTS.items():
        repo = repos[name]
        description = caption or repo["description"] or ""
        for theme in THEMES:
            path = CARDS / f"{name}-{theme}.svg"
            path.write_text(card(repo, description, theme), encoding="utf-8", newline="\n")
            generated.add(path)
        alt = escape(f"{name}: {description}")
        links.append(
            f'<a href="https://github.com/{OWNER}/{name}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="cards/{name}-dark.svg">'
            f'<img width="380" src="cards/{name}-light.svg" alt="{alt}"></picture></a>'
        )
    for path in CARDS.glob("*-*.svg"):
        if path not in generated and path.stem.rsplit("-", 1)[-1] in THEMES:
            path.unlink()
    readme = '### Selected projects\n\n<p align="left">\n' + "\n".join(links) + "\n</p>\n"
    (ROOT / "README.md").write_text(readme, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
