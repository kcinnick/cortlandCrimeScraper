"""LLM judge: does the source article support an extracted incident? Recommends only; never verifies."""
import json
import os
from datetime import datetime

from sqlalchemy import or_

from models.incident import Incident
from models.incident_judgment import IncidentJudgment

VERDICTS = ('supported', 'partially_supported', 'unsupported')
FIELD_STATES = ('correct', 'incorrect', 'unverifiable')
FIELDS = ('accused_name', 'charges', 'incident_date', 'incident_location')
MAX_ARTICLE_CHARS = 12000
MIN_ARTICLE_CHARS = 80
AUTO_RECOMMEND_CONFIDENCE = 0.8

PROMPT = """You are a strict fact-checker for a local crime-news database. Decide whether the ARTICLE supports the \
EXTRACTED INCIDENT. Use only the article text; do not use outside knowledge. Reported allegations are not findings of guilt.

Return a JSON object with exactly these keys:
- "verdict": one of "supported", "partially_supported", "unsupported"
- "confidence": number from 0 to 1
- "field_checks": object with keys accused_name, charges, incident_date, incident_location; each value is \
"correct", "incorrect" or "unverifiable" (use "unverifiable" when the article does not say, or the field is empty)
- "issues": list of short strings describing every discrepancy, each quoting the relevant article text
- "evidence": one short verbatim quote from the article that best supports the incident ("" if none)

"supported" means the person, the charges and any stated date/location all match the article. "unsupported" means the \
incident or person does not appear, or the charges contradict the article.

EXTRACTED INCIDENT:
{incident}

ARTICLE (published {published}):
{article}
"""


class JudgeError(Exception):
    pass


def incident_payload(incident):
    return {
        'accused_name': incident.accused_name,
        'accused_age': incident.accused_age,
        'charges': incident.charges,
        'details': incident.details,
        'incident_date': incident.incident_date.isoformat() if incident.incident_date else None,
        'incident_reported_date': (incident.incident_reported_date.isoformat()
                                   if incident.incident_reported_date else None),
        'incident_location': incident.incident_location,
    }


def parse_judgment(raw):
    """Validate and normalize the model response; raise JudgeError on anything unusable."""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise JudgeError(f'Judge returned invalid JSON: {exc}') from exc
    if not isinstance(data, dict) or data.get('verdict') not in VERDICTS:
        raise JudgeError(f'Judge returned an invalid verdict: {data.get("verdict") if isinstance(data, dict) else data!r}')
    try:
        confidence = min(1.0, max(0.0, float(data.get('confidence'))))
    except (TypeError, ValueError) as exc:
        raise JudgeError('Judge returned an invalid confidence') from exc
    checks = data.get('field_checks') if isinstance(data.get('field_checks'), dict) else {}
    field_checks = {field: checks.get(field) if checks.get(field) in FIELD_STATES else 'unverifiable'
                    for field in FIELDS}
    issues = [str(issue) for issue in data.get('issues') or [] if issue]
    return {'verdict': data['verdict'], 'confidence': confidence, 'field_checks': field_checks,
            'issues': issues, 'evidence': str(data.get('evidence') or '')}


def judge_incident(incident, article_text, published, query):
    """Judge one incident. `query` is a callable(prompt) -> JSON string (e.g. get_response_for_query)."""
    text = (article_text or '').strip()
    if len(text) < MIN_ARTICLE_CHARS:
        raise JudgeError('Article has no usable text to judge against')
    prompt = PROMPT.format(incident=json.dumps(incident_payload(incident), indent=2),
                           published=published or 'unknown', article=text[:MAX_ARTICLE_CHARS])
    judgment = parse_judgment(query(prompt))
    if judgment['verdict'] == 'supported' and judgment['evidence'] and judgment['evidence'] not in text:
        judgment['issues'].append('Quoted evidence not found verbatim in the article')
        judgment['verdict'] = 'partially_supported'
    return judgment


def recommend_verification(judgments):
    """True only if there is at least one judgment and all are confidently 'supported'."""
    return bool(judgments) and all(
        j['verdict'] == 'supported' and j['confidence'] >= AUTO_RECOMMEND_CONFIDENCE for j in judgments)


def incidents_for_article(session, article):
    return session.query(Incident).filter(or_(
        Incident.article_id == article.id,
        Incident.cortlandStandardSource == article.url,
        Incident.cortlandVoiceSource == article.url,
        Incident.cortlandCountySheriffSource == article.url,
    )).order_by(Incident.id).all()


def judge_article(session, article, query, model=None, store=True):
    """Judge every incident of an article. Returns [(incident, judgment_or_None, error_or_None)].

    With store=True the latest result per incident is saved (flushed, not committed).
    """
    model = model or os.getenv('OPENAI_MODEL', 'gpt-4.1-mini')
    results = []
    for incident in incidents_for_article(session, article):
        try:
            judgment = judge_incident(incident, article.content, article.date_published, query)
        except JudgeError as exc:
            results.append((incident, None, str(exc)))
            continue
        if store:
            row = session.query(IncidentJudgment).filter_by(incident_id=incident.id).first() \
                or IncidentJudgment(incident_id=incident.id)
            row.article_id = article.id
            row.verdict, row.confidence = judgment['verdict'], judgment['confidence']
            row.field_checks = json.dumps(judgment['field_checks'])
            row.issues = json.dumps(judgment['issues'])
            row.evidence = judgment['evidence']
            row.model, row.judged_at = model, datetime.utcnow()
            session.add(row)
        results.append((incident, judgment, None))
    if store:
        session.flush()
    return results
