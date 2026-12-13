#!/usr/bin/env python3
"""TTS for a long-form episode: edge-tts per segment with WordBoundary timings. Usage: lf_tts.py EP01 [ar_rate] [en_rate] [--force]"""
import asyncio, json, os, subprocess, sys
LF = "/workspace/captain-gentleman-longform"
ep = sys.argv[1]; ar_rate = sys.argv[2] if len(sys.argv) > 2 else "+0%"; en_rate = sys.argv[3] if len(sys.argv) > 3 else "+0%"
force = "--force" in sys.argv
doc = json.load(open(os.path.join(LF, ep.lower() + "_script.json")))
wd = os.path.join(LF, "work", ep, "tts"); os.makedirs(wd, exist_ok=True)
sem = asyncio.Semaphore(2)
async def one(seg, lang):
    import edge_tts
    base = os.path.join(wd, f"{lang}_{seg['sid']:02d}")
    rate = ar_rate if lang == "ar" else en_rate
    meta = base + ".meta"
    if not force and os.path.exists(base + ".wav") and os.path.exists(meta) and open(meta).read() == rate + doc["voices"][lang] + seg[lang]:
        return
    async with sem:
        for attempt in range(8):
            try:
                c = edge_tts.Communicate(seg[lang], doc["voices"][lang], rate=rate, boundary="WordBoundary")
                words = []
                with open(base + ".mp3", "wb") as f:
                    async for ch in c.stream():
                        if ch["type"] == "audio": f.write(ch["data"])
                        elif ch["type"] == "WordBoundary":
                            words.append({"text": ch["text"], "startMs": ch["offset"] / 1e4, "endMs": (ch["offset"] + ch["duration"]) / 1e4})
                assert words
                break
            except Exception as e:
                if attempt == 7: raise
                await asyncio.sleep(4 + 3 * attempt)
    json.dump(words, open(base + ".json", "w"), ensure_ascii=False)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base + ".mp3", "-ac", "1", "-ar", "48000", base + ".wav"], check=True)
    open(meta, "w").write(rate + doc["voices"][lang] + seg[lang])
async def main():
    await asyncio.gather(*[one(s, l) for s in doc["segments"] for l in os.environ.get("LANGS", "ar,en").split(",")])
asyncio.run(main())
tot = {"ar": 0, "en": 0}; mx = 0
for s in doc["segments"]:
    d = {}
    for l in ("ar", "en"):
        w = json.load(open(os.path.join(wd, f"{l}_{s['sid']:02d}.json")))
        d[l] = w[-1]["endMs"] / 1000; tot[l] += d[l]
    mx += max(d.values())
print(json.dumps({"ar_speech_s": round(tot["ar"], 1), "en_speech_s": round(tot["en"], 1), "max_sum_s": round(mx, 1), "hook_ar": None}))
