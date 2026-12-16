"""Repo-local calibration, global session boundaries. No inferred training data."""

from collections import defaultdict
from datetime import datetime
from typing import NamedTuple


class Commit(NamedTuple):
    date: datetime
    private: bool
    repo: str
    lines: int
    files: int | None


def usable(commit: Commit) -> bool:
    # Bulk changes are poor evidence of effort. Missing statistics aren't zero.
    return 0 < commit.lines <= 2000 and commit.files is not None and 0 < commit.files <= 40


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
        if minutes <= gap or not usable(commit):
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
