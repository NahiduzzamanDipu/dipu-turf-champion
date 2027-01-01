from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.parse import urlparse

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def parse_coordinate(raw, *, min_value, max_value, label="Coordinate"):
    """Parse an optional decimal coordinate within [min_value, max_value] at 6 decimal places."""
    text = raw.strip() if isinstance(raw, str) else raw
    if text is None or text == "":
        return None
    if isinstance(text, bool):
        raise ValueError(f"Enter a valid {label}.")
    try:
        value = Decimal(str(text))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Enter a valid {label}.") from exc
    if not value.is_finite() or value < Decimal(min_value) or value > Decimal(max_value):
        raise ValueError(f"{label} must be between {min_value} and {max_value}.")
    return value.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def validate_http_url(raw):
    """Validate an optional HTTP(S) URL and reject unsafe schemes like javascript:."""
    text = (raw or "").strip()
    if not text:
        return ""
    parsed = urlparse(text)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Enter a valid http:// or https:// URL.")
    return text


def parse_bounded_int(raw, *, default=None, min_value=None, max_value=None, label="value"):
    """Parse an integer from form input within optional inclusive bounds."""
    if isinstance(raw, bool):
        raise ValueError(f"Enter a valid {label}.")
    text = raw.strip() if isinstance(raw, str) else raw
    if text is None or text == "":
        if default is None:
            raise ValueError(f"Enter a valid {label}.")
        value = default
    else:
        try:
            value = int(text)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Enter a valid {label}.") from exc
    if min_value is not None and value < min_value:
        if max_value is not None:
            raise ValueError(f"{label} must be between {min_value} and {max_value}.")
        raise ValueError(f"{label} must be at least {min_value}.")
    if max_value is not None and value > max_value:
        if min_value is not None:
            raise ValueError(f"{label} must be between {min_value} and {max_value}.")
        raise ValueError(f"{label} must be at most {max_value}.")
    return value


def parse_positive_int(raw, label="ID"):
    """Parse a strictly positive integer identifier."""
    return parse_bounded_int(raw, min_value=1, label=label)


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
