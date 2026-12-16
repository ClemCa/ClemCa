from html import escape

TYPE = "links"
Value = dict[str, str]


def render(value: Value) -> str:
    if not isinstance(value, dict) or not all(
        isinstance(url, str) and url.startswith(("https://", "http://")) for url in value.values()
    ):
        raise ValueError("Expected labels mapped to HTTP or HTTPS URLs.")
    return " · ".join(f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in value.items())
