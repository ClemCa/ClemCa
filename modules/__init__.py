"""Each module declares its TOML key (TYPE) and input type (Value).

render(value) returns Markdown or raises ValueError for invalid settings.
Optional generate_assets(values, worktree) runs once after all blocks validate.
It receives an empty list when the module is absent so it can remove stale files.
"""

from . import activity, container, details, links, markdown, projects, recent, skills

MODULES = {module.TYPE: module for module in (markdown, projects, links, activity, details, container, skills, recent)}
