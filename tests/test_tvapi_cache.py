"""Tests for the cache-bypass and error-handling review fixes in tvapi.

search() and get_stream() must never serve cached responses: a search must
reflect the term the user just typed, and a stream URL carries a signed
playback token that goes stale. Both bypass the cache while still using the
session, so its retry adapter stays in play. request_tokens() must check the
token endpoints' error dicts before treating the result as a token list.
"""
from resources.lib import tvapi

# conftest's addon_handle fixture patches Api.refresh_tokens class-wide to a
# no-op; capture the real one so this module can exercise it
_REAL_REFRESH_TOKENS = tvapi.Api.refresh_tokens


class _CacheDisabled:
    def __init__(self, session):
        self.session = session

    def __enter__(self):
        self.session.cache_disabled_used += 1
        return self

    def __exit__(self, *exc):
        return False


class FakeResponse:
    def __init__(self, js, status_code=200):
        self.status_code = status_code
        self._json = js

    def json(self):
        return self._json


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.cache_disabled_used = 0

    def cache_disabled(self):
        return _CacheDisabled(self)

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append({'url': url, 'params': dict(params) if params else params,
                           'headers': dict(headers) if headers else {}})
        return self.responses.pop(0)


def _api(session, geo='dk'):
    api = tvapi.Api.__new__(tvapi.Api)
    api.session = session
    api.user = 'someone'
    api.log = lambda *a, **k: None
    api._geo_location = geo
    api.caching = True
    api.profile_token = lambda: 'ptoken'
    api.user_token = lambda: 'utoken'
    api.tr = lambda i: ''
    api.cachePath = None
    return api


def test_search_bypasses_the_cache():
    video = {'series': {'size': 0, 'items': []}}
    session = FakeSession([FakeResponse(video)])
    assert _api(session).search('bluey') == video
    assert session.cache_disabled_used == 1
    assert session.calls[0]['url'] == tvapi.URL + '/v2/search'
    # 'segments' is load-bearing: without it /v2/search reports total=0
    assert session.calls[0]['params']['segments'] == 'drtv,optedin'
    assert session.calls[0]['params']['term'] == 'bluey'
    assert session.calls[0]['params']['group'] == 'true'


def test_get_stream_bypasses_the_cache():
    streams = [{'accessService': 'StandardVideo', 'subtitles': [], 'url': 'https://x/v.m3u8'}]
    session = FakeSession([FakeResponse(streams)])
    stream = _api(session).get_stream(123)
    assert stream['url'] == 'https://x/v.m3u8'
    assert session.cache_disabled_used == 1


def test_get_stream_sends_the_required_geo_location():
    """The new API answers 400 without geoLocation on the videos endpoint."""
    streams = [{'accessService': 'StandardVideo', 'subtitles': [], 'url': 'https://x/v.m3u8'}]
    session = FakeSession([FakeResponse(streams)])
    assert _api(session).get_stream('abc')['url'] == 'https://x/v.m3u8'
    assert session.calls[0]['params']['geoLocation'] == 'dk'
    assert session.calls[0]['url'] == tvapi.URL + '/account/items/abc/videos?'
    assert session.calls[0]['headers']['Authorization'] == 'Bearer utoken'


def test_geo_location_is_looked_up_once_from_the_api(monkeypatch):
    """The device's location decides whether DR hands out signed stream URLs;
    assuming 'dk' made every channel but TVA Live fail with 403 abroad."""
    posts = []

    def fake_post(url, **kw):
        posts.append(url)
        return _Post(200, {'isDeviceAbroad': True, 'geoLocation': 'abroad'})

    monkeypatch.setattr(tvapi.requests, 'post', fake_post)
    api = _api(FakeSession([]), geo=None)

    assert api.geo_location() == 'abroad'
    assert api.geo_location() == 'abroad'
    assert posts == [tvapi.URL + '/geolocation']


def test_geo_location_falls_back_to_denmark_when_unreachable(monkeypatch):
    def boom(url, **kw):
        raise tvapi.requests.RequestException('offline')

    monkeypatch.setattr(tvapi.requests, 'post', boom)
    assert _api(FakeSession([]), geo=None).geo_location() == 'dk'


def test_get_channel_url_sends_the_detected_geo_location():
    """A user abroad must get the signed 'abroad' URLs, not the plain ones."""
    links = [{'type': 'hlsURL', 'link': 'https://x/plain.m3u8'},
             {'type': 'hlsWithSubtitlesURL', 'link': 'https://x/plain-subs.m3u8'}]
    session = FakeSession([FakeResponse(links)])
    api = _api(session, geo='abroad')

    assert api.get_channel_url({'id': 'ch'}) == 'https://x/plain.m3u8'
    assert session.calls[0]['params']['geoLocation'] == 'abroad'


def _token_api(user):
    api = tvapi.Api.__new__(tvapi.Api)
    api.user = user
    api.password = 'pw'
    api.log = None
    api.access_tokens = {}
    api._user_token = None
    api._profile_token = None
    api.read_tokens = lambda tokens: setattr(api, 'read', tokens)
    api.write_tokens = lambda tokens: setattr(api, 'written', tokens)
    return api


def test_request_tokens_returns_exchange_error(monkeypatch):
    """exchange_token can fail after a successful login; the error must be
    returned, not passed to read_tokens where tokens[0] would KeyError."""
    api = _token_api('user')
    monkeypatch.setattr(tvapi, 'full_login', lambda u, p, log=None: {'access_token': 'a', 'id_token': 'i'})
    monkeypatch.setattr(tvapi, 'exchange_token', lambda tokens: {'status_code': 500, 'error': 'exchange down'})
    assert api.request_tokens() == 'exchange down'
    assert not hasattr(api, 'read')


def test_request_tokens_without_credentials_reports_the_missing_login():
    api = _token_api('')
    assert api.request_tokens() == 'DR TV requires a login'
    assert not hasattr(api, 'read')


def test_request_tokens_reads_a_valid_token_list(monkeypatch):
    api = _token_api('user')
    monkeypatch.setattr(tvapi, 'full_login', lambda u, p, log=None: {'access_token': 'a', 'id_token': 'i'})
    monkeypatch.setattr(tvapi, 'exchange_token', lambda tokens: [{'Token': 't'}, {'Token': 'p'}])
    assert api.request_tokens() is None
    assert api.read == [{'Token': 't'}, {'Token': 'p'}]
    assert api.written == [{'Token': 't'}, {'Token': 'p'}]


def test_refresh_tokens_falls_back_when_exchange_fails(monkeypatch, tmp_path):
    """A failed token exchange during refresh must retry request_tokens()
    rather than read the error dict as tokens."""
    from datetime import datetime, timedelta, timezone
    api = tvapi.Api.__new__(tvapi.Api)
    api._user_token = 'old'  # present, so refresh takes the expiry branch
    api.user = 'user'
    api.password = 'pw'
    api.log = None
    api.access_tokens = {'refresh_token': 'r'}
    api.token_file = tmp_path / 'token.p'  # absent, so the cache path is skipped
    api._token_expire = datetime.now(timezone.utc) - timedelta(hours=1)
    api.read_tokens = lambda tokens: None
    api.write_tokens = lambda tokens: None
    request_calls = []

    def request_tokens():
        request_calls.append(True)
        api._user_token = 'fresh'
        return None

    api.request_tokens = request_tokens
    monkeypatch.setattr(tvapi, 'refresh_token', lambda rt: {'access_token': 'a', 'id_token': 'i'})
    monkeypatch.setattr(tvapi, 'exchange_token', lambda tokens: {'status_code': 500, 'error': 'nope'})

    _REAL_REFRESH_TOKENS(api)
    assert request_calls == [True]
    assert api._user_token == 'fresh'


class _Post:
    def __init__(self, status_code, js):
        self.status_code = status_code
        self._js = js
        self.text = str(js)

    def json(self):
        return self._js


_ANON_TOKENS = [{'type': 'UserAccount', 'value': 'anon-token'}, {'type': 'UserProfile', 'value': 'p'}]


def test_get_stream_without_login_uses_the_legacy_host(monkeypatch):
    """No DR login: the numeric id ending the item path is resolved on the
    legacy host with an anonymous token."""
    posts = []
    monkeypatch.setattr(tvapi.requests, 'post', lambda url, **kw: posts.append((url, kw)) or _Post(200, _ANON_TOKENS))
    streams = [{'accessService': 'StandardVideo', 'subtitles': [], 'url': 'https://x/v.m3u8'}]
    session = FakeSession([FakeResponse(streams)])
    api = _api(session)
    api.user = ''

    stream = api.get_stream('uuid-ignored', '/episode/kontant_-en-beskidt-forretning_636027')

    assert stream['url'] == 'https://x/v.m3u8'
    assert posts[0][0] == tvapi.LEGACY_AUTH_URL + '/authorization/anonymous-sso'
    call = session.calls[0]
    assert call['url'] == tvapi.LEGACY_URL + '/account/items/636027/videos'
    assert call['params']['sub'] == 'Anonymous'
    assert call['headers']['Authorization'] == 'Bearer anon-token'
    assert session.cache_disabled_used == 1


def test_get_stream_without_login_reports_login_required_on_failure(monkeypatch):
    monkeypatch.setattr(tvapi.requests, 'post', lambda url, **kw: _Post(404, 'gone'))
    api = _api(FakeSession([]))
    api.user = ''
    try:
        api.get_stream('x', '/episode/foo_1')
    except tvapi.LoginRequired:
        pass
    else:
        raise AssertionError('LoginRequired expected')


def test_get_stream_without_login_needs_a_numeric_id_in_the_path():
    api = _api(FakeSession([]))
    api.user = ''
    try:
        api.get_stream('x', '/kanal/drtv')
    except tvapi.LoginRequired:
        pass
    else:
        raise AssertionError('LoginRequired expected')
