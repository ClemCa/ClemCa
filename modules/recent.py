"""List the owner's latest public pushes and pull requests, one per repository."""

import json
import os
import re
import subprocess
from html import escape

from .shared import OWNER

TYPE = "recent"
Value = int
SECTION = re.compile(r"<!-- recent:(\d+) -->.*?<!-- /recent -->", re.DOTALL)


def api(path: str, *flags: str):
    env = os.environ.copy()
    env.pop("ACTIVITY_TOKEN", None)
    result = subprocess.run(["gh", "api", path, *flags], env=env, capture_output=True)
    if result.returncode:
        # A public event may outlive its repository or a force-pushed commit.
        if path.startswith("repos/") and re.search(rb"\(HTTP (404|410|422)\)", result.stderr):
            return None
        raise RuntimeError(f"GitHub request failed for {path}: {result.stderr.decode().strip()}")
    return json.loads(result.stdout)


def contribution(event: dict, repo: str) -> tuple[str, str, str] | None:
    payload = event["payload"]
    if event["type"] == "PullRequestEvent":
        number = payload.get("number") or payload.get("pull_request", {}).get("number")
        if type(number) is not int or number < 1:
            return None
        pr = api(f"repos/{repo}/pulls/{number}")
        if pr and pr["user"]["login"].lower() == OWNER.lower():
            return f"PR #{number}", f"pull/{number}", pr["title"]
    elif event["type"] == "PushEvent":
        sha = payload.get("head", "")
        if not re.fullmatch("[0-9a-f]{40}", sha) or sha == "0" * 40:
            return None
        commit = api(f"repos/{repo}/commits/{sha}?per_page=1")
        if commit and not any((commit.get(role) or {}).get("type") == "Bot" for role in ("author", "committer")):
            headline = commit["commit"]["message"].partition("\n")[0].strip()
            return "Push", f"commit/{sha}", headline or sha[:7]
    return None


def rows(limit: int) -> list[str]:
    pages = api(f"users/{OWNER}/events/public?per_page=100", "--paginate", "--slurp")
    events = [event for page in pages for event in page]
    seen = {f"{OWNER}/{OWNER}".lower()}
    public_ids = {}
    items = []
    for event in sorted(events, key=lambda e: e["created_at"], reverse=True):
        if event["type"] not in ("PushEvent", "PullRequestEvent") or not event["public"]:
            continue
        if event["type"] == "PullRequestEvent" and event["payload"].get("action") != "opened":
            continue
        if event["actor"]["login"].lower() != OWNER.lower():
            continue
        repo = event["repo"]["name"]
        key = repo.lower()
        if key in seen or not re.fullmatch(r"[\w-]+/[\w.-]+", repo, re.ASCII):
            continue
        # Recheck visibility even when the local gh account can read private repos.
        if key not in public_ids:
            current = api(f"repos/{repo}")
            public_ids[key] = current["id"] if current and current["visibility"] == "public" else None
        if public_ids[key] != event["repo"]["id"]:
            continue
        entry = contribution(event, repo)
        if not entry:
            continue
        kind, path, title = entry
        title = " ".join(title.split())
        if len(title) > 80:
            title = title[:79].rstrip() + "…"
        url = f"https://github.com/{repo}"
        date = event["created_at"][:10]
        name = repo.removeprefix(f"{OWNER}/")
        items.append(f'<li><code>{escape(date)}</code> · <a href="{url}"><strong>{name}</strong></a> · '
                     f'<a href="{url}/{path}">{kind}: {escape(title)}</a></li>')
        seen.add(key)
        if len(items) == limit:
            break
    return items


def render(value: Value) -> str:
    if type(value) is not int or not 1 <= value <= 10:
        raise ValueError("Expected a recent repository count from 1 to 10.")
    items = rows(value)
    body = "<ul>\n" + "\n".join(items) + "\n</ul>" if items else "No recent public pushes or pull requests."
    return f"<!-- recent:{value} -->\n{body}\n<!-- /recent -->"


def refresh(readme: str) -> str:
    """Keep the published layout and count until the next full profile build."""
    if len(SECTION.findall(readme)) != readme.count("<!-- recent:"):
        raise ValueError("Incomplete recent activity section. Run a full build first.")
    return SECTION.sub(lambda match: render(int(match[1])), readme)
