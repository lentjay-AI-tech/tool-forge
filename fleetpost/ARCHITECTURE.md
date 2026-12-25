# FleetPost — reverse-engineering notes + our build

Owner order 2026-12-10: not paying for Postiz. Reverse-engineer it through
GitHub, make our own version, post EVERYWHERE the fleet posts.

## What Postiz is (studied, not copied)
- Repo: github.com/gitroomhq/postiz-app, AGPL-3.0, ~42K stars (2026-11-27).
  Clean-room: we studied public architecture descriptions only; no code reused,
  so no AGPL obligation attaches to FleetPost.
- Stack: pnpm/TypeScript monorepo — Next.js frontend, NestJS backend,
  `apps/orchestrator` Temporal workers (scheduled posts = durable workflows
  with retries), Prisma over PostgreSQL, Redis, Temporal + its own Postgres +
  Elasticsearch. Self-host minimum ~2 vCPU / 2 GB, 8 containers.
- Model: connect channels via per-platform OAuth → write once → per-platform
  provider modules (`libraries/nestjs-libraries/src/integrations/social/*.provider.ts`,
  one class per network: identifier, name, max length, post method) →
  calendar/schedule (draft/schedule/now) → analytics pull-back → team/approvals,
  public API + MCP tools (integrationList, integrationSchema,
  integrationSchedulePostTool) for agents, Zapier/Make/n8n hooks.
- Platforms: X, LinkedIn, Reddit, Instagram, Facebook, YouTube, TikTok,
  Pinterest, Threads, Bluesky, Mastodon, Discord, Slack, Dribbble + cookie-based
  via Chrome extension.
- REA check: our Reverse Engineer Anything (morluto, ~/workspace/rea) is set up
  and verified, but it is a binary/Ghidra reverse-engineering tool — not
  applicable to a web app's architecture. Not used; didn't block.

## What we built instead (same model, fleet-sized, $0)
One Python file + sqlite. Postiz's 8 containers collapse to: queue table
(= calendar), deliveries table (= ledger + Temporal's retry state), adapter
registry (= provider modules), run-due loop (= orchestrator; cron/Zapier/
GitHub Actions can drive it). Adding a platform = 1 adapter class + register.

- `fleetpost.py` — CLI: add / run-due / list / calendar / channels.
  Per-platform captions (`--caption tiktok="..."`), scheduled_at, media
  local path + optional public media_url (Drive) for Graph/Pinterest.
- Adapters: youtube (REAL — token refresh + resumable upload, 18 token
  channels, native publishAt scheduling, oembed verify read-back),
  tiktok (Content Posting API if TIKTOK_ACCESS_TOKEN; else exact
  needs_browser payload for the saved-login browser route),
  instagram/facebook/threads (Meta Graph code, env-gated),
  x (API v2, env-gated), pinterest (API v5, env-gated),
  webhook (Zapier catch-hook escape hatch for anywhere else), dryrun.
  Env-gated adapters return `needs_credentials` with the exact variable
  names — never a fake "posted".
- vidIQ gate: `--gate` runs pipeline-core vidiq_gate before queueing
  (score+fix, rating before->after printed; gate failure = HOLD).
- `channels.json` — 17 fleet channels x platform handles (handles for
  non-YouTube platforms are the fleet naming convention; verify each
  account exists before first live post to it).
- `calendar.html` generated from the queue (calendar/queue view).
- Ledger: every delivery row = platform, channel, status, URL, error,
  attempts. Verify read-back before status=posted (YouTube oembed).

## Cost proof
$0: stdlib + requests on this box, sqlite, existing YouTube OAuth tokens,
free-tier platform APIs, optional Zapier free catch-hook. No Postiz plan,
no trial, no server. Postiz Cloud would be a paid subscription; self-hosting
Postiz would still need a 2 GB+ always-on host + per-platform OAuth apps.

## Honest stubs / next steps
- TikTok/IG/FB/Threads/X/Pinterest live posting needs each platform's
  developer app + tokens (owner hands: app creation/approval). Until then:
  TikTok via browser route, others via webhook/Zapier or browser.
- YouTube quota: shared daily quota; quota 403 = Law 12 Studio route.
- Analytics pull-back, team approvals, AI caption generation: not in v1
  (our vidIQ space already covers analytics).
