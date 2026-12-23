"""Estimate session spans from authored commits on accessible default branches."""

import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NotRequired, TypedDict

from .shared import ASSETS, OWNER, THEMES, width_share
from .activity_sessions import Commit, bridges, effort_minutes, title_items

TYPE = "activity"


Chart = TypedDict("Chart", {"break": int, "width": NotRequired[int | str]})


Value = int | Chart


def options(value: Value) -> tuple[int, int | str]:
    if isinstance(value, dict):
        if set(value) - {"break", "width"} or "break" not in value:
            raise ValueError("Expected break and optional width.")
        cutoff, width = value["break"], value.get("width", 764)
    else:
        cutoff, width = value, 764
    if type(cutoff) is not int or not 1 <= cutoff <= 1440:
        raise ValueError("Expected a session break in minutes (1–1440).")
    return cutoff, width


def render(value: Value) -> str:
    cutoff, width = options(value)
    url = f"{ASSETS}/activity/{cutoff}"
    return (
        f'<picture><source media="(prefers-color-scheme: dark)" srcset="{url}-dark.svg">'
        f'<img width="{width_share(width)}" src="{url}-light.svg" alt="Estimated coding hours by month"></picture>'
    )


def query(document: str, *, private=False, **variables) -> dict:
    payload = json.dumps({"query": document, "variables": variables})
    env = os.environ.copy()
    token = env.pop("ACTIVITY_TOKEN", None)
    if private:
        env["GH_TOKEN"] = token
    result = subprocess.check_output(["gh", "api", "graphql", "--input", "-"], input=payload.encode(), env=env)
    return json.loads(result)["data"]


def private_repos(start: datetime):
    # Contributions can omit private work entirely, even for the signed-in user.
    cursor = None
    while True:
        viewer = query("""
          query($cursor:String) {
            viewer { login repositories(first:100, after:$cursor, privacy:PRIVATE) {
              nodes { id pushedAt }
              pageInfo { endCursor hasNextPage }
            } }
          }""", private=True, cursor=cursor)["viewer"]
        if viewer["login"] != OWNER:
            raise ValueError("ACTIVITY_TOKEN must belong to the profile owner.")
        page = viewer["repositories"]
        for repo in page["nodes"]:
            if repo["pushedAt"] and datetime.fromisoformat(repo["pushedAt"]) >= start:
                yield repo["id"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]


def commits(start: datetime, end: datetime) -> list[Commit]:
    user = query("""
      query($login:String!, $start:DateTime!, $end:DateTime!) {
        user(login:$login) { id contributionsCollection(from:$start,to:$end) {
          commitContributionsByRepository(maxRepositories:100) { repository { id isPrivate } }
        } }
      }""", login=OWNER, start=start.isoformat(), end=end.isoformat())["user"]
    repos = {entry["repository"]["id"]: False
             for entry in user["contributionsCollection"]["commitContributionsByRepository"]
             if not entry["repository"]["isPrivate"]}
    if os.getenv("ACTIVITY_TOKEN"):
        repos.update(dict.fromkeys(private_repos(start), True))
    dates = {}
    for repo, private in repos.items():
        cursor = None
        while True:
            node = query("""
              query($repo:ID!, $user:ID!, $since:GitTimestamp!, $cursor:String) {
                node(id:$repo) { ... on Repository { isPrivate defaultBranchRef { target { ... on Commit {
                  history(first:100, after:$cursor, author:{id:$user}, since:$since) {
                    nodes { oid authoredDate messageHeadline additions deletions changedFilesIfAvailable parents { totalCount } }
                    pageInfo { endCursor hasNextPage }
                  }
                } } } } }
              }""", private=private, repo=repo, user=user["id"], since=start.isoformat(), cursor=cursor)["node"]
            if not node or node["isPrivate"] != private or not node["defaultBranchRef"]:
                break
            history = node["defaultBranchRef"]["target"]["history"]
            for commit in history["nodes"]:
                date = datetime.fromisoformat(commit["authoredDate"]).astimezone(timezone.utc)
                if start <= date <= end and commit["parents"]["totalCount"] < 2:
                    # Public history wins if the same commit also exists in a private fork.
                    dates.setdefault(commit["oid"], Commit(
                        date, private, repo, commit["additions"] + commit["deletions"],
                        commit["changedFilesIfAvailable"], title_items(commit["messageHeadline"]),
                        commit["parents"]["totalCount"] == 0,
                    ))
            if not history["pageInfo"]["hasNextPage"]:
                break
            cursor = history["pageInfo"]["endCursor"]
    return sorted(dates.values())


def monthly(dates: list[Commit], months: list[datetime], cutoff: int, *, infer: bool = True) -> tuple[list[float], list[float]]:
    public_hours, private_hours = [0.0] * 12, [0.0] * 12
    joined = bridges(dates, cutoff) if infer else set()
    previous = None
    for index, commit in enumerate(dates):
        date, private = commit.date, commit.private
        hours = private_hours if private else public_hours
        start = previous
        previous = date
        if date < months[0]:
            continue
        i = (date.month - months[0].month) % 12
        if start is None or (date - start > timedelta(minutes=cutoff) and index not in joined):
            minutes = effort_minutes(commit) if infer else 30
            hours[i] += minutes / 60
            continue
        start = max(start, months[0])
        for month_index, month in enumerate(months):
            end = months[month_index + 1] if month_index < 11 else date
            seconds = (min(date, end) - max(start, month)).total_seconds()
            hours[month_index] += max(0, seconds) / 3600
    return public_hours, private_hours


def chart(months: list[datetime], public: list[float], private: list[float], theme: str) -> str:
    bg, border, text, muted, pink, _ = THEMES[theme]
    purple = "#ae9aff" if theme == "dark" else "#7051ba"
    hours = [a + b for a, b in zip(public, private)]
    legend = f'<circle cx="365" cy="33" r="5" fill="{pink}"/><text x="376" y="38">Public · {sum(public):.1f}h</text>'
    if os.getenv("ACTIVITY_TOKEN"):
        legend += f'<circle cx="505" cy="33" r="5" fill="{purple}"/><text x="516" y="38">Private · {sum(private):.1f}h</text>'
    period = f"{months[0]:%b %Y} – {months[-1]:%b %Y}"
    bars = []
    for i, (month, value) in enumerate(zip(months, hours)):
        x = 52 + i * 60
        height = max(3, round(94 * value / max(hours))) if value else 3
        if value:
            label = f"{value:.1f}".removesuffix(".0") if value >= .05 else "&lt;0.1"
            bars.append(f'<text x="{x}" y="{172-height}" fill="{text}">{label}h</text>')
        split = height * public[i] / value if value else 0
        bars.append(f'<rect x="{x-17}" y="{181-height}" width="34" height="{height}" rx="3" '
                    f'fill="{purple if private[i] else pink if value else border}"/>')
        if public[i] and private[i]:
            bars.append(f'<rect x="{x-17}" y="{181-split:.2f}" width="34" height="{split:.2f}" fill="{pink}"/>')
        bars.append(f'<text x="{x}" y="202">{month:%b}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="764" height="222" viewBox="0 0 764 222">
  <title>Estimated coding time · {period} · {sum(hours):.1f} hours</title>
  <rect x=".5" y=".5" width="763" height="221" rx="8" fill="{bg}" stroke="{border}"/>
  <g font-family="Segoe UI, Helvetica, Arial, sans-serif" fill="{muted}" font-size="13">
    <text x="22" y="30" fill="{text}" font-size="17" font-weight="600">At the keyboard</text>
    <text x="22" y="51">Estimated coding hours · {period}</text>
    {legend}
    <text x="742" y="38" text-anchor="end" fill="{pink}" font-size="23" font-weight="600">{sum(hours):.1f}h</text>
    <g text-anchor="middle">{''.join(bars)}</g>
  </g>
</svg>
"""


def generate_assets(values: list[Value], worktree: Path) -> None:
    folder = worktree / "activity"
    generated = set()
    cutoffs = {options(value)[0] for value in values}
    if cutoffs:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        months = [now.replace(day=1, hour=0, minute=0, second=0)]
        for _ in range(11):
            months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))
        # Bridge evidence is capped at 180 minutes even for larger opening estimates.
        dates = commits(months[0] - timedelta(minutes=max(360, *cutoffs)), now)
        folder.mkdir(exist_ok=True)
        for cutoff in cutoffs:
            public, private = monthly(dates, months, cutoff)
            for theme in THEMES:
                path = folder / f"{cutoff}-{theme}.svg"
                path.write_text(chart(months, public, private, theme), encoding="utf-8", newline="\n")
                generated.add(path)
    for path in folder.glob("[0-9]*-*.svg"):
        if path not in generated:
            path.unlink()
