"""Repo-local calibration, global session boundaries. No inferred training data."""

from collections import defaultdict
from datetime import datetime
from math import log2
from typing import NamedTuple


class Commit(NamedTuple):
    date: datetime
    private: bool
    repo: str
    lines: int
    files: int | None
    items: int = 1
    root: bool = False


def title_items(title: str) -> int:
    # Ignore commas in argument lists, scopes and numbers like 1,000.
    depth = 0
    start = count = 0
    for i, char in enumerate(title):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        elif char == "," and not depth and title[i + 1:i + 2].isspace():
            if title[start:i].strip(" ,"):
                count += 1
            start = i + 1
    return max(1, count + bool(title[start:].strip(" ,")))


def usable(commit: Commit) -> bool:
    # Bulk changes are poor evidence of effort. Missing statistics aren't zero.
    return 0 < commit.lines <= 2000 and commit.files is not None and 0 < commit.files <= 40


def title_minutes(commit: Commit) -> int:
    # Large diffs can corroborate a list even when unsuitable for calibration.
    if not commit.files:
        return 30
    # Size can limit the title's estimate, but cannot add items on its own.
    return 30 * max(1, min(commit.items, commit.lines // 20, 12))


def effort_minutes(commit: Commit) -> int:
    title = title_minutes(commit)
    # Root commits often include scaffolding; extreme diffs often include imports.
    if commit.root or not commit.files or commit.lines > 20_000 or commit.files > 150:
        return title
    # Require both breadth and volume: a huge single file earns no size bonus.
    scale = min(commit.lines / 400, commit.files / 6)
    size = 30 + 52 * log2(max(1, scale))
    return max(title, min(360, round(size / 5) * 5))


def weighted_median(values: list[tuple[float, float]]) -> float:
    halfway = sum(weight for _, weight in values) / 2
    for value, weight in sorted(values):
        halfway -= weight
        if halfway <= 0:
            return value
    raise ValueError("No calibration samples.")


def bridges(commits: list[Commit], gap: int) -> set[int]:
    samples = defaultdict(list)
    for previous, commit in zip(commits, commits[1:]):
        minutes = (commit.date - previous.date).total_seconds() / 60
        # A repo switch makes attribution ambiguous. Session starts supply no
        # measured duration; neither they nor inferred bridges train the model.
        if previous.repo == commit.repo and 2 <= minutes <= gap and usable(commit):
            samples[commit.repo].append((commit, minutes))

    joined = set()
    for i, (previous, commit) in enumerate(zip(commits, commits[1:]), 1):
        minutes = (commit.date - previous.date).total_seconds() / 60
        if minutes <= gap:
            continue
        # Keep the six-hour limit on inferred gaps, including overnight breaks.
        estimate = min(180, effort_minutes(commit))
        if estimate > 30 and estimate > minutes / 2:
            joined.add(i)
            continue
        if not usable(commit):
            continue
        nearby = []
        durations = []
        for sample, duration in samples[commit.repo]:
            days = abs((sample.date - commit.date).total_seconds()) / 86400
            if days > 45:
                continue
            weight = 2 ** (-days / 14)
            nearby.append((duration / sample.lines, weight))
            durations.append((duration, weight))
        if len(nearby) < 5:
            continue
        estimate = min(commit.lines * weighted_median(nearby), 4 * weighted_median(durations), 180)
        if estimate > minutes / 2:
            joined.add(i)
    return joined
