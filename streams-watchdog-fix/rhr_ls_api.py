#!/usr/bin/env python3
# FAIL-CLOSED CREATE 2026-12-23: preflight+prev guard+adopt+atomic saves.
import json, os, sys, datetime
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
HERE = os.path.dirname(os.path.abspath(__file__)); TOK = os.path.expanduser('~/workspace/youtube-tokens/token_rhr.json'); API = 'https://www.googleapis.com/youtube/v3'
AD = '\n\nNewark AI Audits — Is AI recommending your competitors instead of you? Get found by AI search: https://justjay472026.github.io/newark-ai-audits/ — call 740-258-4752'
def session():
    t = json.load(open(TOK))
    return AuthorizedSession(Credentials(token=t.get('token') or t.get('access_token'),refresh_token=t.get('refresh_token'),token_uri='https://oauth2.googleapis.com/token',client_id=t.get('client_id'),client_secret=t.get('client_secret'),scopes=t.get('scopes')))
def load_state():
    p = os.path.join(HERE, 'streams-state.json'); return json.load(open(p)) if os.path.exists(p) else {}
def atomic_write(path, text):
    with open(path + '.tmp', 'w') as f: f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(path + '.tmp', path)
    assert open(path).read() == text
def save_state(st): atomic_write(os.path.join(HERE, 'streams-state.json'), json.dumps(st, indent=1))
def preflight():
    p = os.path.join(HERE, '.state-probe')
    try:
        with open(p, 'wb') as f: f.write(b'x' * 65536); f.flush(); os.fsync(f.fileno())
        os.remove(p)
    except OSError as e:
        print('create REFUSED fail-closed:', e); sys.exit(7)
def save_key(slug, stream_id, key, addr):
    p = os.path.join(HERE, 'streams.env')
    lines = [l for l in open(p).read().splitlines() if not l.startswith((f'KEY_{slug.upper()}=', f'ADDR_{slug.upper()}='))] if os.path.exists(p) else []
    atomic_write(p, '\n'.join(lines + [f'KEY_{slug.upper()}={key}', f'ADDR_{slug.upper()}={addr}']) + '\n'); os.chmod(p, 0o600)
def post_json(s, url, body):
    d = json.dumps(body)
    return s.post(url, data=d, headers={'Content-Type': 'application/json','Content-Length': str(len(d))})
def record(slug, cfg, bid, sid, key, addr, created):
    st = load_state(); st[slug] = {'broadcast_id': bid,'stream_id': sid,'title': cfg['title'],'watch_url': f'https://www.youtube.com/watch?v={bid}','created': created}
    try: save_state(st); save_key(slug, sid, key, addr)
    except OSError as e:
        for d in ('/tmp','/dev/shm'):
            try: open(f'{d}/streamfix-journal-rhr-{slug}.json','w').write(json.dumps(st[slug]))
            except OSError: pass
        print('SAVE FAILED', bid, e, 'journaled'); sys.exit(8)
    print('saved', slug, bid)
def create(slug):
    preflight()
    cfg = json.load(open(os.path.join(HERE, 'streams-config.json')))[slug]; s = session(); prev_bid = load_state().get(slug, {}).get('broadcast_id')
    if prev_bid:
        r = s.get(f'{API}/liveBroadcasts?part=status&id={prev_bid}')
        if r.status_code != 200: print('create REFUSED unverified prev', prev_bid, r.status_code); sys.exit(6)
        its = r.json().get('items', [])
        if its and its[0]['status']['lifeCycleStatus'] != 'complete':
            print('create REFUSED prev', prev_bid, its[0]['status']['lifeCycleStatus']); sys.exit(6)
    sid = key = addr = None
    r = s.get(f'{API}/liveStreams?part=snippet,cdn&mine=true&maxResults=50')
    if r.status_code != 200: print('liveStreams.list FAILED', r.status_code); sys.exit(1)
    for it in r.json().get('items', []):
        if it['snippet']['title'] == cfg['title']:
            sid = it['id']; ing = it['cdn']['ingestionInfo']; key, addr = ing['streamName'], ing['ingestionAddress']
            break
    if not sid:
        body = {'snippet': {'title': cfg['title'],'description': 'Persistent 24/7 stream for ' + cfg['title'] + AD},'cdn': {'frameRate': 'variable','ingestionType': 'rtmp','resolution': 'variable'},'contentDetails': {'isReusable': True}}
        r = post_json(s, f'{API}/liveStreams?part=snippet,cdn,contentDetails,status', body)
        if r.status_code != 200: print('liveStreams.insert FAILED', r.status_code); sys.exit(1)
        stream = r.json(); sid = stream['id']; ing = stream['cdn']['ingestionInfo']; key, addr = ing['streamName'], ing['ingestionAddress']; print('stream created:', sid)
    rank = {'live': 0,'testing': 1,'ready': 2,'created': 3}; items, page = [], ''
    while True:
        r = s.get(f'{API}/liveBroadcasts?part=snippet,status,contentDetails&mine=true&maxResults=50&pageToken={page}')
        if r.status_code != 200: print('liveBroadcasts.list FAILED', r.status_code); sys.exit(6)
        j = r.json(); items += j.get('items', []); page = j.get('nextPageToken', '')
        if not page: break
    cands = [b for b in items if b['id'] != prev_bid and b['status']['lifeCycleStatus'] in rank and (b['snippet']['title'] == cfg['title'] or b.get('contentDetails', {}).get('boundStreamId') == sid)]
    if cands:
        cands.sort(key=lambda b: (rank[b['status']['lifeCycleStatus']], b['snippet'].get('scheduledStartTime', '')))
        b = cands[0]; bid = b['id']; bound = b.get('contentDetails', {}).get('boundStreamId')
        print('adopting', bid, b['status']['lifeCycleStatus'], len(cands), 'cands, 0 created')
        if bound and bound != sid:
            sid = bound; r = s.get(f'{API}/liveStreams?part=cdn&id={sid}'); its = r.json().get('items', [])
            if not its: print('liveStreams get FAILED', sid); sys.exit(1)
            ing = its[0]['cdn']['ingestionInfo']; key, addr = ing['streamName'], ing['ingestionAddress']
        elif not bound:
            r = post_json(s, f'{API}/liveBroadcasts/bind?id={bid}&part=id,snippet,status,contentDetails&streamId={sid}', {})
            if r.status_code not in (200, 204): print('bind FAILED', r.status_code, r.text[:300]); sys.exit(1)
        record(slug, cfg, bid, sid, key, addr, b['snippet'].get('scheduledStartTime')); return
    start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=3)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    body = {'snippet': {'title': cfg['title'],'description': (cfg['description'] if 'justjay472026.github.io/newark-ai-audits' in cfg['description'] else cfg['description'].rstrip() + AD),'scheduledStartTime': start},'status': {'privacyStatus': 'public','selfDeclaredMadeForKids': False},'contentDetails': {'enableAutoStart': True,'enableAutoStop': False,'enableDvr': True,'recordFromStart': True,'latencyPreference': 'normal','enableEmbed': True,'projection': 'rectangular'}}
    r = post_json(s, f'{API}/liveBroadcasts?part=snippet,status,contentDetails', body)
    if r.status_code != 200: print('liveBroadcasts.insert FAILED', r.status_code); sys.exit(1)
    bid = r.json()['id']; print('created:', bid)
    r = post_json(s, f'{API}/liveBroadcasts/bind?id={bid}&part=id,snippet,status,contentDetails&streamId={sid}', {})
    if r.status_code not in (200, 204): print('bind FAILED', r.status_code, r.text[:300]); sys.exit(1)
    record(slug, cfg, bid, sid, key, addr, start)
def status(slug):
    st = load_state(); bid = st[slug]['broadcast_id']; s = session()
    r = s.get(f'{API}/liveBroadcasts?part=snippet,status,contentDetails&id={bid}')
    if r.status_code != 200: print('API ERROR', r.status_code); return
    items = r.json().get('items', [])
    if not items: print(slug, 'broadcast NOT FOUND'); return
    bc = items[0]; r = s.get(f'{API}/videos?part=liveStreamingDetails,statistics&id={bid}'); its = r.json().get('items', [])
    lsd = its[0].get('liveStreamingDetails', {}) if its else {}
    print(slug, '| lifeCycle:', bc['status']['lifeCycleStatus'],'| actualStart:', lsd.get('actualStartTime'),'| viewers:', lsd.get('concurrentViewers'))
    its = s.get(f"{API}/liveStreams?part=status&id={st[slug]['stream_id']}").json().get('items', [])
    if its: print('   streamStatus:', its[0]['status'].get('streamStatus'))
def transition(slug):
    r = post_json(session(), f"{API}/liveBroadcasts/transition?broadcastStatus=live&id={load_state()[slug]['broadcast_id']}&part=status", {})
    print('transition', r.status_code)
if __name__ == '__main__':
    {'create': create,'status': status,'transition': transition}[sys.argv[1]](sys.argv[2])
