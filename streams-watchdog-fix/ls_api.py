#!/usr/bin/env python3
# === 4K UPLOAD GATE (owner 2026-12-13 22:46 EST) — wired the right way: exact 3840x2160/2160x3840 ffprobe-verified, non-4K direct-converts or HOLD, never bypass. Do not remove. ===
import os as _os4k, sys as _sys4k
_sys4k.path.insert(0, _os4k.path.expanduser('~/workspace/pipeline-core'))
import upload_4k_guard as _g4k; _g4k.install()
# FAIL-CLOSED CREATE 2026-12-23: preflight+adopt-existing+atomic saves, no duplicates.
import json, os, sys, datetime
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
API = 'https://www.googleapis.com/youtube/v3'
AD = '\n\nNewark AI Audits — Is AI recommending your competitors instead of you? Get found by AI search: https://justjay472026.github.io/newark-ai-audits/ — call 740-258-4752'
CDIR = os.path.abspath(sys.argv[1]); TOK = os.path.expanduser(sys.argv[2])
CMD = sys.argv[3]; SLUG = sys.argv[4] if len(sys.argv) > 4 else None
def session():
    tok = json.load(open(TOK))
    return AuthorizedSession(Credentials(token=tok.get('token') or tok.get('access_token'),refresh_token=tok.get('refresh_token'),token_uri='https://oauth2.googleapis.com/token',client_id=tok.get('client_id'),client_secret=tok.get('client_secret'),scopes=tok.get('scopes')))
def load(name, default):
    p = os.path.join(CDIR, name); return json.load(open(p)) if os.path.exists(p) else default
def atomic_write(path, text):
    with open(path + '.tmp', 'w') as f: f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(path + '.tmp', path); assert open(path).read() == text
def save(name, obj): atomic_write(os.path.join(CDIR, name), json.dumps(obj, indent=1))
def preflight():
    p = os.path.join(CDIR, '.state-probe')
    try:
        with open(p, 'wb') as f: f.write(b'x' * 65536); f.flush(); os.fsync(f.fileno())
        os.remove(p)
    except OSError as e:
        print('create REFUSED fail-closed:',e); sys.exit(7)
def save_key(slug, key, addr):
    p = os.path.join(CDIR, 'streams.env')
    lines = [l for l in open(p).read().splitlines() if not l.startswith((f'KEY_{slug.upper()}=',f'ADDR_{slug.upper()}='))] if os.path.exists(p) else []
    atomic_write(p, '\n'.join(lines + [f'KEY_{slug.upper()}={key}',f'ADDR_{slug.upper()}={addr}']) + '\n'); os.chmod(p, 0o600)
def post_json(s, url, body):
    d = json.dumps(body); return s.post(url, data=d, headers={'Content-Type': 'application/json','Content-Length': str(len(d))})
def list_broadcasts(s):
    items, page = [], ''
    while True:
        r = s.get(f'{API}/liveBroadcasts?part=snippet,status,contentDetails&mine=true&maxResults=50&pageToken={page}')
        if r.status_code != 200: print('liveBroadcasts.list FAILED', r.status_code); sys.exit(6)
        j = r.json(); items += j.get('items', []); page = j.get('nextPageToken', '')
        if not page: return items
def find_stream(s, title):
    r = s.get(f'{API}/liveStreams?part=snippet,cdn&mine=true&maxResults=50')
    if r.status_code != 200: print('liveStreams.list FAILED', r.status_code); sys.exit(2)
    for it in r.json().get('items', []):
        if it['snippet']['title'] == title:
            ing = it['cdn']['ingestionInfo']; return it['id'], ing['streamName'], ing['ingestionAddress']
    return None, None, None
def stream_key(s, sid):
    r = s.get(f'{API}/liveStreams?part=cdn&id={sid}')
    its = r.json().get('items', []) if r.status_code == 200 else []
    if not its: print('liveStreams get FAILED', sid, r.status_code); sys.exit(2)
    ing = its[0]['cdn']['ingestionInfo']; return ing['streamName'], ing['ingestionAddress']
def record(slug, cfg, prev, bid, sid, key, addr, created):
    st = load('streams-state.json', {}); hist = prev.get('history', [])
    pb = prev.get('broadcast_id')
    if pb and pb != bid: hist = hist + [{'broadcast_id': pb,'watch_url': prev.get('watch_url'),'created': prev.get('created'),'ended_lifeCycle': 'complete','replaced_by': bid}]
    st[slug] = {'broadcast_id': bid,'stream_id': sid,'title': cfg['title'],'watch_url': f'https://www.youtube.com/watch?v={bid}','created': created,'thumb_set': prev.get('thumb_set', False) if pb == bid else False,'media_in_loop': prev.get('media_in_loop', 0),'history': hist}
    try:
        save('streams-state.json', st); save_key(slug, key, addr)
    except OSError as e:
        for d in ('/tmp', '/dev/shm'):
            try: open(f'{d}/streamfix-journal-{os.path.basename(CDIR)}-{slug}.json', 'w').write(json.dumps(st[slug]))
            except OSError: pass
        print('SAVE FAILED',bid,e,'journaled'); sys.exit(8)
    if load('streams-state.json', {}).get(slug, {}).get('broadcast_id') != bid:
        print('SAVE VERIFY FAILED', bid); sys.exit(8)
    print('saved',slug,bid)
def create(slug):
    preflight()  # fail-closed before ANY YouTube mutation
    cfg = load('streams-config.json', {})[slug]
    s = session(); prev = load('streams-state.json', {}).get(slug, {}); prev_bid = prev.get('broadcast_id')
    if prev_bid:
        r = s.get(f'{API}/liveBroadcasts?part=status&id={prev_bid}')
        if r.status_code != 200: print('create REFUSED unverified prev', prev_bid, r.status_code); sys.exit(6)
        items = r.json().get('items', [])
        if items and items[0]['status']['lifeCycleStatus'] != 'complete':
            print('create REFUSED prev', prev_bid, items[0]['status']['lifeCycleStatus']); sys.exit(6)
    sid, key, addr = find_stream(s, cfg['title'])
    # adopt orphan/existing non-complete broadcast, never duplicate
    rank = {'live': 0, 'testing': 1, 'ready': 2, 'created': 3}
    cands = [b for b in list_broadcasts(s) if b['id'] != prev_bid and b['status']['lifeCycleStatus'] in rank and (b['snippet']['title'] == cfg['title'] or (sid and b.get('contentDetails', {}).get('boundStreamId') == sid))]
    if cands:
        cands.sort(key=lambda b: (rank[b['status']['lifeCycleStatus']], b['snippet'].get('scheduledStartTime', '')))
        b = cands[0]; bid = b['id']; bound = b.get('contentDetails', {}).get('boundStreamId')
        print('adopting',bid,b['status']['lifeCycleStatus'],len(cands),'cands, 0 created')
        if bound: sid = bound; key, addr = stream_key(s, sid)
        else:
            if not sid: sid, key, addr = make_stream(s, cfg)
            r = post_json(s, f'{API}/liveBroadcasts/bind?id={bid}&part=id,snippet,status,contentDetails&streamId={sid}', {})
            if r.status_code not in (200, 204): print('bind FAILED', r.status_code); sys.exit(4)
        record(slug, cfg, prev, bid, sid, key, addr, b['snippet'].get('scheduledStartTime')); return
    if not sid: sid, key, addr = make_stream(s, cfg)
    start = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=3)).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    body = {'snippet': {'title': cfg['title'],'categoryId': cfg.get('category_id', '24'),'description': (cfg['description'] if 'justjay472026.github.io/newark-ai-audits' in cfg['description'] else cfg['description'].rstrip() + AD),'scheduledStartTime': start},'status': {'privacyStatus': 'public','selfDeclaredMadeForKids': False},'contentDetails': {'enableAutoStart': True,'enableAutoStop': False,'enableDvr': True,'recordFromStart': True,'latencyPreference': 'normal','enableEmbed': True,'projection': 'rectangular'}}
    r = post_json(s, f'{API}/liveBroadcasts?part=snippet,status,contentDetails', body)
    if r.status_code != 200: print('liveBroadcasts.insert FAILED', r.status_code); sys.exit(3)
    bid = r.json()['id']; print('broadcast created:', bid)
    r = post_json(s, f'{API}/liveBroadcasts/bind?id={bid}&part=id,snippet,status,contentDetails&streamId={sid}', {})
    if r.status_code not in (200, 204): print('bind FAILED', r.status_code); sys.exit(4)
    record(slug, cfg, prev, bid, sid, key, addr, start)
def make_stream(s, cfg):
    body = {'snippet': {'title': cfg['title'],'description': 'Persistent 24/7 stream for ' + cfg['title'] + AD},'cdn': {'frameRate': 'variable','ingestionType': 'rtmp','resolution': 'variable'},'contentDetails': {'isReusable': True}}
    r = post_json(s, f'{API}/liveStreams?part=snippet,cdn,contentDetails,status', body)
    if r.status_code != 200: print('liveStreams.insert FAILED', r.status_code); sys.exit(2)
    st = r.json(); ing = st['cdn']['ingestionInfo']; print('stream created:', st['id'])
    return st['id'], ing['streamName'], ing['ingestionAddress']
def status(slug):
    st = load('streams-state.json', {}); bid = st[slug]['broadcast_id']; s = session()
    r = s.get(f'{API}/liveBroadcasts?part=snippet,status,contentDetails&id={bid}')
    if r.status_code != 200: print(slug, 'API ERROR', r.status_code); return
    items = r.json().get('items', [])
    if not items: print(slug, 'broadcast NOT FOUND'); return
    bc = items[0]; its = s.get(f'{API}/videos?part=liveStreamingDetails,statistics&id={bid}').json().get('items', [])
    lsd = its[0].get('liveStreamingDetails', {}) if its else {}
    print(slug, '| lifeCycle:', bc['status']['lifeCycleStatus'],'| actualStart:', lsd.get('actualStartTime'),'| viewers:', lsd.get('concurrentViewers'))
    its = s.get(f"{API}/liveStreams?part=status&id={st[slug]['stream_id']}").json().get('items', [])
    if its: print('   streamStatus:', its[0]['status'].get('streamStatus'), '| health:', its[0]['status'].get('healthStatus', {}).get('status'))
def members():
    s = session(); out = {}
    for slug, c in load('streams-config.json', {}).items():
        vids, seen = [], set()
        for pid in c['playlists']:
            page = ''
            while True:
                r = s.get(f'{API}/playlistItems?part=snippet&playlistId={pid}&maxResults=50&pageToken={page}')
                if r.status_code != 200: print('playlistItems FAILED', pid, r.status_code); sys.exit(2)
                j = r.json()
                for it in j.get('items', []):
                    vid = it['snippet']['resourceId']['videoId']
                    if vid not in seen: seen.add(vid); vids.append({'id': vid,'title': it['snippet']['title']})
                page = j.get('nextPageToken', '')
                if not page: break
        out[slug] = vids; print(slug, len(vids), 'videos')
    save('playlists.json', out)
def thumb(slug):
    st = load('streams-state.json', {}); info = st[slug]
    path = os.path.join(CDIR, 'thumbs', f'{slug}.jpg')
    if not os.path.exists(path): print('no thumb file', path); sys.exit(5)
    s = session(); img = open(path, 'rb').read()
    r = s.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={info['broadcast_id']}",data=img, headers={'Content-Type': 'image/jpeg','Content-Length': str(len(img))})
    print('thumb', slug, '->', r.status_code)
    if r.status_code == 200: info['thumb_set'] = True; save('streams-state.json', st)
if __name__ == '__main__':
    {'create': lambda: create(SLUG),'status': lambda: status(SLUG),'members': members,'thumb': lambda: thumb(SLUG)}[CMD]()
