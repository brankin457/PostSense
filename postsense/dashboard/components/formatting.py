def format_number(value):
    """
    Format a numeric value with thousands separators.

    Returns an em dash when the value is missing
    or cannot be converted to an integer.
    """

    if value is None:
        return "—"

    try:
        return f"{int(value):,}"

    except (TypeError, ValueError):
        return "—"