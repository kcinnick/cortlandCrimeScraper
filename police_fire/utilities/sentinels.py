import re

PLACEHOLDERS = {'n/a', 'na', 'unknown', 'none', 'null', 'not specified', 'not available',
                'not provided', 'unspecified', 'not given', '-', ''}


def clean_placeholder(value):
    """Return None for sentinel strings such as 'N/A' or 'Unknown'; otherwise a stripped string."""
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    stripped = value.strip()
    if stripped.lower().rstrip('.') in PLACEHOLDERS:
        return None
    return stripped
