import json

import pytest

from models.article import Article
from police_fire.cortland_standard import reconcile_manifest
from police_fire.test_database import setup_database


def test_load_manifest_urls_rejects_duplicates(tmp_path):
    manifest = tmp_path / 'standard.manifest.json'
    duplicate = 'https://www.cortlandstandard.com/news/example/article_1.html'
    manifest.write_text(json.dumps({'urls': [duplicate, duplicate]}), encoding='utf-8')
    with pytest.raises(ValueError, match='duplicate'):
        reconcile_manifest.load_manifest_urls(manifest)


def test_reconcile_urls_identifies_missing_and_extra():
    manifest_urls = [
        'https://www.cortlandstandard.com/news/example/article_1.html',
        'https://www.cortlandstandard.com/news/example/article_2.html',
    ]
    stored_urls = [
        'https://www.cortlandstandard.com/news/example/article_2.html',
        'https://www.cortlandstandard.com/news/example/article_3.html',
    ]
    diff = reconcile_manifest.reconcile_urls(manifest_urls, stored_urls)
    assert diff['missing_urls'] == ['https://www.cortlandstandard.com/news/example/article_1.html']
    assert diff['stored_not_in_manifest'] == ['https://www.cortlandstandard.com/news/example/article_3.html']


def test_main_writes_report_with_db_comparison(tmp_path, monkeypatch, setup_database):
    manifest = tmp_path / 'standard.manifest.json'
    report_file = tmp_path / 'reconciliation-report.json'
    manifest.write_text(json.dumps({'urls': [
        'https://www.cortlandstandard.com/news/example/article_1.html',
        'https://www.cortlandstandard.com/news/example/article_2.html',
    ]}), encoding='utf-8')

    setup_database.add_all([
        Article(url='https://www.cortlandstandard.com/news/example/article_2.html', headline='h', content='c'),
        Article(url='https://www.cortlandstandard.com/news/example/article_3.html', headline='h', content='c'),
    ])
    setup_database.commit()

    monkeypatch.setattr(
        reconcile_manifest,
        'get_database_session',
        lambda environment, create_tables=False: (setup_database, setup_database.bind),
    )

    report = reconcile_manifest.main([
        '--manifest', str(manifest), '--environment', 'test', '--output', str(report_file),
    ])

    on_disk = json.loads(report_file.read_text(encoding='utf-8'))
    assert report['missing_count'] == 1
    assert report['stored_not_in_manifest_count'] == 1
    assert on_disk['missing_urls'] == ['https://www.cortlandstandard.com/news/example/article_1.html']

