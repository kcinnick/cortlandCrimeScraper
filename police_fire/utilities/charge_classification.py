"""Deterministic charge classification helpers (no LLM): class enum, degree parsing, inference."""
import re
from collections import Counter, defaultdict

CHARGE_CLASSES = ('felony', 'misdemeanor', 'violation', 'traffic_infraction', 'uncategorized')

_CLASS_ALIASES = {
    'felonies': 'felony', 'misdemeanors': 'misdemeanor', 'violations': 'violation',
    'traffic infraction': 'traffic_infraction', 'traffic infractions': 'traffic_infraction',
    'traffic_infractions': 'traffic_infraction', 'infraction': 'traffic_infraction',
    'infractions': 'traffic_infraction',
}

ORDINAL_DEGREES = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'fifth': 5,
                   'sixth': 6, 'seventh': 7, 'eighth': 8, 'ninth': 9}
_DEGREE = re.compile(r'\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth)[- ]degree\b', re.I)

MIN_SUPPORT = 3
MIN_AGREEMENT = 0.9


def normalize_charge_class(value):
    """Map any stored spelling to the closed set in CHARGE_CLASSES (None stays None)."""
    if value is None:
        return None
    key = value.strip().lower()
    key = _CLASS_ALIASES.get(key, key)
    return key if key in CHARGE_CLASSES else 'uncategorized'


def parse_degree(*texts):
    for text in texts:
        match = _DEGREE.search(text or '')
        if match:
            return ORDINAL_DEGREES[match.group(1).lower()]
    return None


class ClassLookup:
    """Majority class/degree for a crime, learned from rows that are already classified."""

    def __init__(self, charges):
        classes, degrees = defaultdict(Counter), defaultdict(Counter)
        for charge in charges:
            crime = (charge.crime or '').strip().lower()
            if not crime:
                continue
            cls = normalize_charge_class(charge.charge_class)
            if cls and cls != 'uncategorized':
                classes[(crime, charge.degree)][cls] += 1
                classes[(crime, None)][cls] += 1
                if charge.degree is not None:
                    degrees[(crime, cls)][charge.degree] += 1
        self._classes, self._degrees = classes, degrees

    @staticmethod
    def _dominant(counter):
        total = sum(counter.values())
        if total < MIN_SUPPORT:
            return None
        value, count = counter.most_common(1)[0]
        return value if count / total >= MIN_AGREEMENT else None

    def charge_class(self, crime, degree):
        crime = (crime or '').strip().lower()
        if degree is not None:
            found = self._dominant(self._classes.get((crime, degree), Counter()))
            if found:
                return found
        found = self._dominant(self._classes.get((crime, None), Counter()))
        return found

    def degree(self, crime, charge_class):
        crime = (crime or '').strip().lower()
        return self._dominant(self._degrees.get((crime, charge_class), Counter()))
