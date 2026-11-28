"""Compare Standard export manifests against stored Standard article URLs."""
import argparse
from datetime import datetime
import json
from pathlib import Path

from database import get_database_session
from models.article import Article
from police_fire.cortland_standard.import_articles import validate_standard_url


def load_manifest_urls(path):
    payload = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if not isinstance(payload, dict) or not isinstance(payload.get('urls'), list):
        raise ValueError('Manifest must be a JSON object containing a urls list')
    urls = []
    seen = set()
    for value in payload['urls']:
        url = validate_standard_url(value)
        if url in seen:
            raise ValueError('Manifest contains duplicate URLs')
        seen.add(url)
        urls.append(url)
    return urls


def get_stored_standard_urls(session):
    rows = session.query(Article.url).filter(
        (Article.url.like('https://www.cortlandstandard.com/%'))
        | (Article.url.like('https://cortlandstandard.com/%'))
    ).all()
    return sorted(url for (url,) in rows)


def reconcile_urls(manifest_urls, stored_urls):
    manifest_set = set(manifest_urls)
    stored_set = set(stored_urls)
    return {
        'missing_urls': sorted(manifest_set - stored_set),
        'stored_not_in_manifest': sorted(stored_set - manifest_set),
    }


def build_report(manifest_path, environment, manifest_urls, stored_urls, diff):
    return {
        'generated_at': datetime.utcnow().replace(microsecond=0).isoformat() + 'Z',
        'environment': environment,
        'manifest_path': str(Path(manifest_path)),
        'manifest_url_count': len(manifest_urls),
        'stored_standard_url_count': len(stored_urls),
        'missing_count': len(diff['missing_urls']),
        'stored_not_in_manifest_count': len(diff['stored_not_in_manifest']),
        **diff,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--environment', choices=['development', 'test', 'production'], default='development')
    parser.add_argument('--output', type=Path, help='Optional JSON report file path')
    args = parser.parse_args(argv)

    manifest_urls = load_manifest_urls(args.manifest)
    session, engine = get_database_session(args.environment, create_tables=False)
    try:
        stored_urls = get_stored_standard_urls(session)
    finally:
        session.close()
        engine.dispose()

    report = build_report(
        manifest_path=args.manifest,
        environment=args.environment,
        manifest_urls=manifest_urls,
        stored_urls=stored_urls,
        diff=reconcile_urls(manifest_urls, stored_urls),
    )
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({
        'manifest_url_count': report['manifest_url_count'],
        'stored_standard_url_count': report['stored_standard_url_count'],
        'missing_count': report['missing_count'],
        'stored_not_in_manifest_count': report['stored_not_in_manifest_count'],
    }))
    return report


if __name__ == '__main__':
    main()

