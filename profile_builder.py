"""Run `python profile_builder.py <generated-worktree>` with Python 3.11+ and gh signed in."""

import argparse
import re
import subprocess
import tomllib
from pathlib import Path

from modules import MODULES, container, recent
from modules.shared import ASSETS

ROOT = Path(__file__).resolve().parent
SPACING = {"normal": "\n\n", "tight": "<br>", "inline": " "}


def render_blocks(blocks: list[dict], values: dict) -> str:
    sections = []
    for index, block in enumerate(blocks, 1):
        if not isinstance(block, dict) or len(block.keys() - {"spacing"}) != 1:
            raise ValueError(f"Module {index}: specify exactly one of {', '.join(MODULES)}.")
        spacing = block.get("spacing", "normal")
        if not isinstance(spacing, str) or spacing not in SPACING:
            raise ValueError(f"Module {index}: spacing must be one of {', '.join(SPACING)}.")
        kind, = block.keys() - {"spacing"}
        value = block[kind]
        if kind not in MODULES:
            raise ValueError(f"Module {index}: unknown type {kind!r}. Use {', '.join(MODULES)}.")
        try:
            module = MODULES[kind]
            if module is container:
                section = container.render(value, lambda children: render_blocks(children, values))
            else:
                section = module.render(value)
        except ValueError as error:
            raise ValueError(f"Module {index} ({kind}): {error}") from error
        values[kind].append(value)
        if section:
            if sections:
                sections.append(SPACING[spacing])
            sections.append(section)
    return "".join(sections)


def render_profile(config: dict, worktree: Path) -> str:
    if set(config) != {"modules"} or not isinstance(config["modules"], list):
        raise ValueError("Expected a sequence of [[modules]] blocks.")
    values = {kind: [] for kind in MODULES}
    readme = render_blocks(config["modules"], values)
    for kind, module in MODULES.items():
        generate = getattr(module, "generate_assets", None)
        if generate is not None:
            generate(values[kind], worktree)
    return readme + "\n"


def prepare_publish(worktree: Path, previous: str, readme: str) -> None:
    # Keep the live README working until a later refresh can retire its files.
    deleted = subprocess.check_output(
        ["git", "-C", str(worktree), "ls-files", "--deleted", "-z"], text=True
    ).split("\0")
    keep = [path for path in deleted if path and f'{ASSETS}/{path}"' in previous]
    if keep:
        subprocess.run(["git", "-C", str(worktree), "restore", "--", *keep], check=True)
    for path in re.findall(re.escape(ASSETS) + r'/([^"]+\.svg)"', readme):
        asset = worktree / path
        if not asset.is_file() or not asset.stat().st_size:
            raise ValueError(f"Missing generated asset: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path, help="Checkout of the generated branch")
    parser.add_argument("--publish", action="store_true", help="Prepare README.md for the publishing workflow")
    parser.add_argument("--recent-only", action="store_true", help="Update recent contributions in the existing README")
    args = parser.parse_args()
    worktree = args.worktree.resolve()
    if worktree == ROOT or subprocess.check_output(
        ["git", "-C", str(worktree), "branch", "--show-current"], text=True
    ).strip() != "generated":
        parser.error("Use a separate worktree on the generated branch.")
    path = worktree / "README.md" if args.publish else ROOT / "README.preview.md"
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        if args.recent_only:
            if not previous:
                parser.error("Run a full build before --recent-only.")
            readme = recent.refresh(previous)
        else:
            with (ROOT / "profile.toml").open("rb") as config:
                readme = render_profile(tomllib.load(config), worktree)
            if args.publish:
                prepare_publish(worktree, previous, readme)
            else:
                readme = readme.replace(ASSETS + "/", worktree.as_uri() + "/")
    except ValueError as error:
        parser.error(f"profile.toml: {error}")
    if previous != readme:
        path.write_text(readme, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
