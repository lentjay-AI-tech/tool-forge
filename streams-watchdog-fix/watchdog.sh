#!/bin/bash
# EDIT ATOMICALLY (write tmp + mv): bash reads running script by offset;
set -u
unset DBUS_SESSION_BUS_ADDRESS
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
mkdir -p "$XDG_RUNTIME_DIR" /var/lib/systemd/linger 2>/dev/null || true
chmod 700 "$XDG_RUNTIME_DIR" 2>/dev/null || true
touch "/var/lib/systemd/linger/$(id -un)" 2>/dev/null || true
systemctl() {
  local _a=() _x
  for _x in "$@"; do [ "$_x" = "--user" ] || _a+=("$_x"); done
  command systemctl --system "${_a[@]}"
}
BASE="/home/hatch/workspace/24-7-streams"
export HOME=/home/hatch # systemd: HOME unbound, set -u
exec 9>/tmp/wd.lock                                                                
flock -n 9 || exit 0
LOG="$BASE/logs/watchdog.log"
mkdir -p "$BASE/logs" 2>/dev/null
if ! python3 -c 'import os,sys; p=sys.argv[1]+"/.wd-probe"; open(p,"wb").write(b"x"*65536); os.remove(p)' "$BASE/logs" 2>/dev/null; then
  LOG="/tmp/24-7-streams-watchdog.log"
fi
PY="$HOME/workspace/youtube-tokens/venv/bin/python"
TOKDIR="$HOME/workspace/youtube-tokens"
ts() { date -Is; }

PY_OK=1
if ! "$PY" -c 'import google.oauth2.credentials, google.auth.transport.requests' 2>/dev/null; then
  if mkdir "$HOME/workspace/youtube-tokens/.venv-heal.lock" 2>/dev/null; then
    echo "$(ts) watchdog: venv missing/broken at $PY - recreating (google-auth requests)" >> "$LOG" 2>/dev/null || true
    python3 -m venv "$HOME/workspace/youtube-tokens/venv" >>"$LOG" 2>&1 && "$PY" -m pip install -q --disable-pip-version-check google-auth requests >>"$LOG" 2>&1 || true
    rmdir "$HOME/workspace/youtube-tokens/.venv-heal.lock" 2>/dev/null
  fi
  if "$PY" -c 'import google.oauth2.credentials, google.auth.transport.requests' 2>/dev/null; then
    echo "$(ts) watchdog: venv recreated OK" >> "$LOG" 2>/dev/null || true
  else
    PY_OK=0
    echo "$(ts) watchdog: ERROR venv unavailable at $PY - skipping API status + thumbnail retry this run" >> "$LOG" 2>/dev/null || true
  fi
fi
if [ -f /run/hatch/egress-tls/ca-bundle.pem ]; then
  export SSL_CERT_FILE=/run/hatch/egress-tls/ca-bundle.pem
  export REQUESTS_CA_BUNDLE=/run/hatch/egress-tls/ca-bundle.pem
fi
set -a; [ -f "$HOME/workspace/rabbit-hole-radio/live-streams/proxy.env" ] && . "$HOME/workspace/rabbit-hole-radio/live-streams/proxy.env"; set +a

changed=0
for f in "$BASE"/channels/*/units/*.service "$BASE"/units/*.service "$BASE"/units/*.timer; do
  [ -f "$f" ] || continue
  name="$(basename "$f")"
  if [ ! -f "/etc/systemd/system/$name" ]; then
    cp "$f" "/etc/systemd/system/$name"
    echo "$(ts) watchdog: re-created unit $name" >> "$LOG" 2>/dev/null || true
    changed=1
  fi
done
TUNNEL_SRC="$HOME/workspace/rabbit-hole-radio/live-streams/units/tunnel.service"
if [ ! -f /etc/systemd/system/rhr-live-tunnel.service ] && [ -f "$TUNNEL_SRC" ]; then
  cp "$TUNNEL_SRC" /etc/systemd/system/rhr-live-tunnel.service
  echo "$(ts) watchdog: re-created unit rhr-live-tunnel.service" >> "$LOG" 2>/dev/null || true
  changed=1
fi
if [ "$changed" = 1 ]; then
  systemctl daemon-reload
  for f in "$BASE"/channels/*/units/*.service "$BASE"/units/*.timer; do
    [ -f "$f" ] && systemctl enable "$(basename "$f")" >>"$LOG" 2>&1 || true
  done
  systemctl enable rhr-live-tunnel.service >>"$LOG" 2>&1 || true
  systemctl start streams-watchdog.timer >>"$LOG" 2>&1 || true
fi

if ! systemctl is-active --quiet rhr-live-tunnel.service; then
  if systemctl start rhr-live-tunnel.service; then
    echo "$(ts) watchdog: restarted shared tunnel" >> "$LOG" 2>/dev/null || true
  else
    echo "$(ts) watchdog: ERROR shared tunnel failed to start" >> "$LOG" 2>/dev/null || true
  fi
fi


while read -r ch prefix tok; do
  [ -n "$ch" ] || continue
  CDIR="$BASE/channels/$ch"
  [ -f "$CDIR/streams-config.json" ] || continue
  for slug in $(python3 -c "import json;print(' '.join(json.load(open('$CDIR/streams-config.json'))))" 2>/dev/null); do
    list="$CDIR/lists/$slug.txt"
    unit="${prefix}-live-${slug}.service"
    if [ -s "$list" ] && [ -f "$CDIR/streams-state.json" ]; then
      missing=$(python3 -c "
import re,os,sys
paths=re.findall(r\"file '([^']+)'\",open(sys.argv[1]).read())
print(' '.join(p for p in paths if not os.path.exists(p)))" "$list" 2>/dev/null)
      if [ -n "$missing" ]; then
        echo "$(ts) watchdog: $ch/$slug LOOP MEDIA MISSING: $missing — push not restarted, restore media" >> "$LOG" 2>/dev/null || true
        continue
      fi
      if ! systemctl is-active --quiet "$unit"; then
        systemctl start "$unit"
        echo "$(ts) watchdog: started push[$ch/$slug] (media present, service was down)" >> "$LOG" 2>/dev/null || true
        continue
      fi
      mainpid=$(systemctl show "$unit" -p MainPID --value 2>/dev/null)
      if [ -n "$mainpid" ] && [ "$mainpid" != "0" ] && ! pgrep -P "$mainpid" -x ffmpeg >/dev/null 2>&1; then
        sleep 8
        if ! pgrep -P "$mainpid" -x ffmpeg >/dev/null 2>&1; then
          echo "$(ts) watchdog: $ch/$slug unit active but NO ffmpeg child (MainPID $mainpid) — restarting push" >> "$LOG" 2>/dev/null || true
          systemctl restart "$unit"
          continue
        fi
      fi
      if [ "$PY_OK" != 1 ]; then echo "$(ts) watchdog: $ch/$slug status check skipped (venv unavailable) - push left running" >> "$LOG" 2>/dev/null || true; continue; fi
      out=$("$PY" "$BASE/ls_api.py" "$CDIR" "$TOKDIR/$tok" status "$slug" 2>/dev/null | head -1)
      case "$out" in
        *"lifeCycle: live"*) : ;;
        *quotaExceeded*|*"API ERROR"*|*"403"*)
          echo "$(ts) watchdog: $ch/$slug status unknown ($out) — quota/API error, push left running" >> "$LOG" 2>/dev/null || true ;;
        *"lifeCycle: complete"*)
          echo "$(ts) watchdog: $ch/$slug broadcast COMPLETE -> $out ; recreating broadcast" >> "$LOG" 2>/dev/null || true
          if "$PY" "$BASE/ls_api.py" "$CDIR" "$TOKDIR/$tok" create "$slug" >> "$LOG" 2>&1; then
            "$PY" "$BASE/ls_api.py" "$CDIR" "$TOKDIR/$tok" thumb "$slug" >> "$LOG" 2>&1 || true
            systemctl restart "$unit"
            echo "$(ts) watchdog: $ch/$slug recreated + push restarted" >> "$LOG" 2>/dev/null || true
          else
            echo "$(ts) watchdog: ERROR $ch/$slug broadcast recreation FAILED (see above) — will retry next run" >> "$LOG" 2>/dev/null || true
          fi ;;
        *) echo "$(ts) watchdog: $ch/$slug not live -> $out ; restarting push" >> "$LOG" 2>/dev/null || true
           true ;; # never kill healthy
      esac
    fi
  done
  if [ "$PY_OK" = 1 ]; then
  "$PY" - "$CDIR" "$TOKDIR/$tok" <<'PYEOF' >> "$LOG" 2>&1 || true
import json, os, sys
sys.path.insert(0, '/home/hatch/workspace/24-7-streams')
os.environ.setdefault('X', '1')
import importlib.util
spec = importlib.util.spec_from_file_location('ls_api_generic', '/home/hatch/workspace/24-7-streams/ls_api.py')
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession
cdir, tokpath = sys.argv[1], sys.argv[2]
sp = os.path.join(cdir, 'streams-state.json')
if not os.path.exists(sp): sys.exit(0)
st = json.load(open(sp))
tok = json.load(open(tokpath))
creds = Credentials(token=tok.get('token') or tok.get('access_token'),
                    refresh_token=tok.get('refresh_token'),
                    token_uri='https://oauth2.googleapis.com/token',
                    client_id=tok.get('client_id'),
                    client_secret=tok.get('client_secret'),
                    scopes=tok.get('scopes'))
s = AuthorizedSession(creds)
for slug, info in st.items():
    if info.get('thumb_set'): continue
    path = os.path.join(cdir, 'thumbs', f'{slug}.jpg')
    if not os.path.exists(path): continue
    img = open(path, 'rb').read()
    r = s.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={info['broadcast_id']}",
               data=img, headers={'Content-Type': 'image/jpeg', 'Content-Length': str(len(img))})
    print(f'thumb retry {cdir}/{slug} -> {r.status_code}')
    if r.status_code == 200:
        info['thumb_set'] = True
        try:  # atomic: truncating open('w') under quota corrupts state
            t = sp + '.tmp'
            with open(t, 'w') as f: f.write(json.dumps(st, indent=1)); f.flush(); os.fsync(f.fileno())
            os.replace(t, sp)
        except OSError as e: print(f'thumb state save failed (quota?) {e}; state intact')
    break  # one per channel per run — velocity limit
PYEOF
  fi
done < "$BASE/channels.map"
[ "$PY_OK" = 1 ] && timeout 120 flock -n "$BASE/.playlist-sync.lock" "$PY" "$BASE/playlist_sync.py" >> "$LOG" 2>&1 || true
echo "$(ts) watchdog: run complete" >> "$LOG" 2>/dev/null || true
