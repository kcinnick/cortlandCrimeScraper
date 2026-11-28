from datetime import datetime
import time
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

from models.article import Article


SHERIFF_HOSTS = {'cortlandcountysheriffny.gov', 'www.cortlandcountysheriffny.gov'}
LISTING_URL = 'https://www.cortlandcountysheriffny.gov/newspressreleases'
REQUEST_TIMEOUT_SECONDS = 30
MAX_REQUEST_ATTEMPTS = 3
RETRYABLE_HTTP_STATUS_CODES = {429, 500, 502, 503, 504}
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
}


def _get_with_retry(url, request_get=None, max_attempts=MAX_REQUEST_ATTEMPTS):
    request_get = request_get or requests.get
    last_error = None
    for attempt in range(max_attempts):
        try:
            response = request_get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            last_error = exc
            if attempt == max_attempts - 1:
                raise RuntimeError(f'Request failed after retries: {url}') from exc
            time.sleep(1 + attempt)
            continue

        status_code = getattr(response, 'status_code', 200)
        if status_code in RETRYABLE_HTTP_STATUS_CODES and attempt < max_attempts - 1:
            time.sleep(1 + attempt)
            continue
        response.raise_for_status()
        return response
    raise RuntimeError(f'Request failed after retries: {url}') from last_error


def validate_sheriff_url(url):
    parts = urlsplit(url)
    if (parts.scheme != 'https' or parts.hostname not in SHERIFF_HOSTS
            or parts.username or parts.password or parts.port not in (None, 443)
            or not parts.path or parts.path == '/' or parts.fragment):
        raise ValueError('Expected an HTTPS Cortland County Sheriff article URL')
    return url


def _parse_published_date(soup):
    candidates = []
    for selector in (
        ('meta', {'property': 'article:published_time'}),
        ('meta', {'name': 'date'}),
        ('meta', {'itemprop': 'datePublished'}),
    ):
        tag = soup.find(selector[0], attrs=selector[1])
        if tag is not None:
            value = tag.get('content') or tag.get('datetime')
            if value:
                candidates.append(value.strip())
    time_tag = soup.find('time')
    if time_tag is not None:
        if time_tag.get('datetime'):
            candidates.append(time_tag.get('datetime').strip())
        if time_tag.get_text(strip=True):
            candidates.append(time_tag.get_text(strip=True))
    if not candidates:
        visible_dates = soup.select('.date, .posted-on, .post-date')
        for node in visible_dates:
            text = node.get_text(' ', strip=True)
            if text:
                candidates.append(text)
    for value in candidates:
        trimmed = value.replace('Z', '+00:00')
        try:
            return datetime.fromisoformat(trimmed).date()
        except ValueError:
            pass
        for fmt in ('%B %d, %Y', '%b %d, %Y', '%m/%d/%Y'):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
    raise ValueError('Article publication date missing or unsupported')


def _extract_content(soup):
    # Prefer article/main wrappers, then fall back to all paragraph text.
    for selector in ('article', 'main', 'div[itemprop="articleBody"]', '.post-content', '.entry-content'):
        container = soup.select_one(selector)
        if container is None:
            continue
        paragraphs = [node.get_text(' ', strip=True) for node in container.find_all('p')]
        text = '\n\n'.join(p for p in paragraphs if p)
        if text:
            return text
    paragraphs = [node.get_text(' ', strip=True) for node in soup.find_all('p')]
    text = '\n\n'.join(p for p in paragraphs if p)
    if text:
        return text
    raise ValueError('Article body missing')


def get_article_urls(page=1):
    if page != 1:
        return []
    response = _get_with_retry(LISTING_URL)
    soup = BeautifulSoup(response.content, 'html.parser')
    urls = []
    for link in soup.select('a[href]'):
        href = link.get('href')
        if not href:
            continue
        url = urljoin(LISTING_URL, href)
        parsed = urlsplit(url)
        if parsed.hostname not in SHERIFF_HOSTS:
            continue
        if parsed.path.rstrip('/') == '/newspressreleases':
            continue
        if '/newspressreleases' not in parsed.path:
            continue
        if parsed.query:
            continue
        validate_sheriff_url(url)
        if url not in urls:
            urls.append(url)
    return urls


def fetch_article(article_url):
    validate_sheriff_url(article_url)
    response = _get_with_retry(article_url)
    soup = BeautifulSoup(response.content, 'html.parser')

    headline = ''
    headline_tag = soup.find('h1')
    if headline_tag is not None:
        headline = headline_tag.get_text(' ', strip=True)
    if not headline:
        title_meta = soup.find('meta', attrs={'property': 'og:title'})
        if title_meta is not None:
            headline = (title_meta.get('content') or '').strip()
    if not headline:
        raise ValueError('Article headline missing')

    author = ''
    author_meta = soup.find('meta', attrs={'name': 'author'})
    if author_meta is not None:
        author = (author_meta.get('content') or '').strip()

    article = Article(
        headline=headline,
        section='Police/Fire',
        author=author,
        date_published=_parse_published_date(soup),
        url=article_url,
        content=_extract_content(soup),
        html_content=soup.prettify(),
    )
    return article

