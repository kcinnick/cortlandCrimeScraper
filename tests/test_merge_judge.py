import json
from datetime import date

from models.charges import Charges
from models.incident import Incident
from police_fire.test_database import setup_database  # noqa: F401
from police_fire.verification.merge_judge import candidate_pairs, find_and_merge


def add(session, **kw):
    base = dict(accused_name='Pat Doe', charges='DWI', incident_reported_date=date(2026, 1, 7))
    base.update(kw)
    incident = Incident(**base)
    session.add(incident)
    session.flush()
    return incident


def answer(same, confidence=0.97):
    return lambda _prompt: json.dumps({'same_incident': same, 'confidence': confidence, 'reason': 'test'})


def test_candidate_pairs_filters_name_date_and_age():
    a = Incident(id=1, accused_name='Pat  Doe', incident_reported_date=date(2026, 1, 7), accused_age='34')
    b = Incident(id=2, accused_name='pat doe.', incident_reported_date=date(2026, 1, 9), accused_age='34')
    far = Incident(id=3, accused_name='Pat Doe', incident_reported_date=date(2026, 3, 1))
    other_age = Incident(id=4, accused_name='Pat Doe', incident_reported_date=date(2026, 1, 8), accused_age='51')
    other = Incident(id=5, accused_name='Sam Roe', incident_reported_date=date(2026, 1, 7))
    assert [(x.id, y.id) for x, y in candidate_pairs([a, b, far, other_age, other])] == [(1, 2)]


def test_merge_moves_charges_and_fills_blanks(setup_database):
    session = setup_database
    keeper = add(session, cortlandVoiceSource='https://v/1')
    dup = add(session, cortlandStandardSource='https://s/1', details='More detail', incident_location='Main St')
    session.add(Charges(incident_id=dup.id, charge_description='DWI', charged_name='Pat Doe', counts=1))
    session.flush()
    keeper_id, dup_id = keeper.id, dup.id

    rows = find_and_merge(session, answer(True), apply=True)

    assert rows[0][:2] == (keeper_id, dup_id) and rows[0][4] is True
    assert session.query(Incident).filter_by(id=dup_id).first() is None
    kept = session.query(Incident).filter_by(id=keeper_id).one()
    assert (kept.cortlandStandardSource, kept.incident_location, kept.details) == ('https://s/1', 'Main St', 'More detail')
    assert session.query(Charges).filter_by(incident_id=keeper_id).count() == 1


def test_merge_handles_charges_present_on_both(setup_database):
    session = setup_database
    keeper, dup = add(session), add(session, details='x')
    for incident, extra in ((keeper, False), (dup, True)):
        session.add(Charges(incident_id=incident.id, charge_description='DWI', charged_name='Pat Doe', counts=1))
        if extra:
            session.add(Charges(incident_id=incident.id, charge_description='Speeding', charged_name='Pat Doe', counts=1))
    session.flush()
    keeper_id = keeper.id
    find_and_merge(session, answer(True), apply=True)
    assert sorted(c.charge_description for c in session.query(Charges).filter_by(incident_id=keeper_id)) == ['DWI', 'Speeding']


def test_low_confidence_not_same_and_dry_run_do_not_merge(setup_database):
    session = setup_database
    add(session)
    add(session)
    for query, apply in ((answer(True, 0.6), True), (answer(False), True), (answer(True), False)):
        rows = find_and_merge(session, query, apply=apply)
        assert rows[0][4] is False
        assert session.query(Incident).count() == 2
