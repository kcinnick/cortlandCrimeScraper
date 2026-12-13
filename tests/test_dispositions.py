import json
from datetime import date

import pytest

from models.article import Article
from models.incident import Incident
from models.incident_disposition import IncidentDisposition
from police_fire.test_database import setup_database  # noqa: F401
from police_fire.verification.dispositions import (
    DispositionError, extract_from_article, import_csv, parse_dispositions)

TEXT = ('Pat Doe, 34, of Cortland pleaded guilty Monday in Cortland County Court to felony driving while '
        'intoxicated and was sentenced to six months in jail. ') * 2
EVIDENCE = 'Pat Doe, 34, of Cortland pleaded guilty Monday'


def reply(**overrides):
    item = {'accused_name': 'Pat Doe', 'disposition': 'plea', 'disposition_date': '2026-02-02',
            'court': 'Cortland County Court', 'sentence': '6 months jail', 'evidence': EVIDENCE}
    item.update(overrides)
    return lambda _prompt: json.dumps({'dispositions': [item]})


def article(session, content=TEXT, url='https://cortlandvoice.com/2026/2/b/'):
    row = Article(url=url, content=content, incidents_scraped=True,
                  incidents_verified=False, date_published=date(2026, 2, 3))
    session.add(row)
    session.flush()
    return row


def incident(session, name='Pat Doe'):
    row = Incident(accused_name=name, charges='DWI', incident_reported_date=date(2026, 1, 7))
    session.add(row)
    session.flush()
    return row


def test_parse_drops_invalid_and_unquoted_items():
    raw = json.dumps({'dispositions': [
        {'accused_name': 'Pat Doe', 'disposition': 'plea', 'evidence': EVIDENCE},
        {'accused_name': 'Pat Doe', 'disposition': 'bogus', 'evidence': EVIDENCE},
        {'accused_name': 'Pat Doe', 'disposition': 'plea', 'evidence': 'invented quote'}]})
    assert len(parse_dispositions(raw, TEXT)) == 1
    with pytest.raises(DispositionError):
        parse_dispositions('nope', TEXT)


def test_extract_dry_run_then_apply_is_idempotent(setup_database):
    session = setup_database
    inc, art = incident(session), article(session)
    assert extract_from_article(session, art, reply())[0][4] == 'would add'
    assert session.query(IncidentDisposition).count() == 0
    assert extract_from_article(session, art, reply(), apply=True)[0][4] == 'added'
    assert extract_from_article(session, art, reply(), apply=True)[0][4] == 'already recorded'
    saved = session.query(IncidentDisposition).one()
    assert (saved.incident_id, saved.disposition, saved.source) == (inc.id, 'plea', 'article')


def test_extract_skips_ambiguous_unknown_and_non_outcome_articles(setup_database):
    session = setup_database
    art = article(session)
    assert 'no matching' in extract_from_article(session, art, reply(), apply=True)[0][4]
    incident(session)
    incident(session)
    assert 'ambiguous' in extract_from_article(session, art, reply(), apply=True)[0][4]
    calls = []
    boring = article(session, 'The council met on Tuesday to discuss the budget for the coming year at length. ' * 3, 'https://cortlandvoice.com/2026/2/c/')
    assert extract_from_article(session, boring, lambda p: calls.append(p)) == [] and not calls


def test_ambiguous_name_resolved_by_model_only_when_confident(setup_database):
    session = setup_database
    art = article(session)
    first, second = incident(session), incident(session)

    def query(confidence):
        def run(prompt):
            if 'CANDIDATE RECORDS' in prompt:
                return json.dumps({'incident_id': second.id, 'confidence': confidence})
            return reply()(prompt)
        return run

    assert 'ambiguous' in extract_from_article(session, art, query(0.5), apply=True)[0][4]
    assert extract_from_article(session, art, query(0.95), apply=True)[0][3] == second.id
    assert session.query(IncidentDisposition).one().incident_id == second.id and first.id != second.id


def test_import_csv_validates_rows(setup_database, tmp_path):
    session = setup_database
    inc = incident(session)
    path = tmp_path / 'o.csv'
    path.write_text('incident_id,disposition,disposition_date,court,sentence,notes,source_url\n'
                    f'{inc.id},dismissed,2026-03-01,Town Court,,,\n'
                    f'{inc.id},bogus,,,,,\n99999,plea,,,,,\n', encoding='utf-8')
    assert [r[3] for r in import_csv(session, path)] == ['would add', 'invalid disposition', 'unknown incident']
    assert session.query(IncidentDisposition).count() == 0
    import_csv(session, path, apply=True)
    assert session.query(IncidentDisposition).one().disposition == 'dismissed'
