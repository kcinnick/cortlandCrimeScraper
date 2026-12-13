from datetime import date

from models.charges import Charges
from models.incident import Incident
from police_fire.test_database import setup_database
from scripts.dedupe_records import dedupe_charges, dedupe_incidents


def make(session, name, details, **extra):
    incident = Incident(accused_name=name, incident_reported_date=date(2021, 6, 2),
                        charges='DWI', details=details, **extra)
    session.add(incident)
    session.flush()
    return incident


def test_dedupe_merges_ocr_variant_and_keeps_distinct_details(setup_database):
    session = setup_database
    keeper = make(session, 'Pat Doe', 'Sheriff\'s officers stopped a car')
    dupe = make(session, 'Pat Doe', 'Sheriff\u00bfs officers stopped a car', cortlandVoiceSource='v')
    other = make(session, 'Pat Doe', 'A different event entirely')
    session.add_all([Charges(incident_id=keeper.id, charge_description='DWI', counts=1),
                     Charges(incident_id=dupe.id, charge_description='DWI', counts=1)])
    session.flush()
    log = []
    removed, _ = dedupe_incidents(session, log)
    assert removed == 1
    assert dedupe_charges(session, log) == 1
    session.flush()
    remaining = {i.id for i in session.query(Incident)}
    assert remaining == {keeper.id, other.id}
    assert keeper.cortlandVoiceSource == 'v'
    assert session.query(Charges).count() == 1
    assert dedupe_incidents(session, [])[0] == 0
