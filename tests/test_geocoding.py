from unittest.mock import Mock

import requests

from models.incident import Incident
from police_fire.maps import get_lat_lng_of_addresses as geocode
from police_fire.test_database import setup_database


def test_get_lat_lng_success(monkeypatch):
    response = Mock()
    response.raise_for_status = Mock()
    response.json.return_value = {
        'status': 'OK',
        'results': [{'geometry': {'location': {'lat': 42.6, 'lng': -76.1}}}],
    }
    monkeypatch.setattr(geocode.requests, 'get', Mock(return_value=response))
    assert geocode.get_lat_lng_of_address('Cortland, New York') == (42.6, -76.1)


def test_get_lat_lng_retries_retryable_status(monkeypatch):
    first = Mock()
    first.raise_for_status = Mock()
    first.json.return_value = {'status': 'OVER_QUERY_LIMIT', 'results': []}
    second = Mock()
    second.raise_for_status = Mock()
    second.json.return_value = {
        'status': 'OK',
        'results': [{'geometry': {'location': {'lat': 42.5, 'lng': -76.0}}}],
    }
    sleep = Mock()
    monkeypatch.setattr(geocode, 'sleep', sleep)
    monkeypatch.setattr(geocode.requests, 'get', Mock(side_effect=[first, second]))
    assert geocode.get_lat_lng_of_address('Main St, Cortland, New York') == (42.5, -76.0)
    sleep.assert_called_once_with(1)


def test_get_lat_lng_returns_none_after_http_errors(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(geocode, 'sleep', Mock())
    monkeypatch.setattr(geocode.requests, 'get', Mock(side_effect=requests.Timeout('timeout')))
    assert geocode.get_lat_lng_of_address('Unknown place', max_attempts=2) == (None, None)
    error_log = (tmp_path / 'get_lat_lng_of_address_errors.txt').read_text(encoding='utf-8')
    assert 'Unknown place' in error_log
    assert 'HTTP_ERROR:Timeout' in error_log


def test_get_incident_location_uses_existing_value(setup_database):
    incident = Incident(incident_location='Existing location', details='N/A')
    assert geocode.get_incident_location(setup_database, incident) == 'Existing location'


def test_get_incident_location_extracts_and_persists_when_missing(setup_database, monkeypatch):
    incident = Incident(details='Some details')
    setup_database.add(incident)
    setup_database.commit()
    monkeypatch.setattr(geocode, 'get_incident_location_from_details', Mock(return_value='Derived location'))
    assert geocode.get_incident_location(setup_database, incident) == 'Derived location'
    setup_database.refresh(incident)
    assert incident.incident_location == 'Derived location'

