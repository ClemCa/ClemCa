"""Estimate session spans from authored commits on public default branches."""

import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .shared import ASSETS, OWNER, THEMES

TYPE = "activity"
Value = int


def render(value: Value) -> str:
    if type(value) is not int or not 1 <= value <= 1440:
        raise ValueError("Expected a session gap in minutes (1–1440).")
    url = f"{ASSETS}/activity/{value}"
    return (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="{url}-dark.svg">'
        f'<img width="764" src="{url}-light.svg" alt="Estimated coding hours by month"></picture>\n\n'
        f"<details><summary>How I estimate coding time</summary>\n\n"
        f"I count 30 minutes for the first commit, then add the time between commits up to {value} minutes apart, "
        "even across projects. Longer breaks start a new session. A lone commit counts as 30 minutes. "
        "This uses my non-merge commits on public default branches, in UTC. "
        "It’s an estimate: some work goes uncommitted and some gaps include breaks.\n\n</details>"
    )


def query(document: str, **variables) -> dict:
    payload = json.dumps({"query": document, "variables": variables})
    result = subprocess.check_output(["gh", "api", "graphql", "--input", "-"], input=payload.encode())
    return json.loads(result)["data"]


def commits(start: datetime, end: datetime) -> list[datetime]:
    user = query("""
      query($login:String!, $start:DateTime!, $end:DateTime!) {
        user(login:$login) { id contributionsCollection(from:$start,to:$end) {
          commitContributionsByRepository(maxRepositories:100) { repository { id isPrivate } }
        } }
      }""", login=OWNER, start=start.isoformat(), end=end.isoformat())["user"]
    dates = {}
    for entry in user["contributionsCollection"]["commitContributionsByRepository"]:
        repo = entry["repository"]
        if repo["isPrivate"]:
            continue
        cursor = None
        while True:
            node = query("""
              query($repo:ID!, $user:ID!, $since:GitTimestamp!, $cursor:String) {
                node(id:$repo) { ... on Repository { isPrivate defaultBranchRef { target { ... on Commit {
                  history(first:100, after:$cursor, author:{id:$user}, since:$since) {
                    nodes { oid authoredDate parents { totalCount } }
                    pageInfo { endCursor hasNextPage }
                  }
                } } } } }
              }""", repo=repo["id"], user=user["id"], since=start.isoformat(), cursor=cursor)["node"]
            if not node or node["isPrivate"] or not node["defaultBranchRef"]:
                break
            history = node["defaultBranchRef"]["target"]["history"]
            for commit in history["nodes"]:
                date = datetime.fromisoformat(commit["authoredDate"]).astimezone(timezone.utc)
                if start <= date <= end and commit["parents"]["totalCount"] < 2:
                    dates[commit["oid"]] = date
            if not history["pageInfo"]["hasNextPage"]:
                break
            cursor = history["pageInfo"]["endCursor"]
    return sorted(dates.values())


def monthly(dates: list[datetime], months: list[datetime], gap: int) -> list[float]:
    hours = [0.0] * 12
    previous = None
    for date in dates:
        start = previous
        previous = date
        if date < months[0]:
            continue
        i = (date.month - months[0].month) % 12
        if start is None or date - start > timedelta(minutes=gap):
            hours[i] += 0.5
            continue
        if start < months[i]:
            if i:
                hours[i - 1] += (months[i] - start).total_seconds() / 3600
            start = months[i]
        hours[i] += (date - start).total_seconds() / 3600
    return hours


def chart(months: list[datetime], hours: list[float], theme: str) -> str:
    bg, border, text, muted, pink, _ = THEMES[theme]
    period = f"{months[0]:%b %Y} – {months[-1]:%b %Y}"
    bars = []
    for i, (month, value) in enumerate(zip(months, hours)):
        x = 52 + i * 60
        height = max(3, round(94 * value / max(hours))) if value else 3
        if value:
            label = f"{value:.1f}".removesuffix(".0") if value >= .05 else "&lt;0.1"
            bars.append(f'<text x="{x}" y="{172-height}" fill="{text}">{label}h</text>')
        bars.append(f'<rect x="{x-17}" y="{181-height}" width="34" height="{height}" rx="3" '
                    f'fill="{pink if value else border}"/>')
        bars.append(f'<text x="{x}" y="202">{month:%b}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="764" height="222" viewBox="0 0 764 222">
  <title>Estimated coding time · {period} · {sum(hours):.1f} hours</title>
  <rect x=".5" y=".5" width="763" height="221" rx="8" fill="{bg}" stroke="{border}"/>
  <g font-family="Segoe UI, Helvetica, Arial, sans-serif" fill="{muted}" font-size="13">
    <text x="22" y="30" fill="{text}" font-size="17" font-weight="600">At the keyboard</text>
    <text x="22" y="51">Estimated coding hours · {period}</text>
    <text x="742" y="38" text-anchor="end" fill="{pink}" font-size="23" font-weight="600">{sum(hours):.1f}h</text>
    <g text-anchor="middle">{''.join(bars)}</g>
  </g>
</svg>
"""


def generate_assets(values: list[Value], worktree: Path) -> None:
    folder = worktree / "activity"
    generated = set()
    if values:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        months = [now.replace(day=1, hour=0, minute=0, second=0)]
        for _ in range(11):
            months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))
        dates = commits(months[0] - timedelta(minutes=max(values)), now)
        folder.mkdir(exist_ok=True)
        for gap in set(values):
            hours = monthly(dates, months, gap)
            for theme in THEMES:
                path = folder / f"{gap}-{theme}.svg"
                path.write_text(chart(months, hours, theme), encoding="utf-8", newline="\n")
                generated.add(path)
    for path in folder.glob("[0-9]*-*.svg"):
        if path not in generated:
            path.unlink()
