import re

from flask_app.app import app
from models.article import Article
from police_fire.test_database import setup_database  # noqa: F401
from tests.test_flask_app import client  # noqa: F401


def csrf_token(client, path):
    html = client.get(path).get_data(as_text=True)
    return re.search(r'name="csrf_token" (?:type="hidden" )?value="([^"]+)"', html).group(1)


def login(client, token='secret'):
    return client.post('/admin/login', data={'token': token, 'csrf_token': csrf_token(client, '/admin/login')})


def test_read_only_403_explains_how_to_enable_writes(client):
    response = client.post('/update-verification/1')
    assert response.status_code == 403
    assert '--allow-writes' in response.get_data(as_text=True)


def test_writable_without_login_is_forbidden_with_login_hint(client):
    app.config.update(READ_ONLY=False, ADMIN_TOKEN='secret')
    response = client.post('/update-verification/1')
    assert response.status_code == 403
    assert '/admin/login' in response.get_data(as_text=True)


def test_bad_token_rejected_and_good_token_verifies_article(client, setup_database):
    app.config.update(READ_ONLY=False, ADMIN_TOKEN='secret')
    article = Article(url='https://cortlandvoice.com/2026/1/a/', incidents_scraped=True, incidents_verified=False)
    setup_database.add(article)
    setup_database.commit()

    article_id = article.id
    assert login(client, 'wrong').status_code == 200
    assert client.post(f'/update-verification/{article_id}').status_code == 403

    assert login(client).status_code == 302
    token = csrf_token(client, f'/verify-article/{article_id}')
    response = client.post(f'/update-verification/{article_id}',
                           data={'verified': 'True', 'csrf_token': token})
    assert response.status_code == 302
    assert setup_database.get(Article, article_id).incidents_verified is True


def test_login_unavailable_when_read_only(client):
    response = client.post('/admin/login', data={'token': 'x'})
    assert response.status_code == 403
