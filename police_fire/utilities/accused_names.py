"""Parse the free-text accused field into individual named accused people."""
import re

from police_fire.utilities.sentinels import clean_placeholder

SUFFIXES = {'jr', 'jr.', 'sr', 'sr.', 'ii', 'iii', 'iv', 'v'}
DESCRIPTOR = re.compile(
    r'^(?:an?|two|three|four|five)\s|^(?:unnamed|unknown)\b|\b\d{1,2}[- ]?year[- ]?olds?\b'
    r'|\bjuveniles?\b|\bteens?\s*\d*$|\bsuspects?\s*\d*$|^\d{1,2}$', re.IGNORECASE)


def is_descriptor(part):
    return bool(DESCRIPTOR.search(part.strip()))


def fix_ocr_initial(name):
    # "Christopher 1. Williams": a digit read where a middle initial belongs
    return re.sub(r'(?<=\s)1\.(?=\s)', 'I.', name)


def split_accused(value):
    """Return (part_count, named) where named is [(position, name)] for real names only.

    Suffix fragments such as ``Jr.`` are re-attached to the previous name, and
    descriptors ("16-year-old boy", "Unnamed juvenile") are dropped.
    """
    value = clean_placeholder(value)
    if value is None:
        return 0, []
    parts = []
    for piece in (p.strip() for p in value.split(',')):
        if not piece:
            continue
        if piece.lower() in SUFFIXES and parts:
            parts[-1] = f'{parts[-1]}, {piece}'
        else:
            parts.append(piece)
    named = [(i, fix_ocr_initial(p)) for i, p in enumerate(parts) if not is_descriptor(p)]
    return len(parts), named


def align(values, part_count, named):
    """Pick the entries of a comma/semicolon-separated field belonging to each named accused."""
    if len(values) == part_count:
        return [values[position] for position, _name in named]
    if len(values) == len(named):
        return list(values)
    return None
