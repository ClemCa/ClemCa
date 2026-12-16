OWNER = "ClemCa"
# Start on github.com so signed-in readers can preview a private profile.
ASSETS = f"https://github.com/{OWNER}/{OWNER}/raw/refs/heads/generated"
THEMES = {
    # Background, border, description, metadata, accent, tint
    "dark": ("#0d1117", "#30363d", "#c9d1d9", "#9198a1", "#ff91c6", "#301b2c"),
    "light": ("#ffffff", "#d1d9e0", "#3d444d", "#59636e", "#b32368", "#fff0f7"),
}
# Named widths are percentages of the available column, not a guessed pixel width.
FRACTIONS = {"full": 100, "half": 50, "third": 100 / 3, "quarter": 25}
GAP = 1.5  # Percentage points reserved for whitespace between inline images.


def width_share(width: int | str, columns: int = 1, gap: int = 0) -> int | str:
    """Resolve a pixel or named width into the share for one of the columns."""
    if isinstance(width, str):
        if width not in FRACTIONS:
            raise ValueError(f"width must be pixels or one of: {', '.join(FRACTIONS)}.")
        reserve = max(GAP, gap / 5)
        return f"{(FRACTIONS[width] - reserve * (columns - 1)) / columns:.2f}%"
    if type(width) is int and 240 <= width <= 1600:
        return (width - gap * (columns - 1)) // columns
    raise ValueError("width must be an integer from 240 to 1600 pixels or a named fraction.")
