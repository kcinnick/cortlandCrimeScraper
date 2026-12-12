from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {'fbclid', 'gclid', 'mc_cid', 'mc_eid', 'ref'}


def canonicalize_url(url):
    """Lowercase scheme/host and drop fragments, empty queries and tracking params.

    Non-HTTP values (e.g. legacy ``pdfs/2018/03/29`` paths) are returned unchanged.
    """
    if not isinstance(url, str):
        return url
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.netloc:
        return url
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if key and not key.lower().startswith('utm_') and key.lower() not in TRACKING_PARAMS]
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path,
                       urlencode(query), ''))
