"""Clean placeholder values, multi-accused names, and implausible incident dates.

Dry-run by default (everything is rolled back); --apply commits. Every change is
written to an audit CSV under downloads/cleanup/ so it can be reviewed or reversed.

Steps: placeholders (#150) -> names (#149) -> dates (#151).
"""
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import inspect

from database import get_database_session
from models.charges import Charges
from models.incident import Incident
from models.incident_location import IncidentLocation
from police_fire.utilities.accused_names import align, split_accused
from police_fire.utilities.incident_dates import infer_incident_date, sanitize_incident_date
from police_fire.utilities.sentinels import clean_placeholder


class Audit:
    def __init__(self):
        self.rows = []

    def log(self, step, incident_id, field, old, new):
        self.rows.append((step, incident_id, field, old, new))

    def write(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(['step', 'incident_id', 'field', 'old', 'new'])
            writer.writerows(self.rows)


def clean_placeholders(session, audit):
    counts = {'incident_location': 0, 'accused_age': 0, 'accused_location': 0, 'location_rows_removed': 0}
    for incident in session.query(Incident).order_by(Incident.id):
        for field in ('incident_location', 'accused_age', 'accused_location'):
            old = getattr(incident, field)
            if old is not None and clean_placeholder(old) is None:
                audit.log('placeholders', incident.id, field, old, None)
                setattr(incident, field, None)
                counts[field] += 1
    session.flush()
    for location in session.query(IncidentLocation).all():
        if clean_placeholder(location.location_text) is None:
            session.query(Incident).filter_by(incident_location_id=location.id).update(
                {'incident_location_id': None})
            session.delete(location)
            counts['location_rows_removed'] += 1
    session.flush()
    return counts


def clone_incident(incident, **overrides):
    values = {column.key: getattr(incident, column.key)
              for column in inspect(Incident).column_attrs if column.key != 'id'}
    values.update(overrides)
    return Incident(**values)


def split_list(value, separator):
    return [item.strip() for item in value.split(separator) if item.strip()] if value else []


def normalize_names(session, audit):
    counts = {'nulled': 0, 'renamed': 0, 'split_incidents': 0, 'new_incidents': 0,
              'charges_moved': 0, 'charges_unmatched': 0}
    for incident in session.query(Incident).order_by(Incident.id).all():
        original = incident.accused_name
        part_count, named = split_accused(original)
        if not named:
            if original is not None:
                audit.log('names', incident.id, 'accused_name', original, None)
                incident.accused_name = None
                counts['nulled'] += 1
            continue
        if part_count == 1 and named[0][1] == original:
            continue

        ages = align(split_list(incident.accused_age, ','), part_count, named) or [None] * len(named)
        raw_locations = split_list(incident.accused_location, ';')
        locations = align(raw_locations, part_count, named)
        if locations is None:
            locations = [incident.accused_location] * len(named)
        people = [(name, ages[i], locations[i]) for i, (_pos, name) in enumerate(named)]
        if len(people) == 1 and len(split_list(incident.accused_age, ',')) == 1:
            people[0] = (people[0][0], incident.accused_age.strip(), people[0][2])

        first_name, first_age, first_location = people[0]
        for field, new in (('accused_name', first_name), ('accused_age', first_age),
                           ('accused_location', first_location)):
            old = getattr(incident, field)
            if old != new:
                audit.log('names', incident.id, field, old, new)
                setattr(incident, field, new)
        counts['renamed' if len(people) == 1 else 'split_incidents'] += 1

        for name, age, location in people[1:]:
            target = session.query(Incident).filter_by(
                accused_name=name, incident_reported_date=incident.incident_reported_date,
                details=incident.details).first()
            if target is None:
                target = clone_incident(incident, accused_name=name, accused_age=age,
                                        accused_location=location)
                session.add(target)
                session.flush()
                audit.log('names', target.id, 'created_from', incident.id, name)
                counts['new_incidents'] += 1
            for charge in session.query(Charges).filter(
                    Charges.incident_id == incident.id, Charges.charged_name.ilike(name)).all():
                audit.log('names', charge.id, 'charges.incident_id', incident.id, target.id)
                charge.incident_id = target.id
                counts['charges_moved'] += 1
        if len(people) > 1:
            counts['charges_unmatched'] += session.query(Charges).filter(
                Charges.incident_id == incident.id, ~Charges.charged_name.ilike(first_name)).count()
    session.flush()
    return counts


def fix_dates(session, audit):
    counts = {'cleared_after_report': 0, 'reresolved_after_report': 0, 'filled_null': 0}
    for incident in session.query(Incident).order_by(Incident.id):
        reported = incident.incident_reported_date
        if reported is None:
            continue
        old = incident.incident_date
        if old is not None and sanitize_incident_date(old, reported) is None:
            new = infer_incident_date(incident.details, incident.legal_actions, reported)
            audit.log('dates', incident.id, 'incident_date', old, new)
            incident.incident_date = new
            counts['reresolved_after_report' if new else 'cleared_after_report'] += 1
        elif old is None:
            new = infer_incident_date(incident.details, incident.legal_actions, reported)
            if new is not None:
                audit.log('dates', incident.id, 'incident_date', None, new)
                incident.incident_date = new
                counts['filled_null'] += 1
    session.flush()
    return counts


STEPS = {'placeholders': clean_placeholders, 'names': normalize_names, 'dates': fix_dates}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--steps', nargs='+', choices=list(STEPS), default=list(STEPS))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(args.environment, create_tables=False)
    audit = Audit()
    try:
        for step in args.steps:
            print(step, STEPS[step](session, audit))
        path = Path('downloads/cleanup') / f'{datetime.now():%Y%m%d-%H%M%S}-{"apply" if args.apply else "preview"}.csv'
        audit.write(path)
        print(f'{len(audit.rows)} changes logged to {path}')
        if args.apply:
            session.commit()
            print('COMMITTED')
        else:
            session.rollback()
            print('DRY RUN (rolled back). Re-run with --apply.')
    finally:
        session.close()
        engine.dispose()
    return 0


if __name__ == '__main__':
    sys.exit(main())
