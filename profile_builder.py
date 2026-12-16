"""Run `python profile_builder.py <generated-worktree>` with Python 3.11+ and gh signed in."""

import argparse
import subprocess
import tomllib
from pathlib import Path

from modules import MODULES

ROOT = Path(__file__).resolve().parent


def render_profile(config: dict, worktree: Path) -> str:
    if set(config) != {"modules"} or not isinstance(config["modules"], list):
        raise ValueError("Expected a sequence of [[modules]] blocks.")
    sections = []
    values = {kind: [] for kind in MODULES}
    for index, block in enumerate(config["modules"], 1):
        if not isinstance(block, dict) or len(block) != 1:
            raise ValueError(f"Module {index}: specify exactly one of {', '.join(MODULES)}.")
        kind, value = next(iter(block.items()))
        if kind not in MODULES:
            raise ValueError(f"Module {index}: unknown type {kind!r}. Use {', '.join(MODULES)}.")
        try:
            section = MODULES[kind].render(value)
        except ValueError as error:
            raise ValueError(f"Module {index} ({kind}): {error}") from error
        values[kind].append(value)
        if section:
            sections.append(section)

    for kind, module in MODULES.items():
        generate = getattr(module, "generate_assets", None)
        if generate is not None:
            generate(values[kind], worktree)
    return "\n\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path, help="Checkout of the generated branch")
    worktree = parser.parse_args().worktree.resolve()
    if worktree == ROOT or subprocess.check_output(
        ["git", "-C", str(worktree), "branch", "--show-current"], text=True
    ).strip() != "generated":
        parser.error("Use a separate worktree on the generated branch.")
    try:
        with (ROOT / "profile.toml").open("rb") as config:
            readme = render_profile(tomllib.load(config), worktree)
    except ValueError as error:
        parser.error(f"profile.toml: {error}")
    path = ROOT / "README.md"
    if not path.exists() or path.read_text(encoding="utf-8") != readme:
        path.write_text(readme, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
