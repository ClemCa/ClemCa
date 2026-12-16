TYPE = "markdown"
Value = str


def render(value: Value) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected a Markdown string.")
    return value.strip("\r\n")
