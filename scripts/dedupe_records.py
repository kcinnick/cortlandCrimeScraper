"""Merge duplicate incidents and charges (keep the lowest id). Dry-run by default.

Incidents are duplicates when they share accused name, reported date and charges, and
their details match after stripping punctuation/case (PDF OCR variants differ only in
punctuation). Charges are duplicates when incident, description, charged name and
counts match. Missing source/article/location fields on the keeper are filled from the
removed rows, and removed rows are logged to downloads/cleanup/.
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from database import get_database_session
from models.charges import Charges
from models.incident import Incident

MERGE_FIELDS = ('article_id', 'cortlandStandardSource', 'cortlandVoiceSource', 'cortlandCountySheriffSource',
                'incident_location_id', 'incident_location', 'incident_location_lat', 'incident_location_lng',
                'incident_date', 'accused_age', 'accused_location', 'legal_actions')


def details_key(details):
    return re.sub(r'[^a-z0-9]', '', (details or '').lower())[:60]


def incident_key(incident):
    return (incident.accused_name or '', incident.incident_reported_date,
            incident.charges or '', details_key(incident.details))


def charge_key(charge):
    return (charge.incident_id, charge.charge_description, charge.charged_name or '', charge.counts or 0)


def groups(rows, key):
    found = defaultdict(list)
    for row in rows:
        found[key(row)].append(row)
    return [sorted(rows, key=lambda r: r.id) for rows in found.values() if len(rows) > 1]


def dedupe_charges(session, log, incident_ids=None):
    query = session.query(Charges)
    if incident_ids is not None:
        query = query.filter(Charges.incident_id.in_(incident_ids))
    removed = 0
    for keeper, *extras in groups(query.all(), charge_key):
        for extra in extras:
            note = '' if (extra.charge_class, extra.degree) == (keeper.charge_class, keeper.degree) \
                else f'class/degree differed: kept {keeper.charge_class}/{keeper.degree}, removed {extra.charge_class}/{extra.degree}'
            log.append(('charge', extra.id, keeper.id, note))
            session.delete(extra)
            removed += 1
    session.flush()
    return removed


def dedupe_incidents(session, log):
    removed = 0
    touched = set()
    incidents = session.query(Incident).filter(Incident.incident_reported_date.isnot(None),
                                                Incident.accused_name.isnot(None)).all()
    for keeper, *extras in groups(incidents, incident_key):
        touched.add(keeper.id)
        for extra in extras:
            for field in MERGE_FIELDS:
                if getattr(keeper, field) is None and getattr(extra, field) is not None:
                    setattr(keeper, field, getattr(extra, field))
            session.query(Charges).filter_by(incident_id=extra.id).update({'incident_id': keeper.id})
            log.append(('incident', extra.id, keeper.id, extra.accused_name))
            session.delete(extra)
            removed += 1
    session.flush()
    return removed, touched


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(args.environment, create_tables=False)
    log = []
    try:
        incidents_removed, touched = dedupe_incidents(session, log)
        charges_removed = dedupe_charges(session, log)
        print({'incidents_removed': incidents_removed, 'charges_removed': charges_removed})
        path = Path('downloads/cleanup') / f'{datetime.now():%Y%m%d-%H%M%S}-dedupe-{"apply" if args.apply else "preview"}.csv'
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(['kind', 'removed_id', 'kept_id', 'note'])
            writer.writerows(log)
        print(f'{len(log)} removals logged to {path}')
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
