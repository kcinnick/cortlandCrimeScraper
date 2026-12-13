"""Standardize charge names/categories and collapse duplicate charge rows."""

import argparse
import json
import re

from database import get_database_session
from models.charges import Charges
from police_fire.cortland_standard.scrape_charges_from_incidents import rename_charge_description
from police_fire.utilities.charge_classification import ClassLookup, normalize_charge_class, parse_degree


CATEGORY_RULES = [
    (re.compile(r'\b(dwi|dui|intoxicated|blood-?alcohol|interlock|breath test|ability impaired|impaired by|chemical (screening )?test|leandra|open container|consumption of alcohol)\b', re.I), 'DUI/DWI'),
    (re.compile(r'\b(weapon|firearm|gun|ammo|ammunition)\b', re.I), 'Weapons Charges'),
    (re.compile(r'\b(stolen property|theft|larceny|stolen|burglary|robbery|forged|forgery|fraud|defraud|falsifying|identity)\b', re.I), 'Theft Charges'),
    (re.compile(r'\b(possession|controlled substance|meth|methamphetamine|drugs?|marijuana|cannabis|narcotics?|paraphernalia|hypodermic|synthetic)\b', re.I), 'Drug Charges'),
    (re.compile(r'\b(harassment|assault|menacing|sex|sexual|rape|endangering|endangerment|forcible touching|strangulation|family offense|stalking|kidnapping|imprisonment|murder|manslaughter|abuse|obstruction of breathing|threat)\b', re.I), 'Violent/Sexual Offenses'),
    (re.compile(r'\b(mischief|trespass|arson|graffiti|tampering|damage)\b', re.I), 'Property Offenses'),
    (re.compile(r'\b(traffic|speed|speeding|signal|lane|license plate|plate lamps?|tail lamp|headlight|registration|registered|inspection|inspected|insurance|unlicensed|license|motor vehicle|driving|driver|reckless driving|keep right|stop sign|red light|turn|one-way|windshield|out of class|seat ?belt|cell ?phone|leaving the scene|hazard markings|view obstructed)\b', re.I), 'Traffic Violations'),
    (re.compile(r'\b(obstruction|obstructing|contempt|warrant|fleeing|evading|false|impersonation|resisting arrest|disorderly|bail|failure to appear|ordinance|loitering|noise|barking|conspiracy)\b', re.I), 'Obstruction/Compliance'),
]

CATEGORY_DEFAULTS = {
    'felony': 'Serious Criminal Charges',
    'misdemeanor': 'Criminal Charges',
    'violation': 'Violations',
    'traffic_infraction': 'Traffic Violations',
}

LIFECYCLE_PATTERNS = [
    (re.compile(r'\b(arrest(ed)?|taken into custody|booked)\b', re.I), 'arrested'),
    (re.compile(r'\b(charged?|indicted|arraigned?)\b', re.I), 'charged'),
    (re.compile(r'\b(pled|plea|pleaded|guilty plea|admitted)\b', re.I), 'pleaded'),
    (re.compile(r'\b(convict(ed|ion)?|found guilty|sentenced)\b', re.I), 'convicted'),
    (re.compile(r'\b(dismissed|acquitted|not guilty|dropped)\b', re.I), 'dismissed'),
]

LIFECYCLE_RANK = {
    'unknown': 0,
    'arrested': 1,
    'charged': 2,
    'pleaded': 3,
    'convicted': 4,
    'dismissed': 4,
}


def _normalize_spaces(value):
    return ' '.join((value or '').replace('\n', ' ').replace('\r', ' ').split())


def standardize_charge_name(value):
    normalized = _normalize_spaces(value)
    if not normalized:
        return normalized
    normalized = normalized.rstrip('.,;:')
    normalized = rename_charge_description(normalized)
    normalized = _normalize_spaces(normalized)
    if not normalized:
        return normalized
    return normalized[0].upper() + normalized[1:]


def infer_charge_category(crime, charge_class):
    for pattern, category in CATEGORY_RULES:
        if pattern.search(crime):
            return category
    return CATEGORY_DEFAULTS.get(normalize_charge_class(charge_class) or '', 'Other')


def infer_lifecycle_state(*values):
    text = _normalize_spaces(' '.join(v for v in values if v))
    for pattern, state in LIFECYCLE_PATTERNS:
        if pattern.search(text):
            return state
    return 'unknown'


def _stable_charge_fingerprint(charge):
    source = standardize_charge_name(charge.crime or charge.charge_description or '')
    source = source.lower()
    source = re.sub(r'\b(arrest(ed)?|charged?|indicted|arraigned?|pled|plea|pleaded|convict(ed|ion)?|found guilty|sentenced|dismissed|acquitted|not guilty|dropped)\b', ' ', source)
    source = re.sub(r'[^a-z0-9 ]+', ' ', source)
    return _normalize_spaces(source)


def _has_terminal_conflict(first_state, second_state):
    return {first_state, second_state} == {'convicted', 'dismissed'}


def _dedup_key(charge):
    return (
        charge.incident_id,
        (charge.charged_name or '').strip().lower(),
        _stable_charge_fingerprint(charge),
        (charge.charge_class or '').strip().lower(),
        charge.degree,
        charge.counts,
    )


def standardize_charges(session, apply=False, limit=None):
    query = session.query(Charges).order_by(Charges.id.asc())
    if limit is not None:
        query = query.limit(limit)
    charges = query.all()
    lookup = ClassLookup(session.query(Charges).all())

    updated_names = 0
    updated_categories = 0
    reclassified = {'class_normalized': 0, 'class_inferred': 0, 'degree_parsed': 0, 'degree_inferred': 0}
    duplicate_ids = []
    lifecycle_counts = {state: 0 for state in LIFECYCLE_RANK}
    lifecycle_promotions = 0
    conflict_ids = []
    seen = {}

    for charge in charges:
        canonical = standardize_charge_name(charge.crime or charge.charge_description or '')
        if canonical and canonical != charge.crime:
            updated_names += 1
            if apply:
                charge.crime = canonical

        new_class = normalize_charge_class(charge.charge_class)
        if new_class != charge.charge_class:
            reclassified['class_normalized'] += 1
        new_degree = charge.degree
        if new_degree is None:
            new_degree = parse_degree(charge.charge_description, charge.crime)
            if new_degree is not None:
                reclassified['degree_parsed'] += 1
        if new_class in (None, 'uncategorized'):
            inferred = lookup.charge_class(canonical or charge.crime, new_degree)
            if inferred:
                new_class = inferred
                reclassified['class_inferred'] += 1
        if new_degree is None and new_class == 'felony':
            new_degree = lookup.degree(canonical or charge.crime, new_class)
            if new_degree is not None:
                reclassified['degree_inferred'] += 1
        if apply:
            charge.charge_class, charge.degree = new_class, new_degree

        canonical_category = infer_charge_category(charge.crime or canonical or '', new_class)
        if canonical_category != (charge.category or ''):
            updated_categories += 1
            if apply:
                charge.category = canonical_category

        state = infer_lifecycle_state(charge.charge_description, charge.crime)
        lifecycle_counts[state] += 1

        key = _dedup_key(charge)
        first = seen.get(key)
        if first is None:
            seen[key] = charge
        else:
            first_state = infer_lifecycle_state(first.charge_description, first.crime)
            if _has_terminal_conflict(first_state, state):
                conflict_ids.append(charge.id)
                continue

            first_rank = LIFECYCLE_RANK[first_state]
            current_rank = LIFECYCLE_RANK[state]
            if current_rank > first_rank:
                lifecycle_promotions += 1
                if apply:
                    first.charge_description = charge.charge_description
                    first.crime = charge.crime
                    first.category = charge.category

            duplicate_ids.append(charge.id)
            if apply:
                session.delete(charge)

    if apply:
        session.commit()

    return {
        'scanned': len(charges),
        'updated_names': updated_names,
        'updated_categories': updated_categories,
        'reclassified': reclassified,
        'lifecycle_counts': lifecycle_counts,
        'lifecycle_promotions': lifecycle_promotions,
        'duplicates_found': len(duplicate_ids),
        'duplicate_ids': duplicate_ids,
        'conflicts_kept': len(conflict_ids),
        'conflict_ids': conflict_ids,
        'apply': apply,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', choices=['development', 'test', 'production', 'dev', 'prod'], default='development')
    parser.add_argument('--apply', action='store_true', help='Write standardized names/categories and delete duplicates')
    parser.add_argument('--limit', type=int, help='Optionally limit scanned rows for bounded runs')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(environment=args.environment, create_tables=False)
    try:
        report = standardize_charges(session, apply=args.apply, limit=args.limit)
        print(json.dumps(report, indent=2))
    finally:
        session.close()
        engine.dispose()


if __name__ == '__main__':
    main()

