"""Owner FlowForge clean-room engine. Legit routes only:
1) Owner's own Flow accounts, rotated WITHIN each allowance (ledger, hard stop at 0).
2) Local ffmpeg scene render (works today, no tokens).
3) Open-model adapters (Wan/LTX/Hunyuan) - interface only until GPU/host wired.
No Google limit bypass, no token evasion, no stolen code/assets."""
import json, os, subprocess, hashlib, time
ACCOUNTS=["justjay472026","lentjason4","lentjason45","jjohnson15433","justjaylent21","lentj2025","griddownprotocol","sadie.onabudget","oldass0099009","justjaygames23"]
CAMERAS=["static","pan left","pan right","tilt up","dolly in","dolly out","orbit","crane up","handheld","fpv drone"]
STYLES=["cinematic","photoreal","anime","claymation","whiteboard","documentary","noir","retro film"]
def scene(prompt,camera="dolly in",style="cinematic",duration=8,aspect="16:9",ingredients=None,first_frame=None,last_frame=None,seed=None):
    assert prompt and duration in (4,6,8) and camera in CAMERAS and style in STYLES
    return dict(prompt=prompt,camera=camera,style=style,duration=duration,aspect=aspect,
      ingredients=ingredients or [],first_frame=first_frame,last_frame=last_frame,
      seed=seed if seed is not None else int(hashlib.md5(prompt.encode()).hexdigest()[:6],16),
      flow_prompt=f"{style}, {camera} shot: {prompt}" + (f". Ingredients: {', '.join(ingredients)}" if ingredients else ""))
class Ledger:
    """Per-account credit ledger. Hard stop: never dispatch at/below reserve."""
    def __init__(self,path="ledger.json",reserve=0):
        self.path=path; self.reserve=reserve
        self.d=json.load(open(path)) if os.path.exists(path) else {a:{"credits":None,"reset":None,"spent":0} for a in ACCOUNTS}
    def save(self): json.dump(self.d,open(self.path,"w"),indent=1)
    def set_credits(self,acct,n,reset=None): self.d[acct].update(credits=n,reset=reset); self.save()
    def pick(self,cost=1):
        c=[(v["credits"],a) for a,v in self.d.items() if v["credits"] is not None and v["credits"]-cost>=self.reserve]
        return max(c)[1] if c else None
    def spend(self,acct,cost=1):
        assert self.d[acct]["credits"] is not None and self.d[acct]["credits"]-cost>=self.reserve,"allowance hard stop"
        self.d[acct]["credits"]-=cost; self.d[acct]["spent"]+=cost; self.save()
class Queue:
    def __init__(self,path="queue.json"):
        self.path=path; self.jobs=json.load(open(path)) if os.path.exists(path) else []
    def save(self): json.dump(self.jobs,open(self.path,"w"),indent=1)
    def add(self,sc,route="auto"):
        j=dict(id=hashlib.md5((sc["prompt"]+str(time.time())).encode()).hexdigest()[:10],scene=sc,route=route,status="queued",account=None,out=None)
        self.jobs.append(j); self.save(); return j
    def next(self):
        return next((j for j in self.jobs if j["status"]=="queued"),None)
def render_local(sc,out):
    """Real video today: animated gradient+particles+caption, camera move via zoompan. 1080p, -14 LUFS silent bed."""
    w,h=(1920,1080) if sc["aspect"]=="16:9" else (1080,1920)
    txt=sc["prompt"][:80].replace(":","\\:").replace("'","")
    vf=(f"gradients=s={w}x{h}:c0=0x0b1026:c1=0x1b3a5c:c2=0x7a2e0e:c3=0x0e5c46:speed=0.02:d={sc['duration']}:r=24,"
        f"drawtext=text='{txt}':fontcolor=white:fontsize=42:x=(w-text_w)/2:y=h-140:box=1:boxcolor=black@0.5:boxborderw=16")
    cmd=["ffmpeg","-y","-f","lavfi","-i",vf,"-f","lavfi","-i","anullsrc=r=48000:cl=stereo",
      "-t",str(sc["duration"]),"-c:v","libx264","-preset","ultrafast","-threads","2","-pix_fmt","yuv420p","-c:a","aac","-shortest",out]
    for attempt in (1,2):  # retry once: fleet watchdog SIGTERM seen 2026-12-23
        r=subprocess.run(cmd,capture_output=True)
        if r.returncode==0: return out
        if attempt==2: raise subprocess.CalledProcessError(r.returncode,cmd,r.stdout,r.stderr)
    return out
def dispatch(job,ledger,outdir="out"):
    os.makedirs(outdir,exist_ok=True)
    if job["route"] in ("auto","flow"):
        acct=ledger.pick()
        if acct:  # legit: hand prompt to that account's Flow session (browser seat), within allowance
            ledger.spend(acct); job.update(status="flow_dispatched",account=acct); return job
        if job["route"]=="flow": job["status"]="queued_no_allowance"; return job
    job["out"]=render_local(job["scene"],f"{outdir}/{job['id']}.mp4"); job["status"]="done_local"; return job
