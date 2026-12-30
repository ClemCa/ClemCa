# ClemProfile

Edit [profile.toml](profile.toml) on `main` to change [my GitHub profile](https://github.com/ClemCa).
GitHub displays the [README on `generated`](https://github.com/ClemCa/ClemCa/blob/generated/README.md),
the default branch. This README documents the builder.

## Publishing

1. A push to `main` that changes the configuration, builder, modules or workflow starts [Refresh profile](.github/workflows/cards.yml).
2. The builder reads `profile.toml`, fetches GitHub metadata and writes the profile README and light and dark SVGs to a separate `generated` worktree.
3. Actions checks the image references and publishes the README and assets in one commit on `generated` if anything changed. Assets referenced by the previous README survive until the next refresh.

The [workflow on `generated`](https://github.com/ClemCa/ClemCa/blob/generated/.github/workflows/cards.yml)
runs the builder on `main` daily at 06:17 UTC. Mondays refresh the full profile.
Other days refresh only recent activity, without rebuilding assets or using `ACTIVITY_TOKEN`.

```sh
gh workflow run cards.yml --ref main                      # Full profile
gh workflow run cards.yml --ref main -f recent_only=true  # Recent activity only
```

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
markdown = "*Session estimates start at 30 minutes and increase for larger commits with multiple items in the title.*"
```

`activity = 90` remains shorthand for `[modules.activity] break = 90`.

| Module | Content |
| --- | --- |
| `markdown` | GitHub-flavored Markdown, including multiline strings |
| `skills` | Named groups of themed badges, optionally collapsed |
| `projects` | Repository cards with configurable columns, width and gap; `headlines` makes selected cards span the full width |
| `recent` | Latest public pushes and pull requests across 1–10 distinct repositories |
| `links` | HTTP, HTTPS or `mailto:` links as text or themed buttons with optional spacing |
| `container` | Nested modules with left, center or right alignment |
| `details` | Collapsible Markdown with a summary |
| `activity` | Monthly coding estimates; set the session break and optional width |

`spacing` controls the gap before a module: `normal` starts a paragraph, `tight` inserts a line break and `inline` inserts a space. The `width` of projects and activity is either pixels or `full`, `half`, `third` or `quarter` of the available column. `gap` sets the horizontal space between elements in pixels; 0 in links keeps the default dot or space separator. In a projects grid, `headlines` lists repositories that take a full row and span every column. The activity `break` is the session cutoff in minutes.

Full-width grids stack on screens up to 640 pixels wide.

Badge groups follow the order in [profile.toml](profile.toml). Labels without icons use text alone.
Icons come from [Devicon](https://github.com/devicons/devicon/tree/v2.18.0/icons)
([MIT](modules/devicon/LICENSE)) and [Simple Icons](https://github.com/simple-icons/simple-icons/blob/bdb4f106a53f2468024038146b41b590200caa87/icons/opencode.svg) (OpenCode, CC0).

`recent = 3` shows the latest push or authored PR per repository, including external PRs.
[GitHub’s public feed](https://docs.github.com/en/rest/activity/events#list-public-events-for-a-user)
covers up to 300 events from the past 30 days, so fewer than three repositories may appear.

## Local preview

Use Python 3.11+ and the GitHub CLI signed in with `gh auth login`.
Run these commands from `main`, using a separate worktree for the generated files:

```sh
git fetch origin
git worktree add ../ClemProfile-preview generated
python profile_builder.py ../ClemProfile-preview
```

Open `README.preview.md` in a Markdown viewer that supports local images. Rerun
the Python command after edits, or append `--recent-only` to refresh just the feed.
The full preview rewrites SVGs in the worktree, so
keep it dedicated to the builder. Only the publishing workflow needs `--publish`.

## Private activity

Without `ACTIVITY_TOKEN`, the chart uses public commits only. To include private
repositories, add a fine-grained token with read-only **Contents** access to the
selected repositories as an environment secret in `profile-activity`. Restrict
that environment to the `main` branch. The scheduler has no access to the secret.

The chart uses non-merge commits on default branches. Session starts count for
30 minutes to six hours, using the larger of two estimates:

- **Title:** 30 minutes per task, allowing one task per 20 added or deleted
  lines, with a minimum of one. Commas followed by whitespace separate tasks
  outside parentheses, brackets or braces. Only the count is retained.
- **Size:** Start at 30 minutes and add 52 minutes per doubling of
  `min(changed lines / 400, changed files / 6)` above one, rounded to five
  minutes. This curve was fitted to a reported four-hour change spanning 6,750
  lines and 108 files. Root commits and changes above 20,000 lines or 150 files
  skip this bonus to reduce the impact of scaffolding and imported assets.

Missing file counts disable both bonuses. Generated files can still inflate
the estimate because GitHub provides aggregate statistics here.

Subsequent intervals count toward the repository of the later commit,
even when switching between public and private projects. Only monthly totals
appear in the chart.

The configured break is the fallback session cutoff. Longer gaps are bridged only
when either the opening estimate above 30 minutes or the calibrated estimate
exceeds half the gap since the last commit across all projects. Both estimates
are capped at 180 minutes for this decision to avoid bridging overnight. A bridged gap
counts once at its actual duration, with no opening credit. For example, a
90-minute title estimate bridges a 113-minute gap but not a three-hour gap.

Calibration uses at least five same-project intervals of 2 minutes
up to the cutoff, with no intervening project switch. Samples within 45 days are
weighted by temporal proximity (14-day half-life); inferred bridges never train
the estimator. It uses a weighted median of minutes per changed line, capped at
four times the typical sample duration and 180 minutes. Empty changes, missing
file counts, and bulk commits over 2,000 lines or 40 files are excluded from
calibration. They can still qualify through the opening estimate.
Commit size is only a rough proxy, not a measurement of hours worked.
