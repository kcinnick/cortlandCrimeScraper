from datetime import date

from models.incident import Incident
from police_fire.utilities.accused_names import align, split_accused
from police_fire.utilities.incident_dates import sanitize_incident_date
from police_fire.utilities.sentinels import clean_placeholder


def test_clean_placeholder():
    assert clean_placeholder('N/A') is None
    assert clean_placeholder(' unknown. ') is None
    assert clean_placeholder('Not specified') is None
    assert clean_placeholder(' 12 Main St ') == '12 Main St'
    assert clean_placeholder(None) is None


def test_incident_stores_placeholders_as_null():
    incident = Incident(incident_location='N/A', accused_age='Unknown', accused_location='N/A')
    assert incident.incident_location is None
    assert incident.accused_age is None
    assert incident.accused_location is None


def test_split_accused_keeps_suffix_and_drops_descriptors():
    count, named = split_accused('John Doe, Jr., Unnamed juvenile, Jody R. Minor')
    assert count == 3
    assert named == [(0, 'John Doe, Jr.'), (2, 'Jody R. Minor')]


def test_split_accused_placeholder_and_descriptor_only():
    assert split_accused('Unknown') == (0, [])
    assert split_accused('16-year-old Groton boy')[1] == []


def test_split_accused_fixes_ocr_initial():
    assert split_accused('Christopher 1. Williams')[1] == [(0, 'Christopher I. Williams')]


def test_align_by_position_or_named_count():
    named = [(0, 'A'), (2, 'C')]
    assert align(['1', '2', '3'], 3, named) == ['1', '3']
    assert align(['1', '3'], 3, named) == ['1', '3']
    assert align(['1'], 3, named) is None


def test_sanitize_incident_date():
    reported = date(2023, 1, 10)
    assert sanitize_incident_date(date(2023, 1, 9), reported) == date(2023, 1, 9)
    assert sanitize_incident_date(date(2023, 10, 2), reported) is None
    assert sanitize_incident_date(None, reported) is None
