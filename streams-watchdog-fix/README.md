# Streams duplicate-broadcast fix — 2026-12-23

Root cause: `ls_api.py create` inserted+bound a new broadcast, THEN saved
`streams-state.json`. Disk quota (Errno 122) failed the save, state kept
pointing at the old `complete` broadcast, so every ~15m watchdog run passed
the prev-complete guard and created another duplicate (6 sets, 2026-12-23
13:10-14:00Z). RHR `ls_api.py` had no prev guard at all. Watchdog thumb-retry
used truncating `open(sp,'w')` (quota could corrupt state).

Fix (all 3 files here):
1. Fail-closed preflight: 64KB state-dir write probe BEFORE any YouTube
   mutation; unwritable -> exit 7, zero API calls, zero creates.
2. Adopt dedupe: list broadcasts, adopt any non-complete exact-title or
   same-bound-stream broadcast (live first, earliest) instead of creating.
   A save failure after insert self-heals next run via API adoption.
3. Atomic saves: tmp+fsync+replace+readback; journal to /tmp+/dev/shm on
   post-insert save failure (exit 8).
4. RHR: added prev-broadcast guard. Watchdog: atomic thumb state save.

Proof: mock tests 9/9 (preflight zero-API, adopt live/renamed, single
create, prev-live refuse, save-fail rerun total inserts=1, atomic intact);
RHR adopt test PASS.

Install (BLOCKED 2026-12-23: workspace quota hard-full, even 1-byte write
Errno 122; originals verified intact by sha256): when quota clears, copy
ls_api.py -> ~/workspace/24-7-streams/ls_api.py,
rhr_ls_api.py -> ~/workspace/rabbit-hole-radio/live-streams/ls_api.py,
watchdog.sh -> ~/workspace/24-7-streams/watchdog.sh, then kill the
/tmp/wd.lock holder (bridge stopgap holding watchdog off since 2026-12-23
~09:47 ET) and run watchdog once: first create calls adopt the live IDs.

Live 4/5 (API-verified 2026-12-23): CFB retailers UGmhP-uEFTk, CFB tech
Mc0YbRW3w7w, CFB airlines VWVnT-boehc, SSC main tdYD0f14cMg. RHR factories
IvJepR6ouSE complete (blank/static gate, no real footage).
Orphan ready duplicates 24 (6/slug, owner exact approval to delete):
retailers YdgfRC1wOAA ADBwBXHf3EA uaJAiFOw9qU GPCgI5LgYWc ZiG6Dvc4-Pc gVqLKqDiFbc;
tech 9vkeyKP-dWk m2r5mFC2jmw Qtg-l6h8dnM 0Z5Y2zKDDF0 GdRo1AQviQ0 PVunyEXH1ik;
airlines 4q8f7c7uhNQ sOUnqR1UG_Y RaOAE9kb9S4 bsnpc_KY4SE itZ-qJK_Q2U rNjdxUlE4B4;
ssc AGgsd1Y1AZ0 8fz_EJB7Cdg E_APmQX9shA gU_k_rV0PlI 3sFWrziJdes 4EPXhffwnlA.
