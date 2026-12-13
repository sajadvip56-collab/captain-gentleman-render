#!/usr/bin/env python3
"""v5 LOCKED (Omar 2026-12-12 23:42): full tashkeel (never sukun on ة), ZERO sigh, ZERO breath, calm/strong contrast, name written كَابْتِن جِنتِل مَان, EN en-GB-ThomasNeural.
Omar's voice standard (2026-12-12 22:52): Microsoft Edge Neural TTS (edge-tts) for every Captain Gentleman episode.
AR = ar-SA-HamedNeural reading FULL-TASHKEEL text (script field ar_tts); EN = en-US-GuyNeural (clearly male, 'Passion').
Human-paced delivery: synthesised CLAUSE-BY-CLAUSE (each sentence its own request) with prosody variation per clause
('!' brighter/faster, '?' lifted pitch, '…' slower/reflective), a soft breath + pause after every sentence ending,
lengthened comma pauses, very light air-only breath before each next clause. NO sighs, NO 'aa' fillers (Omar 2026-12-12 23:07).
Usage: edge_human_tts.py EP01 [--force]  -> work/EP01/tts/{ar,en}_NN.wav + .json (words in segment-local ms)."""
import asyncio, json, os, re, subprocess, sys, hashlib
import numpy as np
from scipy import signal
from scipy.io import wavfile
LF = "/workspace/captain-gentleman-longform"; SR = 48000
BASE = {"ar": (24, 0), "en": (0, 0)}          # base rate %, pitch Hz
HARAKAT = re.compile(r"[\u064B-\u0652\u0670\u0640]")
rng = np.random.default_rng(72)
def bp(x, lo, hi):
    b, a = signal.butter(2, [lo / (SR / 2), hi / (SR / 2)], "band"); return signal.lfilter(b, a, x)
def breath(d=0.18, lvl=0.0):  # v5: ZERO synthetic breath -> clean silence of the same length
    n = int(d * SR); e = np.sin(np.linspace(0, np.pi, n)) ** 2
    return (bp(rng.standard_normal(n), 1500, 7000) * e * lvl).astype(np.float32)  # very light air-only breath
def sigh(d=0.75, lvl=0.018):
    n = int(d * SR); t = np.linspace(0, 1, n); e = np.clip(t / 0.15, 0, 1) * np.exp(-((t - 0.15).clip(0)) * 3.2)
    x = bp(rng.standard_normal(n), 250, 2200) * 0.8 + bp(rng.standard_normal(n), 900, 1800) * 0.4
    return (x * e * lvl).astype(np.float32)
STRONG_SEG = {"hook", "fact", "c1f", "c2f", "c3f", "c4f", "c5f", "c6f", "c7f", "gift1", "outro"}
CALM_SEG = {"c1e", "c4c", "c5d", "c5e", "c7d", "take"}
def contrast_db(seg_id, cl):
    """v5 dynamic calm/strong contrast: punchy lines louder, reflective lines warmer/softer (post-gain, timing unchanged)."""
    g = 0.0
    if cl.endswith("!"): g += 2.5
    elif cl.endswith(("?", "؟")): g += 1.0
    if seg_id in STRONG_SEG: g += 1.0
    if seg_id in CALM_SEG: g -= 2.0
    return max(-3.0, min(3.5, g))
def clauses(text):
    parts = re.findall(r"[^.!?؟…]+(?:[.!?؟…]+|$)", text)
    return [p.strip() for p in parts if p.strip()]
def prosody(cl, lang):
    r, p = BASE[lang]
    if cl.endswith("!"): r, p = r + 5, p + 3
    elif cl.endswith(("?", "؟")): p += 2
    
    return f"{r:+d}%", f"{p:+d}Hz"
async def synth(text, voice, rate, pitch, mp3):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary"); words = []
    with open(mp3, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio": f.write(ch["data"])
            elif ch["type"] == "WordBoundary": words.append({"text": ch["text"], "startMs": ch["offset"] / 1e4, "endMs": (ch["offset"] + ch["duration"]) / 1e4})
    assert words, "no words"
    return words
def stretch_pauses(a, words, extra=0.10, min_gap=0.15):
    """lengthen in-clause pauses (commas) by 'extra' s; shift word timings."""
    out, shift, last = [], 0.0, 0
    nw = []
    for i, w in enumerate(words):
        if i and (w["startMs"] - words[i - 1]["endMs"]) / 1000 >= min_gap:
            cut = int(((words[i - 1]["endMs"] + w["startMs"]) / 2000) * SR)
            out.append(a[last:cut]); out.append(np.zeros(int(extra * SR), np.float32)); last = cut; shift += extra * 1000
        nw.append({"text": w["text"], "startMs": w["startMs"] + shift, "endMs": w["endMs"] + shift})
    out.append(a[last:]); return np.concatenate(out), nw
def main():
    ep = sys.argv[1]; force = "--force" in sys.argv
    doc = json.load(open(os.path.join(LF, ep.lower() + "_script.json")))
    wd = os.path.join(LF, "work", ep, "tts"); cd = os.path.join(LF, "work", ep, "tts_clauses"); os.makedirs(wd, exist_ok=True); os.makedirs(cd, exist_ok=True)
    jobs = []
    for s in doc["segments"]:
        for lang in ("ar", "en"):
            txt = (s.get("ar_tts") or s["ar"]) if lang == "ar" else s["en"]
            for ci, cl in enumerate(clauses(txt.lstrip("~").replace("…", "."))):
                rate, pitch = prosody(cl, lang)
                h = hashlib.md5((doc["voices"][lang] + rate + pitch + cl).encode()).hexdigest()[:10]
                jobs.append((s["sid"], lang, ci, cl, rate, pitch, os.path.join(cd, f"{lang}_{s['sid']:02d}_{ci:02d}_{h}")))
    sem = asyncio.Semaphore(3)
    async def run(j):
        sid, lang, ci, cl, rate, pitch, base = j
        if not force and os.path.exists(base + ".json"): return
        async with sem:
            for att in range(10):
                try:
                    w = await synth(cl, doc["voices"][lang], rate, pitch, base + ".mp3"); break
                except Exception as e:
                    if att == 9: raise
                    await asyncio.sleep(3 + 2 * att)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base + ".mp3", "-ac", "1", "-ar", str(SR), base + ".wav"], check=True)
        json.dump(w, open(base + ".json", "w"), ensure_ascii=False)
    async def allj(): await asyncio.gather(*[run(j) for j in jobs])
    asyncio.run(allj())
    tot = {"ar": 0.0, "en": 0.0}
    for s in doc["segments"]:
        for lang in ("ar", "en"):
            txt = ((s.get("ar_tts") or s["ar"]) if lang == "ar" else s["en"]).replace("…", ".")
            buf, words, t = [], [], 0.0
            # Omar 23:07: NO sighs, NO "aa" fillers - nothing is inserted before segments
            mine = [j for j in jobs if j[0] == s["sid"] and j[1] == lang]
            for k, j in enumerate(mine):
                sr, a = wavfile.read(j[6] + ".wav"); a = a.astype(np.float32) / 32768.0; w = json.load(open(j[6] + ".json"))
                a0 = max(0, int((w[0]["startMs"] / 1000 - 0.04) * SR)); a1 = min(len(a), int((w[-1]["endMs"] / 1000 + 0.14) * SR))
                a = a[a0:a1]; w = [{"text": x["text"], "startMs": x["startMs"] - a0 / SR * 1000, "endMs": x["endMs"] - a0 / SR * 1000} for x in w]
                a, w = stretch_pauses(a, w)
                a = a * (10 ** (contrast_db(s["id"], j[3]) / 20))
                for x in w:
                    words.append({"text": HARAKAT.sub("", x["text"]), "startMs": round(t * 1000 + x["startMs"], 1), "endMs": round(t * 1000 + x["endMs"], 1)})
                buf.append(a); t += len(a) / SR
                if k < len(mine) - 1:   # breath pause after every sentence ending
                    gap = 0.18 if j[3].endswith((".", "…")) else 0.16
                    br = breath(); buf += [np.zeros(int(gap * SR), np.float32), br, np.zeros(int(0.05 * SR), np.float32)]; t += gap + len(br) / SR + 0.05
            out = np.concatenate(buf); base = os.path.join(wd, f"{lang}_{s['sid']:02d}")
            wavfile.write(base + ".wav", SR, (np.clip(out, -1, 1) * 32767).astype(np.int16)); json.dump(words, open(base + ".json", "w"), ensure_ascii=False)
            tot[lang] += words[-1]["endMs"] / 1000
    print(json.dumps({"clauses": len(jobs), "speech_s": {k: round(v, 1) for k, v in tot.items()}}))
if __name__ == "__main__":
    main()
