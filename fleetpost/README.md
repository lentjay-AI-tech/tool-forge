# FleetPost — our own Postiz, $0

One queue, every platform, every fleet channel. Clean-room build
(see ARCHITECTURE.md for the Postiz reverse-engineering notes).

```bash
python3 fleetpost.py channels
python3 fleetpost.py add --media short.mp4 --title "..." --body "..." \
  --targets youtube:closed-for-business,tiktok:closedforbusinessdocs,instagram:closedforbusinessdocs,facebook:closed-for-business,x:closedforbusinessdocs,threads:closedforbusinessdocs,pinterest:closedforbusinessdocs \
  --caption tiktok="..." --at 2026-12-11T20:00:00-05:00 --gate
python3 fleetpost.py run-due          # post due, verify read-back, ledger
python3 fleetpost.py list             # queue + delivery ledger
python3 fleetpost.py calendar         # calendar.html
```

Platforms: youtube (live, 18 token channels), tiktok (API or browser route),
instagram, facebook, threads, x, pinterest (env-credential gated, exact
variable names reported when missing), webhook (Zapier catch-hook = anywhere
else). Adding a platform = 1 adapter class + `register()` in fleetpost.py.

Laws wired: pre-upload vidIQ gate (`--gate`, HOLD on failure), verify
read-back before `posted`, numbers as digits in captions is caller's job,
no generic captions — per-platform caption overrides supported.
Credentials: existing YouTube tokens + env vars only. Never passwords.
Drive it from cron / Zapier / GitHub Actions: `run-due` is idempotent per
delivery status.
