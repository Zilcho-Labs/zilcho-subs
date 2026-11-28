"""The API key: shown once, stored as a hash, and good for three things only."""
import json

from test_api import client, login  # noqa: F401  (fixtures)


def make_key(c):
    login(c)
    key = c.post('/api/api-key', json={'name': 'Zilcho Forge'}).json()['key']
    c.post('/api/logout', json={})
    del c.headers['Origin']  # another app is not a web page
    return key


def media(c):
    root = c.app.state.store.config.parent / 'media'
    (root / 'tv' / 'Show').mkdir(parents=True)
    (root / 'tv' / 'Show' / 'Show S01E01.mkv').write_bytes(b'synthetic')
    return root


def opens(c, key):
    return c.get('/api/external/status', headers={'X-Api-Key': key}).status_code == 200


def test_managing_keys_needs_the_sign_in(client):
    assert client.get('/api/api-key').status_code == 401
    assert client.post('/api/api-key', json={'name': 'x'}).status_code == 401
    assert client.delete('/api/api-key/abc').status_code == 401


def test_each_key_has_a_name_and_is_never_saved_readably(client):
    login(client)
    assert client.get('/api/api-key').json() == {'keys': []}
    first = client.post('/api/api-key', json={'name': '  Forge on the server  '}).json()
    second = client.post('/api/api-key', json={'name': 'Laptop'}).json()
    assert first['key'].startswith('zsk_') and len(first['key']) > 30
    assert second['key'] != first['key']
    listed = client.get('/api/api-key').json()['keys']
    assert [k['name'] for k in listed] == ['Forge on the server', 'Laptop']
    assert all(set(k) == {'id', 'name', 'created'} for k in listed)
    saved = (client.app.state.store.config / 'api_key.json').read_text(encoding='utf-8')
    assert first['key'] not in saved and second['key'] not in saved
    assert opens(client, first['key']) and opens(client, second['key'])


def test_removing_one_key_leaves_the_others(client):
    login(client)
    first = client.post('/api/api-key', json={'name': 'One'}).json()
    second = client.post('/api/api-key', json={'name': 'Two'}).json()
    left = client.delete('/api/api-key/' + first['id']).json()['keys']
    assert [k['name'] for k in left] == ['Two']
    assert not opens(client, first['key']) and opens(client, second['key'])
    assert client.delete('/api/api-key/' + first['id']).status_code == 404


def test_names_are_needed_and_the_list_has_an_end(client):
    login(client)
    for bad in ('', '   ', 'x' * 61, 'two\nlines'):
        assert client.post('/api/api-key', json={'name': bad}).status_code in (400, 422), bad
    client.post('/api/api-key', json={'name': 'Same'})
    assert client.post('/api/api-key', json={'name': 'same'}).status_code == 400
    for n in range(19):
        assert client.post('/api/api-key', json={'name': f'key {n}'}).status_code == 200
    assert client.post('/api/api-key', json={'name': 'one too many'}).status_code == 400


def test_a_key_made_by_0_16_keeps_working(client):
    import hashlib
    old = 'zsk_' + 'a' * 40
    (client.app.state.store.config / 'api_key.json').write_text(json.dumps(
        {'hash': hashlib.sha256(old.encode()).hexdigest(), 'created': 5.0}), encoding='utf-8')
    login(client)
    assert opens(client, old)
    listed = client.get('/api/api-key').json()['keys']
    assert [(k['name'], k['created']) for k in listed] == [('Earlier key', 5.0)]
    client.post('/api/api-key', json={'name': 'New'})
    assert opens(client, old)
    assert client.delete('/api/api-key/' + listed[0]['id']).status_code == 200
    assert not opens(client, old)


def test_the_key_opens_only_the_external_calls(client):
    head = {'X-Api-Key': make_key(client)}
    assert client.get('/api/external/status', headers=head).json()['app'] == 'Zilcho Subs'
    for path in ('/api/state', '/api/api-key', '/api/browse', '/api/jellyfin'):
        assert client.get(path, headers=head).status_code == 401, path
    assert client.post('/api/settings', json={}, headers=head).status_code in (401, 403)
    assert client.post('/api/api-key', json={}, headers=head).status_code in (401, 403)


def test_a_signed_in_browser_still_needs_the_key_there(client):
    login(client)
    assert client.get('/api/external/status').status_code == 401


def test_wrong_keys_are_limited_and_never_accepted_in_the_address(client):
    key = make_key(client)
    assert client.get('/api/external/status', params={'api_key': key}).status_code == 401
    for _ in range(4):
        assert client.get('/api/external/status',
                          headers={'X-Api-Key': 'zsk_wrong'}).status_code == 401
    assert client.get('/api/external/status',
                      headers={'X-Api-Key': key}).status_code == 429


def test_requests_find_the_video_and_report_progress(client):
    head = {'X-Api-Key': make_key(client)}
    media(client)
    r = client.post('/api/external/subtitles', headers=head, json={
        'path': '/media/tv/Show/Show S01E01.mkv', 'languages': ['eng', 'es']})
    assert r.status_code == 200, r.text
    assert r.json()['path'] == 'tv/Show/Show S01E01.mkv'
    job = client.app.state.store.job(r.json()['id'])
    assert job['spec']['settings']['target_languages'] == ['en', 'es']
    assert job['spec']['settings']['skip_existing'] is True and job['spec']['regenerate'] is False
    got = client.get('/api/external/jobs/' + r.json()['id'], headers=head).json()
    assert got['status'] == 'queued' and got['languages'] == []
    again = client.post('/api/external/subtitles', headers=head, json={
        'path': '/media/tv/Show/Show S01E01.mkv', 'languages': ['eng', 'es']})
    assert again.json()['id'] == r.json()['id']


def test_bad_paths_languages_and_other_jobs_are_refused(client):
    login(client)
    mine = client.post('/api/jobs', json={'path': 'episode.mkv'}).json()['id']
    head = {'X-Api-Key': make_key(client)}
    media(client)
    ask = lambda path, languages=('en',): client.post(
        '/api/external/subtitles', headers=head,
        json={'path': path, 'languages': list(languages)}).status_code
    assert ask('../tv/Show/Show S01E01.mkv') == 400
    assert ask('/media/tv/Other/Show S01E01.mkv') == 404
    assert ask('/media/tv/Show/missing.mkv') == 404
    assert ask('/media/tv/Show/Show S01E01.mkv', ['not a language']) == 400
    assert ask('/media/tv/Show/Show S01E01.mkv', []) == 422
    assert client.get('/api/external/jobs/' + mine, headers=head).status_code == 404
