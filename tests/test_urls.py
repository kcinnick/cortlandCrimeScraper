import pytest

from police_fire.utilities.urls import canonicalize_url


@pytest.mark.parametrize('raw, expected', [
    ('https://www.cortlandstandard.com/stories/policefire-jan-19-2022,7217?',
     'https://www.cortlandstandard.com/stories/policefire-jan-19-2022,7217'),
    ('HTTPS://CortlandVoice.com/2024/02/22/post/?utm_source=x&fbclid=1#top',
     'https://cortlandvoice.com/2024/02/22/post/'),
    ('https://example.com/a?id=5&utm_medium=m', 'https://example.com/a?id=5'),
    ('pdfs/2018/03/29', 'pdfs/2018/03/29'),
    (None, None),
])
def test_canonicalize_url(raw, expected):
    assert canonicalize_url(raw) == expected


def test_canonicalize_is_idempotent():
    url = 'https://www.cortlandstandard.com/stories/x,1?'
    assert canonicalize_url(canonicalize_url(url)) == canonicalize_url(url)
