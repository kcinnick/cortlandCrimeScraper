"""Record case dispositions. Dry-run by default; an audit CSV is always written.

  python -m scripts.dispositions extract --environment development [--limit 50] [--article-id N] [--apply]
  python -m scripts.dispositions import-csv outcomes.csv --environment development [--apply]
"""
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from database import get_database_session
from models.article import Article
from police_fire.utilities.utilities import get_response_for_query
from police_fire.verification.dispositions import extract_from_article, import_csv


def write_audit(name, header, rows, apply):
    path = Path('downloads/cleanup') / f'{datetime.now():%Y%m%d-%H%M%S}-{name}-{"apply" if apply else "preview"}.csv'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def main(argv=None, query=get_response_for_query):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('mode', choices=['extract', 'import-csv'])
    parser.add_argument('csv_path', nargs='?')
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--limit', type=int, default=50, help='Max articles to send to the model')
    parser.add_argument('--article-id', type=int, nargs='+')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.mode == 'import-csv' and not args.csv_path:
        parser.error('import-csv needs a CSV path')
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(args.environment, create_tables=False)
    try:
        if args.mode == 'import-csv':
            rows = import_csv(session, args.csv_path, apply=args.apply)
            header = ['line', 'incident_id', 'disposition', 'status']
        else:
            articles = session.query(Article).filter(Article.content.isnot(None))
            if args.article_id:
                articles = articles.filter(Article.id.in_(args.article_id))
            articles = articles.order_by(Article.id.desc()).limit(args.limit).all()
            rows = []
            for article in articles:
                rows.extend(extract_from_article(session, article, query, apply=args.apply))
            header = ['article_id', 'accused_name', 'disposition', 'incident_id', 'status']
        path = write_audit(f'dispositions-{args.mode}', header, rows, args.apply)
        print({'rows': len(rows), 'added': sum(1 for r in rows if r[-1] == 'added')})
        print(f'audit: {path}')
        if args.apply:
            session.commit()
            print('COMMITTED')
        else:
            session.rollback()
            print('DRY RUN (nothing stored). Re-run with --apply.')
    finally:
        session.close()
        engine.dispose()
    return 0


if __name__ == '__main__':
    sys.exit(main())
