"""Case dispositions: extract outcomes (plea, conviction, sentence, dismissal...) from articles or import from CSV.

Extraction only links an outcome to an incident when the accused name matches exactly one incident,
and the quoted evidence must appear verbatim in the article.
"""
import csv
import json
import re
from datetime import date, datetime

from models.incident import Incident
from models.incident_disposition import DISPOSITIONS, IncidentDisposition
from police_fire.verification.merge_judge import name_key

OUTCOME_WORDS = re.compile(
    r'\b(sentenced|pleaded|pled|guilty|convicted|conviction|dismissed|acquitted|acquittal|probation|'
    r'plea|jail term|prison|years in)\b', re.I)
MIN_TEXT = 80
MAX_CHARS = 12000
MAX_CANDIDATES = 8
PICK_CONFIDENCE = 0.9

PICK_PROMPT = """A court outcome was reported for a person who has several arrest records. Pick the record the \\
outcome most likely belongs to (matching charges and timing). If you cannot tell, return null.

OUTCOME:
{outcome}

CANDIDATE RECORDS:
{candidates}

Return a JSON object with keys "incident_id" (an id from the candidates, or null) and "confidence" (0 to 1).
"""

PROMPT = """From the ARTICLE, extract court OUTCOMES for named people: guilty pleas, convictions, sentences, \
dismissals and acquittals. Do not include new arrests or charges. Use only the article text.

Return a JSON object {{"dispositions": [...]}}. Each item has exactly these keys:
- "accused_name": full name as written
- "disposition": one of {allowed}
- "disposition_date": ISO date if the article states or clearly implies it, else null
- "court": court name or null
- "sentence": short sentence text (e.g. "6 months jail, 3 years probation") or null
- "evidence": one short verbatim quote from the article supporting this outcome

If there are none, return {{"dispositions": []}}.

ARTICLE (published {published}):
{article}
"""


class DispositionError(Exception):
    pass


def parse_dispositions(raw, article_text):
    try:
        items = json.loads(raw)['dispositions']
        if not isinstance(items, list):
            raise TypeError('dispositions must be a list')
    except (TypeError, ValueError, KeyError) as exc:
        raise DispositionError(f'Unusable disposition output: {exc}') from exc
    parsed = []
    for item in items:
        if not isinstance(item, dict) or item.get('disposition') not in DISPOSITIONS or not item.get('accused_name') \
                or item.get('disposition') == 'pending':
            continue
        evidence = str(item.get('evidence') or '')
        if not evidence or evidence not in article_text:
            continue
        try:
            when = date.fromisoformat(item['disposition_date']) if item.get('disposition_date') else None
        except (TypeError, ValueError):
            when = None
        parsed.append({'accused_name': item['accused_name'], 'disposition': item['disposition'],
                       'disposition_date': when, 'court': item.get('court') or None,
                       'sentence': item.get('sentence') or None, 'evidence': evidence})
    return parsed


def find_incident(session, accused_name, item=None, article=None, query=None):
    """The incident for this normalized name, else (None, reason).

    One match is used directly. With several (repeat names) the model picks among the most recent
    candidates reported on/before the article, and only at high confidence.
    """
    key = name_key(accused_name)
    matches = [i for i in session.query(Incident).filter(Incident.accused_name.isnot(None)).all()
               if name_key(i.accused_name) == key] if key else []
    if len(matches) == 1:
        return matches[0], None
    if not matches:
        return None, 'no matching incident'
    if query is None or item is None:
        return None, f'ambiguous ({len(matches)} incidents)'
    published = article.date_published if article is not None else None
    pool = [i for i in matches if not (published and i.incident_reported_date and i.incident_reported_date > published)]
    pool = sorted(pool, key=lambda i: i.incident_reported_date or date.min, reverse=True)[:MAX_CANDIDATES]
    if not pool:
        return None, f'ambiguous ({len(matches)} incidents)'
    candidates = [{'incident_id': i.id, 'reported': str(i.incident_reported_date), 'charges': i.charges,
                   'details': (i.details or '')[:300]} for i in pool]
    try:
        choice = json.loads(query(PICK_PROMPT.format(
            outcome=json.dumps({k: str(v) for k, v in item.items() if v}), candidates=json.dumps(candidates, indent=1))))
        chosen = next((i for i in pool if i.id == choice.get('incident_id')), None)
        if chosen is not None and float(choice.get('confidence')) >= PICK_CONFIDENCE:
            return chosen, None
    except (TypeError, ValueError, AttributeError):
        pass
    return None, f'ambiguous ({len(matches)} incidents)'


def save_disposition(session, incident_id, disposition, source, source_url='', **fields):
    """Insert unless the same incident/outcome/date/source already exists. Returns True if added."""
    when = fields.get('disposition_date')
    exists = session.query(IncidentDisposition).filter_by(
        incident_id=incident_id, disposition=disposition, disposition_date=when, source_url=source_url).first()
    if exists:
        return False
    session.add(IncidentDisposition(incident_id=incident_id, disposition=disposition, source=source,
                                    source_url=source_url, **fields))
    session.flush()
    return True


def extract_from_article(session, article, query, apply=False):
    """Returns audit rows: (article_id, accused_name, disposition, incident_id, status)."""
    text = (article.content or '').strip()
    if len(text) < MIN_TEXT or not OUTCOME_WORDS.search(text):
        return []
    prompt = PROMPT.format(allowed=', '.join(DISPOSITIONS), published=article.date_published or 'unknown',
                           article=text[:MAX_CHARS])
    try:
        found = parse_dispositions(query(prompt), text)
    except DispositionError as exc:
        return [(article.id, '', '', None, str(exc))]
    rows = []
    for item in found:
        incident, reason = find_incident(session, item['accused_name'], item, article, query)
        if incident is None:
            rows.append((article.id, item['accused_name'], item['disposition'], None, f'skipped: {reason}'))
            continue
        added = save_disposition(session, incident.id, item['disposition'], 'article', article.url,
                                 disposition_date=item['disposition_date'], court=item['court'],
                                 sentence=item['sentence'], evidence=item['evidence']) if apply else False
        rows.append((article.id, item['accused_name'], item['disposition'], incident.id,
                     'added' if added else ('would add' if not apply else 'already recorded')))
    return rows


def import_csv(session, path, apply=False):
    """CSV columns: incident_id, disposition, disposition_date, court, sentence, notes, source_url."""
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as handle:
        for number, record in enumerate(csv.DictReader(handle), start=2):
            try:
                incident_id = int(record['incident_id'])
                disposition = (record.get('disposition') or '').strip().lower()
                when = datetime.strptime(record['disposition_date'].strip(), '%Y-%m-%d').date() \
                    if (record.get('disposition_date') or '').strip() else None
            except (KeyError, ValueError):
                rows.append((number, record.get('incident_id'), '', 'invalid row'))
                continue
            if disposition not in DISPOSITIONS:
                rows.append((number, incident_id, disposition, 'invalid disposition'))
            elif session.query(Incident.id).filter_by(id=incident_id).first() is None:
                rows.append((number, incident_id, disposition, 'unknown incident'))
            elif not apply:
                rows.append((number, incident_id, disposition, 'would add'))
            else:
                added = save_disposition(
                    session, incident_id, disposition, 'csv', (record.get('source_url') or '').strip(),
                    disposition_date=when, court=(record.get('court') or '').strip() or None,
                    sentence=(record.get('sentence') or '').strip() or None,
                    notes=(record.get('notes') or '').strip() or None)
                rows.append((number, incident_id, disposition, 'added' if added else 'already recorded'))
    return rows
