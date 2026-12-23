# notebooklm-forge (scaffold, NOT done)
Clean-room NotebookLM-class: sources -> key points -> 2-host+caller script -> gate -> TTS queue.
Phase1 done in scaffold: ingest/chunk/script/gate/manifest/watchdog, stdlib, tests.
Phase2 queued: Gemini TTS key-pool rotation (rotate on 429, never tell owner tokens), Piper/edge fallback, ffmpeg -14 LUFS, caller phone-FX.
Phase3 queued: RAG chat+citations, transformations, Studio UI/API, per-pipeline notebooks. Spec: workspace our-notebooklm/OUR-NOTEBOOKLM-FEASIBILITY.md (2026-12-11).
Run: python3 forge.py "Title" out/ source.txt ; python3 forge.py watchdog ; python3 test_forge.py
Automation: cron/Actions tick runs watchdog + drains queue/; failed jobs requeue.
