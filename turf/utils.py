FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_spreadsheet_cell(value):
    """Neutralize leading spreadsheet formula characters in exported string cells."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return value
    stripped = value.lstrip()
    if value.startswith(FORMULA_PREFIXES) or stripped.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value
