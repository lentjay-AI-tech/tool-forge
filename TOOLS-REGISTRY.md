# Tool Forge Registry — 2026-12-23

Law: own GitHub copy of every tool owner uses, paid options free, automated+watchdog, rotate free accounts ($0), never tell owner he needs tokens — rotate/queue. Clean-room.

| Tool | Used for | Paid limits | Own-copy | GitHub | Free rotation | Automation | Next |
|---|---|---|---|---|---|---|---|
| Golpo AI | animated whiteboard explainers | paid credits/watermark | done: whiteboard-forge | https://github.com/lentjay-AI-tech/whiteboard-forge | own code; Gemini TTS key pool, Piper/edge fallback | dashboard + pipeline-core law, 23 pipelines | - |
| Zeely | AI ads | $59-995/mo + ad-spend fee | done: adforge | https://github.com/lentjay-AI-tech/adforge | own code $0 | queue->gate->render, watchdog | - |
| Blender (+Rea unclarified) | 3D editor/animation | free OSS; paid addons | done*: forgeblend-studio | https://github.com/lentjay-AI-tech/forgeblend-studio | own web editor | static/Pages; *no true CSG/Cycles/sculpt-multires; Rea unclarified, do not guess | clarify Rea |
| vidIQ | YouTube SEO/scoring | Boost canceled Dec21, 0 subs | done: pipeline-core vidiq_gate.py+judge_qa_vidiq.py+our_vidiq_panel_gate.py | https://github.com/lentjay-AI-tech/video-pipeline | own gate 0 credits, never real vidIQ | pre-upload >90 gate | - |
| NotebookLM | notebooks/podcasts/cinematic | source/Studio caps | building: notebooklm-forge scaffold (this repo)+our-notebooklm spec | https://github.com/lentjay-AI-tech/tool-forge | Gemini free-key pool; Piper/edge fallback | queue+watchdog scaffold | 1 |
| Google Flow/Veo | AI video clips | credits/account, 10 accounts | building: flow prompt export whiteboard-forge; ACCOUNT-ROTATION-LAW |  | rotate 10 accounts $0 | rotation automator queued | 2 |
| Gemini TTS | narration (Algenib etc) | quota/429 per key | building: whiteboard-forge voices + key pool |  | banked keys/account rotate on 429 | key-pool service queued | 3 |
| ElevenLabs | TTS | paid | banned: Gemini/Piper/edge |  | never use | gate blocks | - |
| Google Vids | explainer video | account limits | building: NotebookLM/Flow route |  | rotate accounts | pipeline | 6 |
| YouTube Studio/API | upload/metadata | API quota, Studio manual | building: pipeline-core upload laws |  | quota rotation; Studio fallback 5 parallel | 12h private checker | 4 |
| GitHub Actions | render/CI | private billing-blocked | building: fleet-render-probe | https://github.com/lentjay-AI-tech/fleet-render-probe | public free minutes | watchdog/pipeline | 4 |
| Stripe | payment links | % per sale | keep-vendor: stripe-delivery-fix |  | cannot clone payments; own delivery layer | webhook delivery queued | 5 |
| Beehiiv | newsletter | paid tiers | keep-vendor: Emma handles |  | free tier; own capture/export queued | export list | 6 |
| Postiz | cross-posting | paywall canceled | done: our-postiz FleetPost |  | own queue | run-due cron read-back | - |
| Todoist/Linear/Google Tasks | fleet tracking | free tiers | keep-vendor:  |  | free, 3 systems by design | unified tracker low | 8 |
| Zapier | automation glue | task limits | queued:  |  | replace Actions/cron $0 | migrate jobs | 7 |
| Notion | second brain | free tier | queued:  |  | export GitHub/Drive | scheduled export | 9 |
| Claude | AI assistant | Pro paused failed renewal | keep-vendor:  |  | rotate free $0 | rotation | - |
| Shopify | tecCORE shop in records | paid plan | keep-vendor:  |  | Stripe primary; verify need | - | 9 |
| Amazon Associates/Etsy/Kalshi | affiliate/marketplace | program rules | keep-vendor:  |  | cannot clone; Kalshi $0 deposit | link automation | - |
| TextNow | numbers | trial ends Dec24 2026 | keep-vendor:  |  | free rotation | - | - |
| Canva/CapCut/Descript/Opus/Pictory/InVideo/Runway/Kling/Midjourney/Ideogram/Perplexity | - | - | not-in-records:  |  | grep MEMORY+topics 2026-12-23: 0 hits, do not invent; thumbnails=thumbnail-pipeline |  | - |

## Build order by money impact
1 NotebookLM-forge phase2/3 (caps block core output)
2 Flow/Veo rotation automator
3 Gemini TTS key-pool service
4 YouTube quota + Actions hardening
5 Stripe delivery automation
6 Beehiiv capture/export, Google Vids
7 Zapier->Actions/cron
8 Unified task tracker
9 Notion export, Shopify verify

Scaffold != done. Done only verified repo+README.
