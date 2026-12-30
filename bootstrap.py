#!/usr/bin/env python3
"""Agent2API bootstrap: re-add providers from env vars after each start.

Render free tier has an ephemeral filesystem, so provider config is rebuilt
from secret env vars on every boot. Idempotent: existing providers are kept,
only missing ones are created and model lists synced when empty.
Never prints key values.
"""
import json, os, sys, time, urllib.request, urllib.error, http.cookiejar

PORT = os.environ.get('AGENT2API_PROXY_PORT', '3065')
BASE = f'http://127.0.0.1:{PORT}'
ADMIN_USER = os.environ.get('AGENT2API_ADMIN_USER', 'admin')
ADMIN_PASSWORD = os.environ.get('AGENT2API_ADMIN_PASSWORD', '')

PROVIDERS = [
    {
        'name': 'OpenRouter',
        'baseUrl': 'https://openrouter.ai/api/v1',
        'protocol': 'chat_completions',
        'presetKey': 'openrouter',
        'keyEnv': 'OPENROUTER_API_KEY',
    },
    {
        'name': 'Gemini',
        'baseUrl': 'https://generativelanguage.googleapis.com',
        'protocol': 'gemini',
        'presetKey': 'gemini',
        'keyEnv': 'GEMINI_API_KEY',
    },
    {
        'name': '火山方舟',
        'baseUrl': 'https://ark.cn-beijing.volces.com/api/v3',
        'protocol': 'chat_completions',
        'presetKey': 'volcengine-ark',
        'keyEnv': 'VOLCENGINE_API_KEY',
    },
]

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def req(method, path, body=None, token=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method,
        headers={'Content-Type': 'application/json',
                 **({'Authorization': 'Bearer ' + token} if token else {})})
    try:
        with opener.open(r, timeout=timeout) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()

def log(*a):
    print('[bootstrap]', *a, flush=True)

def wait_health(deadline=180):
    start = time.time()
    while time.time() - start < deadline:
        try:
            with urllib.request.urlopen(BASE + '/health', timeout=5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(2)
    return False

def sync_once():
    if not wait_health():
        log('gateway did not become healthy in time')
        return 1
    log('gateway healthy')
    if not ADMIN_PASSWORD:
        log('no admin password env; skipping provider bootstrap')
        return 0
    s, t = req('POST', '/api/panel/login',
               {'username': ADMIN_USER, 'password': ADMIN_PASSWORD})
    if s != 200:
        log('admin login failed:', s)
        return 1
    token = json.loads(t).get('accessToken')
    s, t = req('GET', '/api/custom-providers', token=token)
    existing = {}
    if s == 200:
        for p in json.loads(t).get('data', {}).get('providers', []):
            existing[p.get('name')] = p
    log('existing providers:', ', '.join(existing.keys()) or '(none)')

    for spec in PROVIDERS:
        key = os.environ.get(spec['keyEnv'], '').strip()
        if not key:
            log(spec['name'], ': no key env, skipping')
            continue
        provider = existing.get(spec['name'])
        if provider is None:
            s, t = req('POST', '/api/custom-providers', {
                'name': spec['name'],
                'baseUrl': spec['baseUrl'],
                'protocol': spec['protocol'],
                'presetKey': spec['presetKey'],
                'apiKey': key,
            }, token)
            if s != 200:
                log(spec['name'], ': create failed', s, t[:200])
                continue
            log(spec['name'], ': created')
            s, t = req('GET', '/api/custom-providers', token=token)
            for p in json.loads(t).get('data', {}).get('providers', []):
                if p.get('name') == spec['name']:
                    provider = p
        if provider is None:
            log(spec['name'], ': provider not found after create')
            continue
        if len(provider.get('models', [])) > 0:
            log(spec['name'], ': already has', len(provider['models']), 'models')
            continue
        pid = provider['id']
        s, t = req('POST', '/api/custom-providers/fetch-models',
                   {'providerId': pid}, token, timeout=120)
        if s != 200:
            log(spec['name'], ': fetch-models failed', s, t[:200])
            continue
        ids = json.loads(t).get('data', {}).get('models', [])
        ids = [m['id'] if isinstance(m, dict) else m for m in ids]
        if not ids:
            log(spec['name'], ': fetch-models returned no models')
            continue
        s, t = req('POST', '/api/custom-providers/models',
                   {'providerId': pid, 'models': [{'id': i} for i in ids],
                    'mappings': []}, token, timeout=120)
        log(spec['name'], ': synced', len(ids), 'models, save status', s)
    log('bootstrap done')
    return 0

def main():
    # Retry a few times: upstream model sync can fail transiently at boot.
    for attempt in range(1, 6):
        rc = sync_once()
        if rc != 0:
            return rc
        # check whether every keyed provider now has models
        s, t = req('POST', '/api/panel/login',
                   {'username': ADMIN_USER, 'password': ADMIN_PASSWORD})
        if s != 200:
            return 1
        token = json.loads(t).get('accessToken')
        s, t = req('GET', '/api/custom-providers', token=token)
        providers = {p.get('name'): p for p in
                     json.loads(t).get('data', {}).get('providers', [])}
        missing = [spec['name'] for spec in PROVIDERS
                   if os.environ.get(spec['keyEnv'], '').strip()
                   and len(providers.get(spec['name'], {}).get('models', [])) == 0]
        if not missing:
            log('all providers ready')
            return 0
        log('still missing models for:', ', '.join(missing),
            f'(attempt {attempt}/5)')
        if attempt < 5:
            time.sleep(30)
    log('giving up after retries; will retry on next start')
    return 0

if __name__ == '__main__':
    sys.exit(main())
