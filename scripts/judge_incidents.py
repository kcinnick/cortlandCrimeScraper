"""Run the LLM judge over unverified articles. Prints verdicts; stores them only with --apply.

The judge only recommends: it never marks an article verified.
"""
import argparse
import sys

from database import get_database_session
from models.article import Article
from police_fire.utilities.utilities import get_response_for_query
from police_fire.verification.llm_judge import judge_article, recommend_verification


def main(argv=None, query=get_response_for_query):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file')
    parser.add_argument('--environment', required=True, choices=['development', 'dev', 'test', 'production', 'prod'])
    parser.add_argument('--article-id', type=int, nargs='+')
    parser.add_argument('--limit', type=int, default=10, help='Max articles to judge (cost bound)')
    parser.add_argument('--include-verified', action='store_true')
    parser.add_argument('--apply', action='store_true', help='Store judgments')
    args = parser.parse_args(argv)
    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=True)

    session, engine = get_database_session(args.environment, create_tables=False)
    try:
        articles = session.query(Article).filter(Article.incidents_scraped.is_(True))
        if args.article_id:
            articles = articles.filter(Article.id.in_(args.article_id))
        elif not args.include_verified:
            articles = articles.filter(Article.incidents_verified.is_(False))
        articles = articles.order_by(Article.id.desc()).limit(args.limit).all()
        totals = {}
        for article in articles:
            results = judge_article(session, article, query, store=args.apply)
            judgments = [j for _i, j, _e in results if j]
            print(f'article {article.id}: recommend_verify={recommend_verification(judgments)} '
                  f'({len(judgments)}/{len(results)} judged)')
            for incident, judgment, error in results:
                label = judgment['verdict'] if judgment else f'error: {error}'
                totals[label.split(':')[0]] = totals.get(label.split(':')[0], 0) + 1
                issues = '; '.join(judgment['issues']) if judgment else ''
                score = f" ({judgment['confidence']:.2f})" if judgment else ''
                print(f'  incident {incident.id} {incident.accused_name}: {label}{score} {issues}')
        print('totals', totals)
        if args.apply:
            session.commit()
            print('STORED')
        else:
            session.rollback()
            print('DRY RUN (nothing stored). Re-run with --apply.')
    finally:
        session.close()
        engine.dispose()
    return 0


if __name__ == '__main__':
    sys.exit(main())
