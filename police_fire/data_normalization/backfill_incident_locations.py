"""Backfill Incident.incident_location_id from existing location text/lat/lng fields."""
import argparse
from collections import defaultdict

from database import get_database_session
from models.incident import Incident
from models.incident_location import IncidentLocation
from police_fire.utilities.sentinels import clean_placeholder


def normalize_location_text(value):
    if value is None:
        return None
    normalized = ' '.join(value.split()).strip().lower()
    return normalized or None


def get_or_create_location(session, text, latitude, longitude):
    text = clean_placeholder(text)
    normalized = normalize_location_text(text)
    if normalized is None:
        return None, False
    existing = session.query(IncidentLocation).filter_by(
        location_text_normalized=normalized).first()
    if existing:
        if existing.latitude is None and latitude is not None:
            existing.latitude, existing.longitude = latitude, longitude
        return existing, False
    location = IncidentLocation(
        location_text=text.strip(),
        location_text_normalized=normalized,
        latitude=latitude,
        longitude=longitude,
    )
    session.add(location)
    session.flush()
    return location, True


def backfill_locations(session, apply=False):
    incidents = session.query(Incident).order_by(Incident.id.asc()).all()
    grouped = defaultdict(list)
    for incident in incidents:
        if incident.incident_location_id is not None:
            continue
        normalized = normalize_location_text(incident.incident_location)
        if normalized is None:
            continue
        key = (incident.incident_location.strip(), normalized,
               incident.incident_location_lat, incident.incident_location_lng)
        grouped[key].append(incident)

    created = linked = 0
    updates = []
    for (text, _normalized, latitude, longitude), rows in grouped.items():
        location, created_now = get_or_create_location(session, text, latitude, longitude)
        if location is None:
            continue
        if created_now:
            created += 1
        for incident in rows:
            updates.append({'incident_id': incident.id, 'location_id': location.id})
            if apply:
                incident.incident_location_id = location.id
                linked += 1

    if apply:
        session.commit()
    else:
        session.rollback()
    return {'created_locations': created, 'linked_incidents': linked, 'updates': updates}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--environment', choices=['development', 'test', 'production'], default='development')
    parser.add_argument('--apply', action='store_true', help='Write incident_location_id links to the database')
    args = parser.parse_args(argv)

    session, engine = get_database_session(args.environment, create_tables=False)
    try:
        result = backfill_locations(session, apply=args.apply)
        print({
            'created_locations': result['created_locations'],
            'linked_incidents': result['linked_incidents'],
            'planned_updates': len(result['updates']),
            'mode': 'apply' if args.apply else 'preview',
        })
    finally:
        session.close()
        engine.dispose()


if __name__ == '__main__':
    main()

