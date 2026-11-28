import os
from time import sleep

import requests
from tqdm import tqdm

from database import get_database_session
from models.incident import Incident
from police_fire.utilities.utilities import get_incident_location_from_details


RETRYABLE_GEOCODE_STATUSES = {'OVER_QUERY_LIMIT', 'UNKNOWN_ERROR'}


def _append_geocode_error(address, reason):
    with open('get_lat_lng_of_address_errors.txt', 'a', encoding='utf-8') as handle:
        handle.write(f'{address}\t{reason}\n')


def get_lat_lng_of_address(address, max_attempts=3):
    if not address:
        return None, None
    endpoint = f'https://maps.googleapis.com/maps/api/geocode/json?address={address}&key={os.getenv("GOOGLE_MAPS_API_KEY")}'
    for attempt in range(max_attempts):
        try:
            response = requests.get(endpoint, timeout=30)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as exc:
            if attempt == max_attempts - 1:
                _append_geocode_error(address, f'HTTP_ERROR:{exc.__class__.__name__}')
                return None, None
            sleep(1 + attempt)
            continue

        status = payload.get('status', 'UNKNOWN')
        if status == 'OK' and payload.get('results'):
            location = payload['results'][0].get('geometry', {}).get('location', {})
            return location.get('lat'), location.get('lng')
        if status in RETRYABLE_GEOCODE_STATUSES and attempt < max_attempts - 1:
            sleep(1 + attempt)
            continue
        _append_geocode_error(address, status)
        return None, None
    _append_geocode_error(address, 'MAX_ATTEMPTS_EXCEEDED')
    return None, None


def get_incident_location(DBsession, incident):
    if incident.incident_location:
        return incident.incident_location
    else:
        incident_location = get_incident_location_from_details(incident.details)
        if incident_location:
            incident.incident_location = incident_location
            DBsession.add(incident)
            DBsession.commit()
            return incident_location
        else:
            return None


def main():
    with open('get_lat_lng_of_address_errors.txt', 'w', encoding='utf-8') as f:
        f.write('address\treason\n')
    DBsession, engine = get_database_session(environment='prod')
    incidents = DBsession.query(Incident).filter(Incident.incident_location_lat == None,).all()
    for incident in tqdm(incidents):
        incident_location = get_incident_location(DBsession, incident)
        if not incident_location:
            print('No incident location found for incident ' + str(incident.id))
            continue
        if incident_location.strip() == 'N/A':
            continue
        print(incident_location)
        lat_lng = get_lat_lng_of_address(incident_location)
        if lat_lng[0] is not None and lat_lng[1] is not None:
            print(lat_lng)
            incident.incident_location_lat = lat_lng[0]
            incident.incident_location_lng = lat_lng[1]
            DBsession.add(incident)
            DBsession.commit()
            sleep(1)
        else:
            print('No lat/lng found for ' + incident_location)
    return


if __name__ == '__main__':
    main()
