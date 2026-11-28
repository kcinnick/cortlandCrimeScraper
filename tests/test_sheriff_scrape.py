from datetime import date
from unittest.mock import Mock

import pytest
import requests
from bs4 import BeautifulSoup

from police_fire.cortland_county_sheriff import scrape_articles


def test_validate_sheriff_url_rejects_bad_hosts_and_schemes():
    with pytest.raises(ValueError):
        scrape_articles.validate_sheriff_url('http://www.cortlandcountysheriffny.gov/newspressreleases/example')
    with pytest.raises(ValueError):
        scrape_articles.validate_sheriff_url('https://cortlandcountysheriffny.gov.evil.test/newspressreleases/example')


def test_get_article_urls_discovers_unique_press_release_links(monkeypatch):
    html = b'''
    <html><body>
      <a href="/newspressreleases">Listing</a>
      <a href="/newspressreleases/2026/11/example-1">One</a>
      <a href="https://www.cortlandcountysheriffny.gov/newspressreleases/2026/11/example-1">One duplicate</a>
      <a href="/newspressreleases/2026/11/example-2">Two</a>
      <a href="https://other.example/newspressreleases/2026/11/ignored">Other host</a>
    </body></html>
    '''
    response = Mock(content=html)
    response.raise_for_status = Mock()
    get = Mock(return_value=response)
    monkeypatch.setattr(scrape_articles.requests, 'get', get)

    urls = scrape_articles.get_article_urls(page=1)

    assert urls == [
        'https://www.cortlandcountysheriffny.gov/newspressreleases/2026/11/example-1',
        'https://www.cortlandcountysheriffny.gov/newspressreleases/2026/11/example-2',
    ]
    assert get.call_args.kwargs['timeout'] == scrape_articles.REQUEST_TIMEOUT_SECONDS


def test_fetch_article_parses_metadata(monkeypatch):
    html = b'''
    <html><head>
      <meta property="article:published_time" content="2026-11-27T10:30:00-05:00" />
      <meta name="author" content="Sheriff Office" />
    </head>
    <body>
      <article>
        <h1>Press release headline</h1>
        <p>First paragraph.</p>
        <p>Second paragraph.</p>
      </article>
    </body></html>
    '''
    response = Mock(content=html)
    response.raise_for_status = Mock()
    monkeypatch.setattr(scrape_articles.requests, 'get', Mock(return_value=response))

    article = scrape_articles.fetch_article('https://www.cortlandcountysheriffny.gov/newspressreleases/2026/11/example-1')

    assert article.headline == 'Press release headline'
    assert article.section == 'Police/Fire'
    assert article.author == 'Sheriff Office'
    assert article.date_published == date(2026, 11, 27)
    assert 'First paragraph.' in article.content


def test_non_first_page_returns_no_urls():
    assert scrape_articles.get_article_urls(page=2) == []


def test_fetch_retries_retryable_status_then_succeeds(monkeypatch):
    retryable = Mock(status_code=503)
    retryable.raise_for_status = Mock(side_effect=requests.HTTPError('503'))
    success = Mock(status_code=200)
    success.raise_for_status = Mock()
    get = Mock(side_effect=[retryable, success])
    sleep = Mock()
    monkeypatch.setattr(scrape_articles, 'time', Mock(sleep=sleep))
    response = scrape_articles._get_with_retry('https://www.cortlandcountysheriffny.gov/newspressreleases', request_get=get)
    assert response is success
    assert get.call_count == 2
    sleep.assert_called_once_with(1)


def test_fetch_retries_request_exception_then_fails(monkeypatch):
    get = Mock(side_effect=requests.Timeout('timed out'))
    sleep = Mock()
    monkeypatch.setattr(scrape_articles, 'time', Mock(sleep=sleep))
    with pytest.raises(RuntimeError, match='after retries'):
        scrape_articles._get_with_retry('https://www.cortlandcountysheriffny.gov/newspressreleases', request_get=get, max_attempts=2)
    assert get.call_count == 2
    sleep.assert_called_once_with(1)


def test_parse_date_falls_back_to_visible_date_class():
    soup = BeautifulSoup('<html><body><span class="post-date">November 28, 2026</span></body></html>', 'html.parser')
    assert scrape_articles._parse_published_date(soup) == date(2026, 11, 28)


def test_extract_content_falls_back_to_all_paragraphs():
    soup = BeautifulSoup('<html><body><p>First line.</p><p>Second line.</p></body></html>', 'html.parser')
    content = scrape_articles._extract_content(soup)
    assert 'First line.' in content
    assert 'Second line.' in content


