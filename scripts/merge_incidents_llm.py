"""Use the LLM to merge incidents that describe the same event. Dry-run by default; audit CSV always written."""
import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from database import get_database_session
from police_fire.utilities.utilities import get_response_for_query
from police_fire.verification.merge_judge import find_and_merge


def main(argv=None, query=get_response_for_query):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--limit', type=int, default=20, help='Max candidate pairs to judge (cost bound)')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(args.environment, create_tables=False)
    try:
        rows = find_and_merge(session, query, limit=args.limit, apply=args.apply)
        path = Path('downloads/cleanup') / f'{datetime.now():%Y%m%d-%H%M%S}-llm-merge-{"apply" if args.apply else "preview"}.csv'
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(['keeper_id', 'duplicate_id', 'same_incident', 'confidence', 'merged', 'reason'])
            writer.writerows(rows)
        merged = sum(1 for r in rows if r[4])
        likely = sum(1 for r in rows if r[2] and (r[3] or 0) >= 0.9)
        print({'pairs_judged': len(rows), 'would_merge': likely, 'merged': merged})
        print(f'audit: {path}')
        if args.apply:
            session.commit()
            print('COMMITTED')
        else:
            session.rollback()
            print('DRY RUN (nothing changed). Re-run with --apply.')
    finally:
        session.close()
        engine.dispose()
    return 0


if __name__ == '__main__':
    sys.exit(main())
