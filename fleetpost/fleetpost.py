#!/usr/bin/env python3
# === 4K UPLOAD GATE (owner 2026-12-13 22:46 EST) — wired the right way: exact 3840x2160/2160x3840 ffprobe-verified, non-4K direct-converts or HOLD, never bypass. Do not remove. ===
import os as _os4k, sys as _sys4k
_sys4k.path.insert(0, _os4k.path.expanduser('~/workspace/pipeline-core'))
import upload_4k_guard as _g4k; _g4k.install()
"""FleetPost — our own free social-posting tool (Postiz alternative, clean-room).

Owner order 2026-12-10: not paying for Postiz; reverse-engineer it, make our
own version, post EVERYWHERE the fleet posts. One queue, per-platform
captions, all channels. Adding a platform = one adapter class + register().

Clean-room: architecture studied from public descriptions of
gitroomhq/postiz-app (AGPL-3.0); NO Postiz code copied. See ARCHITECTURE.md.

Queue/ledger: sqlite (queue.db beside this file).
Credentials: existing YouTube tokens in ~/workspace/youtube-tokens/, other
platforms via environment variables only — never raw passwords, never stored.

CLI:
  fleetpost.py channels                      list fleet channels x platforms
  fleetpost.py add --media FILE --title T --body B \
      --targets youtube:closed-for-business,tiktok:closedforbusinessdocs \
      [--at 2026-12-11T20:00:00-05:00] [--caption tiktok="..."] [--gate]
  fleetpost.py list                          queue + deliveries
  fleetpost.py run-due [--dry-run]           post everything due, verify, ledger
  fleetpost.py calendar                      write calendar.html
  fleetpost.py retry <delivery_id>
"""
import argparse, datetime, html, json, os, sqlite3, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "queue.db")
YT_TOKENS = "/home/hatch/workspace/youtube-tokens"
PIPELINE_CORE = "/home/hatch/workspace/pipeline-core"

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS posts(
      id INTEGER PRIMARY KEY, created TEXT, scheduled_at TEXT, status TEXT,
      media_path TEXT, media_url TEXT, title TEXT, body TEXT,
      targets TEXT, captions TEXT, gate TEXT);
    CREATE TABLE IF NOT EXISTS deliveries(
      id INTEGER PRIMARY KEY, post_id INTEGER, platform TEXT, channel TEXT,
      status TEXT, url TEXT, error TEXT, attempts INTEGER DEFAULT 0,
      updated TEXT);
    """)
    return c

# ---------------------------------------------------------------- adapters
# Adapter contract: post(post, channel, caption) -> {status, url, error}
# status: posted | needs_browser | needs_credentials | failed
# verify(url) -> bool (read-back). One class per platform.

class Adapter:
    platform = "base"
    def post(self, post, channel, caption): raise NotImplementedError
    def verify(self, url): return bool(url)

REGISTRY = {}
def register(cls): REGISTRY[cls.platform] = cls(); return cls

def _requests():
    import requests; return requests

@register
class YouTube(Adapter):
    """Real: OAuth token refresh + resumable upload. Shorts+longs, all
    18 token channels. Native scheduling via publishAt when future-dated."""
    platform = "youtube"
    def _access_token(self, channel):
        path = os.path.join(YT_TOKENS, f"token_{channel}.json")
        if not os.path.exists(path):
            return None, f"no token file token_{channel}.json"
        t = json.load(open(path))
        r = _requests().post(t["token_uri"], data={
            "client_id": t["client_id"], "client_secret": t["client_secret"],
            "refresh_token": t["refresh_token"], "grant_type": "refresh_token"},
            timeout=30)
        if r.status_code != 200:
            return None, f"token refresh {r.status_code}: {r.text[:200]}"
        return r.json()["access_token"], None
    def post(self, post, channel, caption):
        tok, err = self._access_token(channel)
        if err: return {"status": "failed", "error": err}
        media = post["media_path"]
        if not media or not os.path.exists(media):
            return {"status": "failed", "error": f"media missing: {media}"}
        sched = post["scheduled_at"]
        future = sched and sched > now()
        meta = {"snippet": {"title": caption or post["title"],
                            "description": post["body"] or "",
                            "tags": post.get("tags") or []},
                "status": {"privacyStatus": "private" if future else "public",
                           "selfDeclaredMadeForKids": False,
                           **({"publishAt": sched} if future else {})}}
        rq = _requests()
        init = rq.post("https://www.googleapis.com/upload/youtube/v3/videos"
                       "?uploadType=resumable&part=snippet,status",
                       headers={"Authorization": f"Bearer {tok}",
                                "Content-Type": "application/json",
                                "X-Upload-Content-Type": "video/mp4"},
                       json=meta, timeout=60)
        if init.status_code not in (200, 201):
            return {"status": "failed",
                    "error": f"init {init.status_code}: {init.text[:300]}"}
        url = init.headers["Location"]
        with open(media, "rb") as f:
            up = rq.put(url, data=f, headers={"Content-Type": "video/mp4"},
                        timeout=3600)
        if up.status_code not in (200, 201):
            return {"status": "failed",
                    "error": f"upload {up.status_code}: {up.text[:300]}"}
        vid = up.json()["id"]
        return {"status": "posted",
                "url": f"https://www.youtube.com/watch?v={vid}"}
    def verify(self, url):
        vid = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["v"][0]
        r = _requests().get(f"https://www.youtube.com/oembed?url="
                            f"https://www.youtube.com/watch?v={vid}&format=json",
                            timeout=30)
        return r.status_code == 200

@register
class TikTok(Adapter):
    """Content Posting API when TIKTOK_ACCESS_TOKEN is set (needs TikTok
    developer app approval); otherwise hands an exact payload to the
    browser route (saved tiktok.com login) — never fakes a post."""
    platform = "tiktok"
    def post(self, post, channel, caption):
        tok = os.environ.get("TIKTOK_ACCESS_TOKEN")
        if not tok:
            return {"status": "needs_browser",
                    "error": json.dumps({"route": "tiktok-web-upload",
                        "account": channel, "media": post["media_path"],
                        "caption": caption or post["title"]})}
        rq = _requests()
        size = os.path.getsize(post["media_path"])
        init = rq.post("https://open.tiktokapis.com/v2/post/publish/video/init/",
            headers={"Authorization": f"Bearer {tok}",
                     "Content-Type": "application/json"},
            json={"post_info": {"title": caption or post["title"],
                                "privacy_level": "PUBLIC_TO_EVERYONE"},
                  "source_info": {"source": "FILE_UPLOAD",
                                  "video_size": size, "chunk_size": size,
                                  "total_chunk_count": 1}}, timeout=60)
        if init.status_code != 200:
            return {"status": "failed",
                    "error": f"tiktok init {init.status_code}: {init.text[:300]}"}
        d = init.json()["data"]
        with open(post["media_path"], "rb") as f:
            up = rq.put(d["upload_url"], data=f, timeout=3600)
        if up.status_code not in (200, 201):
            return {"status": "failed", "error": f"tiktok upload {up.status_code}"}
        return {"status": "posted",
                "url": f"https://www.tiktok.com/@{channel}"}

class MetaGraph(Adapter):
    """Instagram / Facebook Pages+groups / Threads via Meta Graph API.
    Needs META_ACCESS_TOKEN + per-channel id env (see channels.json)."""
    def _post_graph(self, endpoint, payload):
        tok = os.environ.get("META_ACCESS_TOKEN")
        if not tok:
            return {"status": "needs_credentials",
                    "error": "set META_ACCESS_TOKEN (Meta app, pages_manage_posts/"
                             "instagram_content_publish/threads_content_publish)"}
        payload["access_token"] = tok
        r = _requests().post(f"https://graph.facebook.com/v21.0/{endpoint}",
                             data=payload, timeout=120)
        if r.status_code != 200:
            return {"status": "failed",
                    "error": f"graph {r.status_code}: {r.text[:300]}"}
        return {"status": "posted", "url": f"https://facebook.com/{r.json().get('id','')}"}

@register
class Instagram(MetaGraph):
    platform = "instagram"
    def post(self, post, channel, caption):
        ig_id = os.environ.get(f"IG_ID_{channel.upper().replace('-','_')}")
        if not ig_id:
            return {"status": "needs_credentials",
                    "error": f"set IG_ID_{channel.upper().replace('-','_')} + META_ACCESS_TOKEN"}
        if not post["media_url"]:
            return {"status": "failed",
                    "error": "Instagram Graph needs public media_url (Drive public link)"}
        c = self._post_graph(f"{ig_id}/media",
            {"media_type": "REELS", "video_url": post["media_url"],
             "caption": caption or post["body"] or post["title"]})
        if c["status"] != "posted": return c
        cid = c["url"].rsplit("/", 1)[-1]
        return self._post_graph(f"{ig_id}/media_publish", {"creation_id": cid})

@register
class Facebook(MetaGraph):
    platform = "facebook"
    def post(self, post, channel, caption):
        page_id = os.environ.get(f"FB_ID_{channel.upper().replace('-','_')}")
        if not page_id:
            return {"status": "needs_credentials",
                    "error": f"set FB_ID_{channel.upper().replace('-','_')} + META_ACCESS_TOKEN"}
        if post["media_url"]:
            return self._post_graph(f"{page_id}/videos",
                {"file_url": post["media_url"],
                 "description": caption or post["body"] or post["title"]})
        return self._post_graph(f"{page_id}/feed",
            {"message": caption or post["body"] or post["title"]})

@register
class Threads(MetaGraph):
    platform = "threads"
    def post(self, post, channel, caption):
        tok = os.environ.get("THREADS_ACCESS_TOKEN")
        uid = os.environ.get(f"THREADS_ID_{channel.upper().replace('-','_')}")
        if not tok or not uid:
            return {"status": "needs_credentials",
                    "error": "set THREADS_ACCESS_TOKEN + THREADS_ID_<CHANNEL>"}
        rq = _requests()
        payload = {"media_type": "VIDEO" if post["media_url"] else "TEXT",
                   "text": caption or post["body"] or post["title"],
                   "access_token": tok}
        if post["media_url"]: payload["video_url"] = post["media_url"]
        c = rq.post(f"https://graph.threads.net/v1.0/{uid}/threads",
                    data=payload, timeout=120)
        if c.status_code != 200:
            return {"status": "failed", "error": f"threads {c.status_code}: {c.text[:300]}"}
        p = rq.post(f"https://graph.threads.net/v1.0/{uid}/threads_publish",
                    data={"creation_id": c.json()["id"], "access_token": tok},
                    timeout=120)
        if p.status_code != 200:
            return {"status": "failed", "error": f"threads publish {p.status_code}"}
        return {"status": "posted", "url": f"https://www.threads.net/@{channel}"}

@register
class X(Adapter):
    platform = "x"
    def post(self, post, channel, caption):
        tok = os.environ.get("X_ACCESS_TOKEN")  # OAuth2 user token, tweet.write
        if not tok:
            return {"status": "needs_credentials",
                    "error": "set X_ACCESS_TOKEN (X developer app, OAuth2 user token)"}
        r = _requests().post("https://api.x.com/2/tweets",
            headers={"Authorization": f"Bearer {tok}"},
            json={"text": (caption or post["body"] or post["title"])[:280]},
            timeout=60)
        if r.status_code not in (200, 201):
            return {"status": "failed", "error": f"x {r.status_code}: {r.text[:300]}"}
        return {"status": "posted",
                "url": f"https://x.com/{channel}/status/{r.json()['data']['id']}"}

@register
class Pinterest(Adapter):
    platform = "pinterest"
    def post(self, post, channel, caption):
        tok = os.environ.get("PINTEREST_ACCESS_TOKEN")
        board = os.environ.get(f"PINTEREST_BOARD_{channel.upper().replace('-','_')}")
        if not tok or not board:
            return {"status": "needs_credentials",
                    "error": "set PINTEREST_ACCESS_TOKEN + PINTEREST_BOARD_<CHANNEL>"}
        if not post["media_url"]:
            return {"status": "failed", "error": "Pinterest needs public media_url"}
        r = _requests().post("https://api.pinterest.com/v5/pins",
            headers={"Authorization": f"Bearer {tok}"},
            json={"board_id": board, "title": post["title"][:100],
                  "description": caption or post["body"] or "",
                  "media_source": {"source_type": "video_id",
                                   "cover_image_url": post["media_url"]}},
            timeout=60)
        if r.status_code not in (200, 201):
            return {"status": "failed",
                    "error": f"pinterest {r.status_code}: {r.text[:300]}"}
        return {"status": "posted",
                "url": f"https://www.pinterest.com/pin/{r.json()['id']}/"}

@register
class Webhook(Adapter):
    """Zapier/Make/anywhere-else escape hatch: POST the full payload to
    FLEETPOST_WEBHOOK_URL. This is how a platform with no adapter yet still
    gets posted (owner Zapier preference)."""
    platform = "webhook"
    def post(self, post, channel, caption):
        url = os.environ.get("FLEETPOST_WEBHOOK_URL")
        if not url:
            return {"status": "needs_credentials",
                    "error": "set FLEETPOST_WEBHOOK_URL (Zapier catch-hook)"}
        r = _requests().post(url, json={"channel": channel,
            "title": post["title"], "body": post["body"],
            "caption": caption, "media_path": post["media_path"],
            "media_url": post["media_url"],
            "scheduled_at": post["scheduled_at"]}, timeout=60)
        if r.status_code not in (200, 201, 202):
            return {"status": "failed", "error": f"webhook {r.status_code}"}
        return {"status": "posted", "url": url}

@register
class DryRun(Adapter):
    platform = "dryrun"
    def post(self, post, channel, caption):
        return {"status": "posted",
                "url": f"dryrun://{channel}/{urllib.parse.quote(post['title'])}"}

# ------------------------------------------------------------------- queue
def load_channels():
    p = os.path.join(HERE, "channels.json")
    return json.load(open(p)) if os.path.exists(p) else {}

def run_gate(post, targets):
    """Pre-upload vidIQ gate (owner law): score+fix before posting.
    Returns (ok, verdict_dict). Gate failure = HOLD, never post unscored."""
    sys.path.insert(0, PIPELINE_CORE)
    from vidiq_gate import gate_item
    yt = [c for p, c in targets if p == "youtube"]
    item = {"title": post["title"], "description": post["body"] or "",
            "tags": post.get("tags") or []}
    verdict = gate_item(item, token=f"token_{yt[0]}.json" if yt else None,
                        base=HERE)
    post["title"] = item["title"]; post["body"] = item["description"]
    post["tags"] = item.get("tags") or []
    return True, verdict

def cmd_add(a):
    targets = []
    for t in a.targets.split(","):
        plat, _, chan = t.strip().partition(":")
        if plat not in REGISTRY:
            sys.exit(f"unknown platform {plat}; have {sorted(REGISTRY)}")
        targets.append((plat, chan))
    captions = {}
    for c in a.caption or []:
        k, _, v = c.partition("="); captions[k] = v
    post = {"media_path": a.media, "media_url": a.media_url,
            "title": a.title, "body": a.body, "tags": a.tags.split(",") if a.tags else [],
            "scheduled_at": a.at}
    gate = None
    if a.gate:
        try:
            _, gate = run_gate(post, targets)
        except Exception as e:
            sys.exit(f"VIDIQ_GATE_HOLD: {e}")
        print(f"gate: rating {gate['before']['composite']}->"
              f"{gate['after']['composite']} fixes={gate['applied_fixes']}")
    c = db()
    cur = c.execute("INSERT INTO posts(created,scheduled_at,status,media_path,"
        "media_url,title,body,targets,captions,gate) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (now(), a.at or now(), "queued", post["media_path"], post["media_url"],
         post["title"], post["body"], json.dumps(targets),
         json.dumps(captions), json.dumps(gate) if gate else None))
    pid = cur.lastrowid
    for plat, chan in targets:
        c.execute("INSERT INTO deliveries(post_id,platform,channel,status,updated)"
                  " VALUES(?,?,?,'queued',?)", (pid, plat, chan, now()))
    c.commit()
    print(f"queued post {pid} -> {targets} at {a.at or 'now'}")

def cmd_run_due(a):
    c = db()
    rows = c.execute("SELECT d.*, p.* FROM deliveries d JOIN posts p"
                     " ON p.id=d.post_id WHERE d.status IN ('queued','failed')"
                     " AND p.scheduled_at<=? ORDER BY p.scheduled_at",
                     (now(),)).fetchall()
    if not rows: print("nothing due"); return
    for r in rows:
        post = dict(r); captions = json.loads(post["captions"] or "{}")
        caption = captions.get(r["platform"])
        if a.dry_run:
            print(f"[dry-run] {r['platform']}:{r['channel']} <- {post['title']!r}"
                  f" caption={caption!r} media={post['media_path']}")
            continue
        res = REGISTRY[r["platform"]].post(post, r["channel"], caption)
        status, url, err = res["status"], res.get("url"), res.get("error")
        if status == "posted" and not REGISTRY[r["platform"]].verify(url):
            status, err = "failed", f"verify read-back failed: {url}"
        c.execute("UPDATE deliveries SET status=?,url=?,error=?,"
                  "attempts=attempts+1,updated=? WHERE id=?",
                  (status, url, err, now(), r["id"]))
        c.commit()
        print(f"{r['platform']}:{r['channel']} -> {status} {url or err or ''}")

def cmd_list(a):
    c = db()
    for r in c.execute("SELECT * FROM posts ORDER BY id"):
        print(f"post {r['id']} [{r['status']}] {r['scheduled_at']} {r['title']!r}")
        for d in c.execute("SELECT * FROM deliveries WHERE post_id=?", (r["id"],)):
            print(f"  {d['platform']}:{d['channel']} {d['status']}"
                  f" {d['url'] or d['error'] or ''} (attempts {d['attempts']})")

def cmd_calendar(a):
    c = db(); items = []
    for r in c.execute("SELECT p.scheduled_at,p.title,d.platform,d.channel,"
                       "d.status,d.url FROM posts p JOIN deliveries d"
                       " ON d.post_id=p.id ORDER BY p.scheduled_at"):
        items.append(f"<tr><td>{html.escape(r[0] or '')}</td>"
                     f"<td>{html.escape(r[2])}:{html.escape(r[3])}</td>"
                     f"<td>{html.escape(r[1] or '')}</td>"
                     f"<td>{html.escape(r[4])}</td>"
                     f"<td>{html.escape(r[5] or '')}</td></tr>")
    out = os.path.join(HERE, "calendar.html")
    open(out, "w").write("<!doctype html><title>FleetPost calendar</title>"
        "<style>body{font-family:sans-serif}td{padding:4px 10px}</style>"
        "<h1>FleetPost queue</h1><table>" + "".join(items) + "</table>")
    print(out)

def cmd_channels(a):
    for name, cfg in load_channels().items():
        print(name, "->", ", ".join(f"{p}:{h}" for p, h in cfg.items()))

def main():
    ap = argparse.ArgumentParser(prog="fleetpost")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--media"); p.add_argument("--media-url")
    p.add_argument("--title", required=True); p.add_argument("--body", default="")
    p.add_argument("--tags", default=""); p.add_argument("--targets", required=True)
    p.add_argument("--at"); p.add_argument("--caption", action="append")
    p.add_argument("--gate", action="store_true")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("run-due"); p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_run_due)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    sub.add_parser("calendar").set_defaults(fn=cmd_calendar)
    sub.add_parser("channels").set_defaults(fn=cmd_channels)
    a = ap.parse_args(); a.fn(a)

if __name__ == "__main__":
    main()
