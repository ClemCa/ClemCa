# ClemProfile

Edit [profile.toml](profile.toml) on `main` to change [my GitHub profile](https://github.com/ClemCa).
GitHub displays the [README on `generated`](https://github.com/ClemCa/ClemCa/blob/generated/README.md),
the default branch. This README documents the builder.

## Publishing

1. A push to `main` that changes the configuration, builder, modules or workflow starts [Refresh profile](.github/workflows/cards.yml).
2. The builder reads `profile.toml`, fetches GitHub metadata and writes the profile README and light and dark SVGs to a separate `generated` worktree.
3. Actions checks the image references and publishes the README and assets in one commit on `generated` if anything changed. Assets referenced by the previous README survive until the next refresh.

GitHub runs schedules on the default branch. Every Monday at 06:17 UTC, the
[workflow on `generated`](https://github.com/ClemCa/ClemCa/blob/generated/.github/workflows/cards.yml)
dispatches the builder on `main`. To refresh manually, run `gh workflow run cards.yml --ref main`.

## Editing the profile

After cloning, run `git switch main`. Add `[[modules]]` blocks in display order.
The [schema](profile.schema.json) provides autocomplete in editors with TOML schema support.

```toml
[[modules]]
[modules.activity]
break = 90
width = "full"

[[modules]]
spacing = "tight"
markdown = "*The first commit of each session counts as 30 minutes.*"
```

`activity = 90` remains shorthand for `[modules.activity] break = 90`.

| Module | Content |
| --- | --- |
| `markdown` | GitHub-flavored Markdown, including multiline strings |
| `projects` | Repository cards with configurable columns, width and gap; `headlines` makes selected cards span the full width |
| `links` | Text links or themed buttons with optional spacing |
| `container` | Nested modules with left, center or right alignment |
| `details` | Collapsible Markdown with a summary |
| `activity` | Monthly coding estimates; set the session break and optional width |

`spacing` controls the gap before a module: `normal` starts a paragraph, `tight` inserts a line break and `inline` inserts a space. The `width` of projects and activity is either pixels or `full`, `half`, `third` or `quarter` of the available column. `gap` sets the horizontal space between elements in pixels; 0 in links keeps the default dot or space separator. In a projects grid, `headlines` lists repositories that take a full row and span every column. The activity `break` is the session cutoff in minutes.

## Local preview

Use Python 3.11+ and the GitHub CLI signed in with `gh auth login`.
Run these commands from `main`, using a separate worktree for the generated files:

```sh
git fetch origin
git worktree add ../ClemProfile-preview generated
python profile_builder.py ../ClemProfile-preview
```

Open `README.preview.md` in a Markdown viewer that supports local images. Rerun
the Python command after edits. The preview rewrites SVGs in the worktree, so
keep it dedicated to the builder. Only the publishing workflow needs `--publish`.

## Private activity

Without `ACTIVITY_TOKEN`, the chart uses public commits only. To include private
repositories, add a fine-grained token with read-only **Contents** access to the
selected repositories as an environment secret in `profile-activity`. Restrict
that environment to the `main` branch. The scheduler has no access to the secret.

The chart uses non-merge commits on default branches. Each session starts with
30 minutes. Subsequent intervals count toward the repository of the later commit,
even when switching between public and private projects. Only monthly totals
appear in the chart.

The configured break is the fallback session cutoff. Longer gaps are bridged only
when estimated work exceeds half the entire gap since the last commit across
all projects. Calibration uses at least five same-project intervals of 2 minutes
up to the cutoff, with no intervening project switch. Samples within 45 days are
weighted by temporal proximity (14-day half-life); inferred bridges never train
the estimator. It uses a weighted median of minutes per changed line, capped at
four times the typical sample duration and 180 minutes. Empty changes, missing
file counts, and bulk commits over 2,000 lines or 40 files fall back to the cutoff.
Commit size is only a rough proxy, not a measurement of hours worked.
