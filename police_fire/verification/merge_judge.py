"""LLM judge for incidents that may describe the same underlying event (reported by different sources).

Candidates are pre-filtered cheaply (same normalized accused name, nearby dates, no conflicting
age); only then is the model asked. The lowest id is always the keeper.
"""
import json
import re
from collections import defaultdict
from itertools import combinations

from models.charges import Charges
from models.incident import Incident
from scripts.dedupe_records import MERGE_FIELDS

MAX_DAYS_APART = 14
MERGE_CONFIDENCE = 0.9

PROMPT = """You decide whether two database records describe the SAME underlying police incident (same person, \
same arrest/event) that was reported by different sources or on different days. Be conservative: one person can be \
arrested more than once, so different events, dates or charge sets mean they are different. Use only the records below.

Return a JSON object with exactly these keys:
- "same_incident": true or false
- "confidence": number from 0 to 1
- "reason": one short sentence

RECORD A:
{a}

RECORD B:
{b}
"""


class MergeJudgeError(Exception):
    pass


def name_key(name):
    return ' '.join(re.sub(r'[^a-z ]', ' ', (name or '').lower()).split())


def anchor_date(incident):
    return incident.incident_date or incident.incident_reported_date


def conflicting_age(a, b):
    return bool(a.accused_age and b.accused_age and a.accused_age.strip() != b.accused_age.strip())


def candidate_pairs(incidents):
    """Cheap pre-filter. Yields (keeper, duplicate) with keeper.id < duplicate.id."""
    groups = defaultdict(list)
    for incident in incidents:
        key = name_key(incident.accused_name)
        if key and anchor_date(incident):
            groups[key].append(incident)
    for rows in groups.values():
        for a, b in combinations(sorted(rows, key=lambda r: r.id), 2):
            if abs((anchor_date(a) - anchor_date(b)).days) <= MAX_DAYS_APART and not conflicting_age(a, b):
                yield a, b


def record_payload(incident):
    return {
        'id': incident.id,
        'accused_name': incident.accused_name,
        'accused_age': incident.accused_age,
        'charges': incident.charges,
        'details': (incident.details or '')[:1500],
        'incident_date': incident.incident_date.isoformat() if incident.incident_date else None,
        'incident_reported_date': (incident.incident_reported_date.isoformat()
                                   if incident.incident_reported_date else None),
        'incident_location': incident.incident_location,
        'source': incident.cortlandStandardSource or incident.cortlandVoiceSource
                  or incident.cortlandCountySheriffSource,
    }


def parse_decision(raw):
    try:
        data = json.loads(raw)
        same = data['same_incident']
        confidence = min(1.0, max(0.0, float(data['confidence'])))
    except (TypeError, ValueError, KeyError) as exc:
        raise MergeJudgeError(f'Merge judge returned unusable output: {exc}') from exc
    if not isinstance(same, bool):
        raise MergeJudgeError('same_incident must be a boolean')
    return {'same_incident': same, 'confidence': confidence, 'reason': str(data.get('reason') or '')}


def judge_pair(keeper, duplicate, query):
    prompt = PROMPT.format(a=json.dumps(record_payload(keeper), indent=2),
                           b=json.dumps(record_payload(duplicate), indent=2))
    return parse_decision(query(prompt))


def should_merge(decision):
    return decision['same_incident'] and decision['confidence'] >= MERGE_CONFIDENCE


def merge_incident(session, keeper, duplicate):
    """Fold `duplicate` into `keeper`: fill blanks, move charges, drop duplicate charges and the record."""
    for field in MERGE_FIELDS:
        if getattr(keeper, field) is None and getattr(duplicate, field) is not None:
            setattr(keeper, field, getattr(duplicate, field))
    if duplicate.details and duplicate.details != keeper.details and duplicate.details not in (keeper.details or ''):
        keeper.details = f'{keeper.details}\n\n{duplicate.details}' if keeper.details else duplicate.details
    keeper_keys = {(c.charge_description, c.charged_name or '', c.counts or 0)
                   for c in session.query(Charges).filter_by(incident_id=keeper.id)}
    for charge in session.query(Charges).filter_by(incident_id=duplicate.id).all():
        key = (charge.charge_description, charge.charged_name or '', charge.counts or 0)
        if key in keeper_keys:
            session.delete(charge)
        else:
            keeper_keys.add(key)
            charge.incident_id = keeper.id
    session.flush()
    session.delete(duplicate)
    session.flush()


def find_and_merge(session, query, limit=20, apply=False):
    """Judge up to `limit` candidate pairs; merge confident matches when apply=True.

    Returns audit rows: (keeper_id, duplicate_id, same, confidence, merged, reason).
    """
    incidents = session.query(Incident).filter(Incident.accused_name.isnot(None)).all()
    rows, gone = [], set()
    for keeper, duplicate in candidate_pairs(incidents):
        if len(rows) >= limit:
            break
        if keeper.id in gone or duplicate.id in gone:
            continue
        try:
            decision = judge_pair(keeper, duplicate, query)
        except MergeJudgeError as exc:
            rows.append((keeper.id, duplicate.id, None, None, False, str(exc)))
            continue
        merged = should_merge(decision)
        if merged and apply:
            merge_incident(session, keeper, duplicate)
            gone.add(duplicate.id)
        rows.append((keeper.id, duplicate.id, decision['same_incident'], decision['confidence'],
                     merged and apply, decision['reason']))
    return rows
