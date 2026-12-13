#!/usr/bin/env python3
"""Google Gemini TTS for long-form episodes - OFFICIAL voice standard since 2026-12-13 (Omar): prebuilt voice Charon.
Arabic is read from the script field ar_tts (full-tashkeel Fusha, never sukun on ة, brand كَابْتِن جِنتِل مَان); English from en.
Key: env GEMINI_API_KEY (GitHub secret). NEVER printed or logged.
Model: env GEMINI_TTS_MODEL (default gemini-2.5-flash-preview-tts = the model Charon was tested on for EP01).
Free tier = 10 requests/day and 3/min per model, so each language is synthesised in 4 chapter groups (8 requests per episode).
Each group's audio is split back into segments at the paragraph pauses nearest to the predicted (char-proportional) boundaries;
word timings are estimated char-proportionally over the voiced intervals (Gemini TTS returns no word marks). Caption words use the
plain (undiacritized) ar text, which has exactly the same words as ar_tts.
Usage: gemini_tts.py EP02 [--force] [--offline] [--lang ar|en] [--sample] [--redo en:0,ar:2]
  --sample  : synthesize only the first group of each language (~3.5-4.5 min) as a listening sample, no segment split
  --redo    : regenerate the listed cached groups. Every group is also checked for a repetition loop at its end (regenerated up to 3x)
  --offline : never call the API; fail if a group is missing (used by CI render jobs that restore the cached groups)
Output: work/EP02/tts/{ar,en}_NN.wav + .json (same format as the edge-tts output) and work/EP02/tts_report.json"""
import base64, json, os, re, subprocess, sys, time, urllib.request, urllib.error
import numpy as np
from scipy.io import wavfile
LF = os.environ.get("CG_LONGFORM_DIR", "/workspace/captain-gentleman-longform")
MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
VOICE = os.environ.get("GEMINI_TTS_VOICE", "Charon")
SR = 48000
STYLE = {
 "ar": "Read aloud, exactly as written and with every diacritic pronounced, the following Modern Standard Arabic (Fusha) script as 'Captain Gentleman': an energetic, charismatic male documentary storyteller who keeps the viewer hooked from start to finish. Never read in one flat calm tone. Tell it like a gripping story: clear variation in pitch, energy and rhythm; excitement that builds and rises on the key moments, surprising numbers and reveals; a short dramatic pause right before an exciting line; questions sound genuinely curious. Medium-fast pace, but every word stays fully clear and nothing is swallowed. Pronounce every case ending written on the text; a ta marbuta always carries its written vowel. A clear one-second pause between paragraphs. No sighs and no audible breaths. Do not read this instruction.",
 "en": "Read aloud, exactly as written, the following English script as 'Captain Gentleman': an energetic, charismatic male documentary storyteller who keeps the viewer hooked from start to finish. Never read in one flat calm tone. Tell it like a gripping story: clear variation in pitch, energy and rhythm; excitement that builds and rises on the key moments, surprising numbers and reveals; a short dramatic pause right before an exciting line. Medium-fast pace, every word clear. A clear one-second pause between paragraphs. No sighs and no audible breaths. Do not read this instruction.",
}
DIAC = re.compile("[ً-ْٰ]")
def key():
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k: return k
    raise SystemExit("GEMINI_API_KEY missing")
def say(s, lang):
    """text sent to the TTS model"""
    t = (s.get("ar_tts") or s["ar"]) if lang == "ar" else s["en"]
    return t.lstrip("~").replace("…", ".")
def words_of(s, lang):
    """caption words (plain ar has the same words as ar_tts)"""
    return (s["ar"] if lang == "ar" else s["en"]).split()
def groups_for(doc):
    """4 groups per language: open+ch1+ch2 | ch3+ch4 | ch5+ch6 | ch7+end"""
    g = {0: [], 1: [], 2: [], 3: []}
    for s in doc["segments"]:
        c = s.get("chapter", 0)
        k = (0 if s["sid"] < 5 else 3) if c == 0 else {1: 0, 2: 0, 3: 1, 4: 1, 5: 2, 6: 2, 7: 3}[c]
        g[k].append(s)
    return [g[k] for k in sorted(g) if g[k]]
LAST = [0.0]
def call(text, lang, k):
    body = {"contents": [{"parts": [{"text": STYLE[lang] + "\n\n" + text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": VOICE}}}}}
    for attempt in range(4):
        wait = 21 - (time.time() - LAST[0])          # free tier: max 3 requests/minute
        if wait > 0: time.sleep(wait)
        LAST[0] = time.time()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "x-goog-api-key": k})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=900))
            p = r["candidates"][0]["content"]["parts"][0]["inlineData"]
            return np.frombuffer(base64.b64decode(p["data"]), np.int16)
        except urllib.error.HTTPError as e:
            full = e.read().decode().replace(k, "***")
            q = re.findall(r'"quotaId":\s*"([^"]+)"', full)
            print(f"  HTTP {e.code} attempt {attempt}: {full[:300]} quotaId={q}", flush=True)
            if e.code == 429 and any("PerDay" in x for x in q): raise SystemExit("GEMINI_DAILY_QUOTA - rerun after the daily reset (09:00 Vienna); finished groups are cached")
            if e.code in (400, 401, 403, 404): raise SystemExit(f"GEMINI_TTS_REJECTED HTTP {e.code}")
            time.sleep(65 if e.code == 429 else 10)
        except Exception as e:
            print(f"  error attempt {attempt}: {type(e).__name__}", flush=True); time.sleep(10)
    raise SystemExit("GEMINI_TTS_FAILED")
def voiced(a, sr, thr_db=-38, min_sil=0.22):
    """return list of (start,end) voiced intervals in seconds using 10ms RMS frames."""
    hop = int(sr * 0.01); n = len(a) // hop
    rms = np.sqrt(np.mean((a[:n * hop].reshape(n, hop).astype(np.float32) / 32768) ** 2, 1) + 1e-12)
    on = 20 * np.log10(rms) > thr_db
    iv, st = [], None
    for i, v in enumerate(on):
        if v and st is None: st = i
        if not v and st is not None: iv.append([st, i]); st = None
    if st is not None: iv.append([st, n])
    m = []
    for s, e in iv:
        if m and (s - m[-1][1]) * 0.01 < min_sil: m[-1][1] = e
        else: m.append([s, e])
    return [(s * 0.01, e * 0.01) for s, e in m if (e - s) * 0.01 > 0.06]
def tail_loop(a, sr=24000, min_reps=5):
    """Detect a TTS repetition loop at the end of a generation (the model repeating one phrase until it stops).
    Works on the 10 ms loudness envelope: the tail is a loop when the same 0.6-4 s pattern repeats >= min_reps times
    with high correlation. Returns (loop_start_s, period_s, reps) or None. Natural narration never repeats that exactly."""
    iv = voiced(a, sr)
    if not iv: return None
    end = int(iv[-1][1] * 100)
    hop = int(sr * 0.01); n = min(len(a) // hop, end)
    env = 20 * np.log10(np.sqrt(np.mean((a[:n * hop].reshape(n, hop).astype(np.float32) / 32768) ** 2, 1) + 1e-9))
    env = np.clip(env, -60, 0)
    def corr(x, y):
        x = x - x.mean(); y = y - y.mean(); d = np.sqrt((x * x).sum() * (y * y).sum())
        return float((x * y).sum() / d) if d > 0 else 0.0
    best = None
    for P in range(60, 401, 5):
        K = min_reps * P
        if K + P > n: break
        T = env[n - K:]
        c = corr(T[:-P], T[P:])
        if c > 0.85 and (best is None or c > best[1]): best = (P, c)
    if not best: return None
    P = best[0]; start = n - P
    while start - P >= 0 and corr(env[start - P:start], env[start:start + P]) > 0.8: start -= P
    reps = (n - start) / P
    return (start / 100.0, P / 100.0, round(reps, 1)) if reps >= min_reps else None
def split_group(a24, segs, lang):
    sr = 24000; iv = voiced(a24, sr)
    gaps = [(iv[i][1], iv[i + 1][0]) for i in range(len(iv) - 1)]
    t0, t1 = iv[0][0], iv[-1][1]
    L = [len(" ".join(words_of(s, lang))) for s in segs]; cum = np.cumsum(L) / sum(L)
    bounds, last = [], t0
    for j in range(len(segs) - 1):
        pred = t0 + cum[j] * (t1 - t0)
        cands = [g for g in gaps if g[0] > last + 0.5 and abs((g[0] + g[1]) / 2 - pred) < 12]
        g = max(cands, key=lambda g: (g[1] - g[0]) * 3 - abs((g[0] + g[1]) / 2 - pred) * 0.25) if cands else (pred, pred)
        bounds.append(g); last = g[1]
    out = []; edges = [(t0, None)] + bounds + [(None, t1)]
    for j, s in enumerate(segs):
        a = edges[j][1] if j else t0
        b = edges[j + 1][0] if j + 1 < len(edges) - 1 else t1
        a = max(0, a - 0.05); b = b + 0.12
        seg = a24[int(a * sr): int(b * sr)]
        siv = [(max(0, x - a), min(b, y) - a) for x, y in iv if y > a and x < b]
        words = words_of(s, lang); wl = np.array([len(w) + 1 for w in words], float)
        tot_v = sum(y - x for x, y in siv); cw = np.concatenate([[0], np.cumsum(wl)]) / wl.sum() * tot_v
        def tmap(v):
            acc = 0
            for x, y in siv:
                if v <= acc + (y - x): return x + (v - acc)
                acc += y - x
            return siv[-1][1]
        wt = [{"text": w, "startMs": round(tmap(cw[i]) * 1000, 1), "endMs": round(tmap(cw[i + 1]) * 1000, 1)} for i, w in enumerate(words)]
        out.append((seg, wt))
    return out, len(gaps)
def main():
    ep = sys.argv[1]; force = "--force" in sys.argv; offline = "--offline" in sys.argv; sample = "--sample" in sys.argv
    redo = set(sys.argv[sys.argv.index("--redo") + 1].split(",")) if "--redo" in sys.argv else set()   # e.g. --redo en:0,ar:2
    langs = [sys.argv[sys.argv.index("--lang") + 1]] if "--lang" in sys.argv else ["ar", "en"]
    doc = json.load(open(os.path.join(LF, ep.lower() + "_script.json")))
    wd = os.path.join(LF, "work", ep, "tts"); gd = os.path.join(LF, "work", ep, "tts_groups"); os.makedirs(wd, exist_ok=True); os.makedirs(gd, exist_ok=True)
    k = None; report = {"model": MODEL, "voice": VOICE, "groups": []}
    for lang in langs:
        for gi, segs in enumerate(groups_for(doc)):
            if sample and gi > 0: break
            text = "\n\n".join(say(s, lang) for s in segs)
            gp = os.path.join(gd, f"{lang}_g{gi}.wav"); hp = gp + ".txt"; sig = f"{MODEL}|{VOICE}|{STYLE[lang]}|{text}"
            if f"{lang}:{gi}" in redo and os.path.exists(gp) and not offline: os.rename(gp, gp + ".redo.wav")
            for attempt in range(3):
                if force or not os.path.exists(gp) or open(hp).read() != sig:
                    if offline: raise SystemExit(f"missing cached TTS group {lang} g{gi} (run the tts job first)")
                    k = k or key()
                    print(time.strftime("%H:%M:%S"), f"Gemini TTS {MODEL}/{VOICE} {lang} group {gi} ({len(segs)} segs, {len(text)} chars)", flush=True)
                    a = call(text, lang, k)
                    wavfile.write(gp, 24000, a); open(hp, "w").write(sig); force = False
                sr, a = wavfile.read(gp)
                lp = tail_loop(a)
                if not lp: break
                print(f"  REPETITION LOOP in {lang} g{gi}: a {lp[1]} s phrase repeats {lp[2]}x from {lp[0]:.1f} s - regenerating", flush=True)
                os.rename(gp, gp + f".loop{attempt}.wav")
                if offline: raise SystemExit(f"cached {lang} g{gi} has a repetition loop - rerun the tts stage")
            else:
                raise SystemExit(f"{lang} g{gi}: repetition loop in 3 generations - shorten this group or retry later")
            exp_s = sum(len(" ".join(words_of(s, lang))) for s in segs) / 15.0     # rough narration speed, plain chars/s
            if len(a) / 24000 < 0.55 * exp_s:
                os.rename(gp, gp + ".short.wav"); os.remove(hp)
                raise SystemExit(f"TTS {lang} group {gi} looks truncated ({len(a) / 24000:.0f}s vs ~{exp_s:.0f}s expected) - kept as .short.wav, rerun")
            if sample:
                report["groups"].append({"lang": lang, "g": gi, "segs": len(segs), "dur_s": round(len(a) / 24000, 1), "sample": True}); continue
            parts, ng = split_group(a, segs, lang)
            if ng < len(segs) - 1: print(f"  warning: {lang} g{gi} has {ng} pauses for {len(segs)} segments - check the split", flush=True)
            report["groups"].append({"lang": lang, "g": gi, "segs": len(segs), "dur_s": round(len(a) / 24000, 1), "pauses": ng})
            for s, (seg, wt) in zip(segs, parts):
                base = os.path.join(wd, f"{lang}_{s['sid']:02d}")
                wavfile.write(base + "_24k.wav", 24000, seg)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base + "_24k.wav", "-ac", "1", "-ar", str(SR), base + ".wav"], check=True)
                os.remove(base + "_24k.wav")
                json.dump(wt, open(base + ".json", "w"), ensure_ascii=False)
    if sample:
        print(json.dumps({"speech_min": {g["lang"]: round(g["dur_s"] / 60, 2) for g in report["groups"]}, "groups": report["groups"], "sample": True})); return
    json.dump(report, open(os.path.join(LF, "work", ep, "tts_report.json"), "w"), indent=1)
    tot = {l: round(sum(json.load(open(os.path.join(wd, f"{l}_{s['sid']:02d}.json")))[-1]["endMs"] for s in doc["segments"]) / 1000, 1) for l in langs}
    print(json.dumps({"speech_s": tot, "speech_min": {l: round(v / 60, 2) for l, v in tot.items()}, "groups": report["groups"]}))
if __name__ == "__main__":
    main()
