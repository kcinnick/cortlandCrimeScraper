import json
import re
from datetime import date

import pytest

from flask_app.app import app
from models.article import Article
from models.incident import Incident
from models.incident_judgment import IncidentJudgment
from police_fire.test_database import setup_database  # noqa: F401
from police_fire.verification.llm_judge import (
    JudgeError, judge_article, judge_incident, parse_judgment, recommend_verification)
from tests.test_flask_app import client  # noqa: F401

TEXT = 'Pat Doe, 34, of Cortland was charged Tuesday with driving while intoxicated after a stop on Main Street. ' * 2


def reply(**overrides):
    base = {'verdict': 'supported', 'confidence': 0.95,
            'field_checks': {'accused_name': 'correct', 'charges': 'correct',
                             'incident_date': 'unverifiable', 'incident_location': 'correct'},
            'issues': [], 'evidence': 'Pat Doe, 34, of Cortland was charged Tuesday'}
    base.update(overrides)
    return json.dumps(base)


def make_incident(session, **extra):
    article = Article(url='https://cortlandvoice.com/2026/1/a/', content=TEXT, incidents_scraped=True,
                      incidents_verified=False, date_published=date(2026, 1, 7))
    session.add(article)
    session.flush()
    incident = Incident(accused_name='Pat Doe', charges='Driving while intoxicated',
                        incident_reported_date=date(2026, 1, 7), article_id=article.id,
                        cortlandVoiceSource=article.url, **extra)
    session.add(incident)
    session.flush()
    return article, incident


def test_parse_judgment_normalizes_and_rejects():
    parsed = parse_judgment(reply(confidence=7, field_checks={'accused_name': 'bogus'}))
    assert parsed['confidence'] == 1.0
    assert parsed['field_checks']['accused_name'] == 'unverifiable'
    for bad in ('not json', json.dumps({'verdict': 'maybe', 'confidence': 1}),
                json.dumps({'verdict': 'supported', 'confidence': 'high'})):
        with pytest.raises(JudgeError):
            parse_judgment(bad)


def test_judge_incident_downgrades_unquotable_evidence(setup_database):
    _article, incident = make_incident(setup_database)
    ok = judge_incident(incident, TEXT, None, lambda _p: reply())
    assert ok['verdict'] == 'supported'
    fake = judge_incident(incident, TEXT, None, lambda _p: reply(evidence='A quote that is not in the article'))
    assert fake['verdict'] == 'partially_supported'
    assert fake['issues']


def test_judge_incident_refuses_empty_article(setup_database):
    _article, incident = make_incident(setup_database)
    with pytest.raises(JudgeError):
        judge_incident(incident, '', None, lambda _p: reply())


def test_prompt_contains_article_and_incident(setup_database):
    _article, incident = make_incident(setup_database)
    seen = []
    judge_incident(incident, TEXT, None, lambda prompt: seen.append(prompt) or reply())
    assert 'Pat Doe' in seen[0] and 'Main Street' in seen[0]


def test_recommend_requires_all_confident_supported():
    good = {'verdict': 'supported', 'confidence': 0.9}
    assert recommend_verification([good, good])
    assert not recommend_verification([])
    assert not recommend_verification([good, {'verdict': 'supported', 'confidence': 0.5}])
    assert not recommend_verification([good, {'verdict': 'unsupported', 'confidence': 0.99}])


def test_judge_article_stores_latest_per_incident(setup_database):
    article, incident = make_incident(setup_database)
    judge_article(setup_database, article, lambda _p: reply(verdict='unsupported', evidence=''))
    judge_article(setup_database, article, lambda _p: reply())
    rows = setup_database.query(IncidentJudgment).all()
    assert len(rows) == 1 and rows[0].verdict == 'supported' and rows[0].incident_id == incident.id
    assert not setup_database.get(Article, article.id).incidents_verified


def test_judge_article_without_store_writes_nothing(setup_database):
    article, _incident = make_incident(setup_database)
    results = judge_article(setup_database, article, lambda _p: reply(), store=False)
    assert results[0][1]['verdict'] == 'supported'
    assert setup_database.query(IncidentJudgment).count() == 0


def test_judge_route_requires_login_and_stores(client, setup_database):
    article, _incident = make_incident(setup_database)
    setup_database.commit()
    article_id = article.id
    app.config.update(READ_ONLY=False, ADMIN_TOKEN='secret', LLM_QUERY=lambda _p: reply())
    assert client.post(f'/judge-article/{article_id}').status_code == 403

    html = client.get('/admin/login').get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    client.post('/admin/login', data={'token': 'secret', 'csrf_token': token})
    html = client.get(f'/verify-article/{article_id}').get_data(as_text=True)
    token = re.search(r'name="csrf_token" (?:type="hidden" )?value="([^"]+)"', html).group(1)
    assert client.post(f'/judge-article/{article_id}', data={'csrf_token': token}).status_code == 302
    assert setup_database.query(IncidentJudgment).one().verdict == 'supported'
    assert 'supported' in client.get(f'/verify-article/{article_id}').get_data(as_text=True)
