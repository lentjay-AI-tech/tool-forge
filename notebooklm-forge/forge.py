#!/usr/bin/env python3
"""NotebookLM-forge: clean-room source->podcast pipeline scaffold (stdlib only).
Phase1 (this): ingest txt/md sources, chunk, extractive key points, 2-host+caller
script, >90-style gate score, queue manifest, watchdog heartbeat.
Phase2: Gemini TTS key-pool rotation + Piper/edge fallback, ffmpeg -14 LUFS mix.
Phase3: RAG chat/citations + Studio UI. No credentials in code; env only.
Never hard-stop on quota: jobs queue and rotate accounts/keys.
"""
import json, re, sys, time, pathlib, hashlib
ROOT = pathlib.Path(__file__).parent
def chunks(text, n=900):
    s = re.split(r'(?<=[.!?])\s+', text.replace('\n', ' '))
    out, cur = [], ''
    for x in s:
        if len(cur) + len(x) > n and cur: out.append(cur); cur = x
        else: cur += ' ' + x
    if cur.strip(): out.append(cur.strip())
    return out
def key_points(text, k=8):
    words = re.findall(r'[a-z]{4,}', text.lower())
    freq = {}
    for w in words: freq[w] = freq.get(w, 0) + 1
    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if 40 < len(s) < 300]
    scored = sorted(sents, key=lambda s: -sum(freq.get(w, 0) for w in re.findall(r'[a-z]{4,}', s.lower())))
    seen, out = set(), []
    for s in scored:
        if s[:60] not in seen: seen.add(s[:60]); out.append(s)
        if len(out) >= k: break
    return out
def script(title, points):
    lines = [f"HOST_A: Welcome. Today: {title}. No fluff, straight to what matters."]
    for i, p in enumerate(points):
        host = 'HOST_B' if i % 2 else 'HOST_A'
        lines.append(f"{host}: {p}")
        if i == len(points)//2:
            lines.append("CALLER: Hold on — what does that mean for a normal person, in plain English?")
            lines.append("HOST_A: Plain English: here is the part you can use today, and here is what to watch next.")
    lines.append("HOST_B: That is the whole picture. Subscribe, and the next episode goes deeper.")
    return lines
def gate(lines, points):
    words = sum(len(l.split()) for l in lines)
    score = min(97, 70 + min(15, len(points)*2) + (10 if any('CALLER' in l for l in lines) else 0) + (5 if words > 150 else 0))
    return {"score": score, "verdict": "PASS" if score > 90 else "SEND_BACK", "words": words,
            "note": "deterministic floor only; named humanizer/judge full-listen >90 required before publish"}
def build(title, source_paths, outdir):
    text = "\n".join(pathlib.Path(p).read_text(errors='ignore') for p in source_paths)
    pts = key_points(text); lines = script(title, pts); g = gate(lines, pts)
    out = pathlib.Path(outdir); out.mkdir(parents=True, exist_ok=True)
    (out/'script.txt').write_text("\n".join(lines)+"\n")
    manifest = {"title": title, "sources": [str(p) for p in source_paths], "chunks": len(chunks(text)),
                "key_points": pts, "gate": g, "tts": "queued: Gemini key-pool rotate, Piper/edge fallback",
                "id": hashlib.sha256(text.encode()).hexdigest()[:12], "ts": int(time.time())}
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2))
    return manifest
def watchdog():
    q = ROOT/'queue'; q.mkdir(exist_ok=True)
    jobs = list(q.glob('*.json'))
    print(json.dumps({"alive": True, "queued": len(jobs), "ts": int(time.time())}))
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'watchdog': watchdog()
    elif len(sys.argv) >= 4: print(json.dumps(build(sys.argv[1], sys.argv[3:], sys.argv[2]), indent=2))
    else: print("usage: forge.py <title> <outdir> <source...> | forge.py watchdog")
