import json, os, sys, types, tempfile, shutil
# stub google + 4k guard
for name in ['google','google.oauth2','google.oauth2.credentials','google.auth','google.auth.transport','google.auth.transport.requests','upload_4k_guard']:
    sys.modules[name]=types.ModuleType(name)
sys.modules['google.oauth2.credentials'].Credentials=object
sys.modules['google.auth.transport.requests'].AuthorizedSession=object
sys.modules['upload_4k_guard'].install=lambda: None
SRC=open('/tmp/streamfix/ls_api.fixed.py').read()
class Resp:
    def __init__(s,code,obj): s.status_code=code; s._o=obj; s.text=json.dumps(obj)
    def json(s): return s._o
class Fake:
    def __init__(s,broadcasts,prev_lc='complete'):
        s.b=broadcasts; s.prev_lc=prev_lc; s.inserts=0; s.binds=0; s.calls=0
    def get(s,url):
        s.calls+=1
        if 'liveBroadcasts?part=status&id=OLD' in url: return Resp(200,{'items':[{'status':{'lifeCycleStatus':s.prev_lc}}]})
        if 'liveBroadcasts' in url and 'mine=true' in url: return Resp(200,{'items':s.b})
        if 'liveStreams' in url and 'mine=true' in url: return Resp(200,{'items':[{'id':'SID1','snippet':{'title':'T'},'cdn':{'ingestionInfo':{'streamName':'KEY1','ingestionAddress':'rtmp://x'}}}]})
        if 'liveStreams' in url and 'id=SID1' in url: return Resp(200,{'items':[{'cdn':{'ingestionInfo':{'streamName':'KEY1','ingestionAddress':'rtmp://x'}}}]})
        raise AssertionError(url)
    def post(s,url,data=None,headers=None):
        s.calls+=1
        if 'liveBroadcasts/bind' in url: s.binds+=1; return Resp(200,{})
        if 'liveBroadcasts?part=' in url:
            s.inserts+=1; nb={'id':'NEW1','snippet':{'title':'T','scheduledStartTime':'2026-12-23T15:00:00Z'},'status':{'lifeCycleStatus':'ready'},'contentDetails':{'boundStreamId':'SID1'}}
            s.b.append(nb); return Resp(200,nb)
        raise AssertionError(url)
def bc(bid,lc,title='T',bound='SID1',when='2026-12-23T13:00:00Z'):
    return {'id':bid,'snippet':{'title':title,'scheduledStartTime':when},'status':{'lifeCycleStatus':lc},'contentDetails':{'boundStreamId':bound}}
def load_mod(cdir):
    sys.argv=['ls_api.py',cdir,'/tmp/streamfix/tok.json','create','tech']
    g={'__name__':'lsmod'}; exec(compile(SRC,'ls_api.py','exec'),g); return g
def setup():
    d=tempfile.mkdtemp(dir='/tmp/streamfix')
    json.dump({'tech':{'title':'T','description':'d'}},open(d+'/streams-config.json','w'))
    json.dump({'tech':{'broadcast_id':'OLD','stream_id':'SID1','thumb_set':True}},open(d+'/streams-state.json','w'))
    json.dump({},open('/tmp/streamfix/tok.json','w')); return d
results=[]
def check(name,cond): results.append((name,bool(cond))); print(('PASS' if cond else 'FAIL'),name)
# 1 preflight fail-closed, zero API
d=setup(); m=load_mod('/proc/nonexistent-dir'); fake=Fake([]); m['session']=lambda: fake
try: m['create']('tech'); check('1 preflight refuses',False)
except SystemExit as e: check('1 preflight refuses exit7 zero API',e.code==7 and fake.calls==0)
# 2 adopt live orphan over ready dupes
d=setup(); m=load_mod(d); fake=Fake([bc('READY1','ready'),bc('LIVE1','live',when='2026-12-23T13:10:00Z'),bc('READY2','ready',when='2026-12-23T13:25:00Z')]); m['session']=lambda: fake
m['create']('tech'); st=json.load(open(d+'/streams-state.json'))
check('2 adopts LIVE1, 0 inserts',st['tech']['broadcast_id']=='LIVE1' and fake.inserts==0)
check('2b env key saved', 'KEY_TECH=KEY1' in open(d+'/streams.env').read())
# 3 adopt by bound stream, renamed title
d=setup(); m=load_mod(d); fake=Fake([bc('RENAMED','ready',title='Other Name')]); m['session']=lambda: fake
m['create']('tech'); check('3 adopts by boundStreamId 0 inserts',json.load(open(d+'/streams-state.json'))['tech']['broadcast_id']=='RENAMED' and fake.inserts==0)
# 4 clean create exactly 1
d=setup(); m=load_mod(d); fake=Fake([bc('DONE','complete')]); m['session']=lambda: fake
m['create']('tech'); check('4 creates exactly 1 + binds',fake.inserts==1 and fake.binds==1 and json.load(open(d+'/streams-state.json'))['tech']['broadcast_id']=='NEW1')
# 5 prev live refuse
d=setup(); m=load_mod(d); fake=Fake([],prev_lc='live'); m['session']=lambda: fake
try: m['create']('tech'); check('5 prev live refuse',False)
except SystemExit as e: check('5 prev live refuse exit6 0 inserts',e.code==6 and fake.inserts==0)
# 6 save fails after insert -> rerun adopts, total inserts stays 1
d=setup(); m=load_mod(d); fake=Fake([]); m['session']=lambda: fake
real_save=m['save']; m['save']=lambda n,o: (_ for _ in ()).throw(OSError(122,'Disk quota exceeded'))
try: m['create']('tech'); check('6 save-fail exits',False)
except SystemExit as e: check('6 save-fail exit8 journal',e.code==8 and fake.inserts==1)
m['save']=real_save; m['create']('tech')
check('6b rerun adopts NEW1 total inserts=1',fake.inserts==1 and json.load(open(d+'/streams-state.json'))['tech']['broadcast_id']=='NEW1')
# 7 atomic save failure leaves original intact
d=setup(); m=load_mod(d); orig=open(d+'/streams-state.json').read()
real_replace=os.replace; m['os'].replace=lambda a,b: (_ for _ in ()).throw(OSError(122,'quota'))
try: m['save']('streams-state.json',{'x':1})
except OSError: pass
m['os'].replace=real_replace
check('7 original state intact on save failure',open(d+'/streams-state.json').read()==orig)
print(f"{sum(1 for _,ok in results if ok)}/{len(results)} PASS")
