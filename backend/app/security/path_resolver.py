def resolve_module(
    path: str,
) -> str | None:

    parts = [
        part
        for part in path.split("/")
        if part
    ]

    if (
        len(parts) < 2
        or parts[0] != "api"
    ):
        return None

    return parts[1]
