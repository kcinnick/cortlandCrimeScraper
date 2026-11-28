from models.incident import Incident
from models.incident_location import IncidentLocation
from police_fire.data_normalization.backfill_incident_locations import (
    backfill_locations,
    normalize_location_text,
)
from police_fire.test_database import setup_database


def test_normalize_location_text():
    assert normalize_location_text('  Main   St  ') == 'main st'
    assert normalize_location_text('') is None
    assert normalize_location_text(None) is None


def test_backfill_preview_does_not_write(setup_database):
    setup_database.add_all([
        Incident(incident_location='Main St', incident_location_lat='42.1', incident_location_lng='-76.2'),
        Incident(incident_location='Main St', incident_location_lat='42.1', incident_location_lng='-76.2'),
    ])
    setup_database.commit()

    preview = backfill_locations(setup_database, apply=False)

    assert preview['created_locations'] == 1
    assert preview['linked_incidents'] == 0
    assert len(preview['updates']) == 2
    assert setup_database.query(IncidentLocation).count() == 0
    assert setup_database.query(Incident).filter(Incident.incident_location_id.is_not(None)).count() == 0


def test_backfill_apply_is_idempotent(setup_database):
    setup_database.add_all([
        Incident(incident_location='Main St', incident_location_lat='42.1', incident_location_lng='-76.2'),
        Incident(incident_location='Main St', incident_location_lat='42.1', incident_location_lng='-76.2'),
        Incident(incident_location='Court St', incident_location_lat='42.6', incident_location_lng='-76.1'),
        Incident(incident_location=None),
    ])
    setup_database.commit()

    first = backfill_locations(setup_database, apply=True)
    second = backfill_locations(setup_database, apply=True)

    assert first['created_locations'] == 2
    assert first['linked_incidents'] == 3
    assert setup_database.query(IncidentLocation).count() == 2
    assert setup_database.query(Incident).filter(Incident.incident_location_id.is_not(None)).count() == 3

    assert second['created_locations'] == 0
    assert second['linked_incidents'] == 0
    assert second['updates'] == []

