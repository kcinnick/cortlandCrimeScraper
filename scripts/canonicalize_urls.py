"""Canonicalize article.url and incident source URLs (dry-run unless --apply).

Collisions (two articles that would share a canonical URL) are reported and
block the apply so nothing is merged or dropped silently.
"""
import argparse
import sys
from collections import defaultdict

from sqlalchemy import text

from database import get_database_session
from police_fire.utilities.urls import canonicalize_url

SOURCE_COLUMNS = ('cortlandStandardSource', 'cortlandVoiceSource', 'cortlandCountySheriffSource')


def plan(session):
    articles = session.execute(text('SELECT id, url FROM public.article')).all()
    by_canonical = defaultdict(list)
    for article_id, url in articles:
        by_canonical[canonicalize_url(url)].append(article_id)
    collisions = {url: ids for url, ids in by_canonical.items() if len(ids) > 1}
    changes = [(article_id, url, canonicalize_url(url)) for article_id, url in articles
               if canonicalize_url(url) != url]
    return changes, collisions


def apply_changes(session, changes):
    for article_id, _old, new in changes:
        session.execute(text('UPDATE public.article SET url = :new WHERE id = :id'),
                        {'new': new, 'id': article_id})
    counts = {}
    for column in SOURCE_COLUMNS:
        rows = session.execute(text(
            f'SELECT DISTINCT "{column}" FROM public.incident WHERE "{column}" IS NOT NULL')).scalars().all()
        updated = 0
        for old in rows:
            new = canonicalize_url(old)
            if new != old:
                updated += session.execute(
                    text(f'UPDATE public.incident SET "{column}" = :new WHERE "{column}" = :old'),
                    {'new': new, 'old': old}).rowcount
        counts[column] = updated
    # Redundant duplicate of article_url_key (see #148)
    session.execute(text('ALTER TABLE public.article DROP CONSTRAINT IF EXISTS article_url_key1'))
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)
    session, _engine = get_database_session(args.environment, create_tables=False)
    changes, collisions = plan(session)
    print(f'{len(changes)} article URLs to change; {len(collisions)} collisions')
    for url, ids in list(collisions.items())[:10]:
        print('COLLISION', url, ids)
    for item in changes[:5]:
        print('e.g.', item[1], '->', item[2])
    if not args.apply:
        print('DRY RUN. Re-run with --apply.')
        return 0
    if collisions:
        print('Refusing to apply with collisions.')
        return 1
    counts = apply_changes(session, changes)
    session.commit()
    print('Incident source rows updated:', counts)
    return 0


if __name__ == '__main__':
    sys.exit(main())
