from models.incident import Incident
from police_fire.data_normalization.normalize_incident_locations import (
    main,
    normalize_incident_location,
)
from police_fire.test_database import setup_database


def test_main(setup_database, monkeypatch):
    # test set up
    fake_incident = Incident(
        accused_name='Test',
        incident_location='Lansing'
    )

    DBsession = setup_database
    DBsession.add(fake_incident)
    DBsession.commit()

    monkeypatch.setattr(
        'police_fire.data_normalization.normalize_incident_locations.get_database_session',
        lambda environment: (DBsession, DBsession.bind),
    )
    updated = main(environment='test')

    # test
    incident = DBsession.query(Incident).filter(
        Incident.accused_name == 'Test',
    ).first()
    assert incident.incident_location == 'Lansing, New York'
    assert updated == 1


def test_normalize_incident_location_handles_noise_and_unknowns():
    assert normalize_incident_location('The incident took place at Dryden.') == 'Dryden, New York'
    assert normalize_incident_location("I'm sorry, I cannot determine this") == 'N/A'
    assert normalize_incident_location('  ') is None
    assert normalize_incident_location(None) is None
