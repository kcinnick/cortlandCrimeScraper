from tqdm import tqdm

from database import get_database_session
from models.incident import Incident


UNKNOWN_LOCATION_PATTERNS = (
    'the text',
    "i'm sorry",
    ' ai ',
)

KNOWN_LOCALITY_SUFFIXES = (
    'Homer',
    'Cortland',
    'Cortlandville',
    'Lansing',
    'Dryden',
    'Ithaca',
    'Cortland County',
)


def remove_trailing_periods(value):
    if value is None:
        return None
    return value.rstrip('.')


def normalize_incident_location(value):
    if value is None:
        return None
    cleaned = ' '.join(value.split()).strip()
    cleaned = remove_trailing_periods(cleaned)
    if not cleaned:
        return None

    lowered = cleaned.lower()
    if any(token in lowered for token in UNKNOWN_LOCATION_PATTERNS):
        return 'N/A'
    if cleaned.startswith('The incident took place at '):
        cleaned = cleaned.replace('The incident took place at ', '', 1).strip()

    if ',' not in cleaned and cleaned in KNOWN_LOCALITY_SUFFIXES:
        cleaned = f'{cleaned}, New York'
    return cleaned


def normalize_record(incident):
    incident.accused_location = remove_trailing_periods(incident.accused_location)
    incident.incident_location = normalize_incident_location(incident.incident_location)
    return incident


def main(environment='prod'):
    dbSession, _engine = get_database_session(environment=environment)
    all_incident_records = []
    all_incident_records.extend(dbSession.query(Incident).all())
    updated = 0
    for incident in tqdm(all_incident_records):
        before_accused = incident.accused_location
        before_location = incident.incident_location
        incident = normalize_record(incident)
        if before_accused != incident.accused_location or before_location != incident.incident_location:
            updated += 1
        dbSession.add(incident)
    dbSession.commit()
    return updated


if __name__ == '__main__':
    main()
