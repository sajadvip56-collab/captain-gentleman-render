#!/usr/bin/env python3
"""TTS (edge-tts, WordBoundary ms timings), shared AR/EN timeline, voice chain (highpass+afftdn+comp+EQ+loudnorm -14),
synthesised SFX (25% = -12.04 dB vs voice), original CC0 ambient music (post-montage topmost layer, ducked) and measurements."""
import asyncio, json, os, re, subprocess
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
FPS = 30
VOICE_I, TP = -14.0, -1.5
SFX_REL_DB = 20 * np.log10(0.25)   # -12.04 dB
MUSIC_REL_DB = -23.0

def sh(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)

async def _tts(text, voice, rate, mp3, js):
    import edge_tts
    c = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({"text": ch["text"], "startMs": ch["offset"] / 1e4, "endMs": (ch["offset"] + ch["duration"]) / 1e4})
    json.dump(words, open(js, "w"), ensure_ascii=False)

def tts_all(ep, voices, wd, force=False):
    os.makedirs(os.path.join(wd, "tts"), exist_ok=True)
    out = {}
    for lang in ("ar", "en"):
        rate = "+12%" if lang == "ar" else "+10%"
        for s in ep["sections"]:
            base = os.path.join(wd, "tts", f"{lang}_{s['sid']}")
            if force or not os.path.exists(base + ".wav"):
                for attempt in range(3):
                    try:
                        asyncio.run(_tts(s[lang], voices[lang], rate, base + ".mp3", base + ".json")); break
                    except Exception:
                        if attempt == 2: raise
                sh(["ffmpeg", "-v", "error", "-y", "-i", base + ".mp3", "-ac", "1", "-ar", str(SR), base + ".wav"])
            sr, a = wavfile.read(base + ".wav")
            out[(lang, s["sid"])] = {"wav": base + ".wav", "dur": len(a) / SR, "words": json.load(open(base + ".json"))}
    return out

def timeline(ep, tts, gap=0.38, lead=0.12, hook_end=3.0, tail=1.2):
    secs, t = [], lead
    for i, s in enumerate(ep["sections"]):
        # slot length = last spoken word end (exact WordBoundary ms), not the file length (trailing silence trimmed)
        d = max(max((w["endMs"] for w in tts[(l, s["sid"])]["words"]), default=tts[(l, s["sid"])]["dur"] * 1000) / 1000 for l in ("ar", "en"))
        start = t
        end = start + d + gap
        if i == 0:
            end = max(end, hook_end)
        secs.append({"sid": s["sid"], "role": s["role"], "startMs": round(start * 1000, 1), "endMs": round(end * 1000, 1),
                     "words": {l: [{"text": w["text"], "startMs": round(start * 1000 + w["startMs"], 1), "endMs": round(start * 1000 + w["endMs"], 1)}
                                   for w in tts[(l, s["sid"])]["words"]] for l in ("ar", "en")}})
        t = end
    total = t + tail
    n_frames = int(np.ceil(total * FPS))
    secs[-1]["endMs"] = round(n_frames / FPS * 1000, 1)
    return secs, n_frames

def ebur(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    summ = r[r.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", summ).group(1)) if "I:" in summ else None
    tp = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summ)
    lra = re.search(r"LRA:\s+(-?[\d.]+) LU", summ)
    return {"I": I, "TP": float(tp.group(1)) if tp else None, "LRA": float(lra.group(1)) if lra else None}

def astats(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "astats=measure_overall=Peak_level+Number_of_samples+Flat_factor+Peak_count:measure_perchannel=none", "-f", "null", "-"], capture_output=True, text=True).stderr
    ov = r[r.rfind("Overall"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+|-inf)", ov).group(1)) if re.search(k + r":\s+(-?[\d.]+|-inf)", ov) else None
    pk = g("Peak level dB")
    return {"peak_dbfs": pk, "flat_factor": g("Flat factor"), "peak_count": g("Peak count"), "clipped": bool(pk is not None and pk >= -0.01)}

def gain_to(arr, cur, target):
    return arr * (10 ** ((target - cur) / 20))

def voice_track(ep, tts, secs, lang, n_frames, wd):
    n = int(round(n_frames / FPS * SR))
    buf = np.zeros(n, np.float32)
    for s, sec in zip(ep["sections"], secs):
        sr, a = wavfile.read(tts[(lang, s["sid"])]["wav"])
        a = a.astype(np.float32) / 32768.0
        i0 = int(round(sec["startMs"] / 1000 * SR))
        buf[i0:i0 + len(a)] += a[: max(0, n - i0)]
    raw = os.path.join(wd, f"voice_raw_{lang}.wav")
    wavfile.write(raw, SR, buf)
    proc = os.path.join(wd, f"voice_proc_{lang}.wav")
    chain = ("highpass=f=80,afftdn=nr=12:nf=-40:tn=1,acompressor=threshold=-21dB:ratio=2.5:attack=8:release=120:makeup=2,"
             "equalizer=f=220:t=q:w=1.2:g=-1.5,equalizer=f=3200:t=q:w=1.0:g=2.5")
    sh(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", chain, "-ar", str(SR), proc])
    out = os.path.join(wd, f"voice_{lang}.wav")
    g = VOICE_I - ebur(proc)["I"]
    for _ in range(4):   # gain + brickwall limiter (-1.9 dBFS), iterate until integrated loudness is -14.0 +/- 0.1
        sh(["ffmpeg", "-v", "error", "-y", "-i", proc, "-af", f"volume={g:.3f}dB,alimiter=limit=0.76:attack=4:release=60:level=false,aresample={SR}",
            "-ac", "1", "-ar", str(SR), "-t", f"{n/SR:.6f}", "-c:a", "pcm_s24le", out])
        I = ebur(out)["I"]
        if abs(I - VOICE_I) <= 0.1: break
        g += VOICE_I - I
    return out

# ---------------- SFX (synthesised, original) ----------------
rng = np.random.default_rng(1101)
def env(n, a, d):
    t = np.arange(n) / SR
    return (1 - np.exp(-t / max(a, 1e-4))) * np.exp(-t / d)
def bp(x, lo, hi):
    b, a = signal.butter(2, [lo / (SR / 2), hi / (SR / 2)], "band"); return signal.lfilter(b, a, x)
def lp(x, f):
    b, a = signal.butter(2, f / (SR / 2)); return signal.lfilter(b, a, x)
def impact():
    n = int(0.9 * SR); t = np.arange(n) / SR
    f = 38 + 90 * np.exp(-t / 0.06)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.28)
    s += lp(rng.standard_normal(n), 1200) * env(n, 0.001, 0.05) * 0.8
    return s
def whoosh(d=0.55):
    n = int(d * SR); x = rng.standard_normal(n); out = np.zeros(n); k = 10
    for i in range(k):
        seg = slice(i * n // k, (i + 1) * n // k); c = 400 * (2 ** (i * 3.5 / k))
        out[seg] = bp(x, c * 0.6, min(c * 1.6, 20000))[seg]
    return out * np.hanning(n) ** 1.5
def zap():
    n = int(0.14 * SR); t = np.arange(n) / SR
    f = 800 + 2600 * np.exp(-t / 0.03)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6 + bp(rng.standard_normal(n), 3000, 9000) * 0.5) * env(n, 0.001, 0.035)
def ding():
    n = int(0.8 * SR); t = np.arange(n) / SR
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, a, d in [(2093, 0.6, 0.35), (3136, 0.35, 0.22), (4186, 0.25, 0.15), (5274, 0.12, 0.08)]) * (1 - np.exp(-t / 0.002))
def paper():
    n = int(0.22 * SR)
    am = np.abs(lp(rng.standard_normal(n), 60)); am /= am.max() + 1e-9
    return bp(rng.standard_normal(n), 2000, 7000) * am * np.hanning(n)

def sfx_events(ep, secs, flash_frames):
    ev = [("impact", secs[0]["words"]["ar"][0]["startMs"] / 1000 if secs[0]["words"]["ar"] else 0.1)]
    ev += [("zap", f / FPS) for f in flash_frames]
    for s, sec in zip(ep["sections"][1:], secs[1:]):
        ev.append(("whoosh", sec["startMs"] / 1000 - 0.30))
        ct = s["card"]["type"]
        pop = sec["startMs"] / 1000 + 0.45
        if ct in ("stat", "gift", "bars"): ev.append(("ding", pop))
        elif ct in ("term", "takeaway"): ev.append(("paper", pop - 0.1))
    return ev

def sfx_track(events, n, wd, voice_I):
    gen = {"impact": impact, "whoosh": whoosh, "zap": zap, "ding": ding, "paper": paper}
    buf = np.zeros(n, np.float64)
    for name, t in events:
        x = gen[name](); i0 = max(0, int(t * SR)); m = min(len(x), n - i0)
        if m > 0: buf[i0:i0 + m] += x[:m] * (0.5 if name == "zap" else 1.0)
    buf = buf / (np.abs(buf).max() + 1e-9) * 0.5
    tmp = os.path.join(wd, "sfx_tmp.wav"); wavfile.write(tmp, SR, buf.astype(np.float32))
    cur = ebur(tmp)["I"]
    target = voice_I + SFX_REL_DB
    buf = gain_to(buf, cur, target)
    out = os.path.join(wd, "sfx.wav"); wavfile.write(out, SR, buf.astype(np.float32))
    return out, events

# ---------------- Original ambient music (CC0) ----------------
def music_track(n, wd, seed=7):
    t = np.arange(n) / SR
    chords = [[110.0, 130.81, 164.81, 220.0], [87.31, 110.0, 130.81, 174.61], [130.81, 164.81, 196.0, 261.63], [98.0, 123.47, 146.83, 196.0]]
    cl = 4.0
    out = np.zeros(n)
    for ci in range(int(np.ceil(n / SR / cl)) + 1):
        notes = chords[ci % 4]; t0 = ci * cl
        w = np.clip((t - (t0 - 1.0)) / 1.0, 0, 1) * np.clip(((t0 + cl + 1.0) - t) / 1.0, 0, 1)
        w = np.sin(w * np.pi / 2) ** 2
        idx = w > 0
        for k, f in enumerate(notes):
            for h, a in [(1, 1.0), (2, 0.35), (3, 0.15)]:
                det = 1 + 0.0015 * np.sin(2 * np.pi * 0.13 * t[idx] + k)
                out[idx] += w[idx] * a * np.sin(2 * np.pi * f * h * det * t[idx] + k * 1.3) / (k + 2)
        out[idx] += w[idx] * 0.5 * np.sin(2 * np.pi * notes[0] / 2 * t[idx])
    out = lp(out, 1600)
    ir_n = int(1.8 * SR); ir = np.random.default_rng(seed).standard_normal(ir_n) * np.exp(-np.arange(ir_n) / SR / 0.45)
    wet = signal.fftconvolve(out, ir)[:n]; wet /= np.abs(wet).max() + 1e-9
    out = 0.7 * out / (np.abs(out).max() + 1e-9) + 0.3 * wet
    fade = np.ones(n); fi, fo = int(1.5 * SR), int(2.0 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    out = out * fade
    st = np.stack([out, signal.lfilter([1], [1, -0.2], out)], 1)
    st = st / (np.abs(st).max() + 1e-9) * 0.5
    p = os.path.join(wd, "music_cc0.wav"); wavfile.write(p, SR, st.astype(np.float32))
    return p

def montage_mix(voice, sfx, out):
    """Montage audio = denoised voice + 25% SFX (no music yet)."""
    sh(["ffmpeg", "-v", "error", "-y", "-i", voice, "-i", sfx, "-filter_complex",
        "[0:a]aformat=channel_layouts=stereo[v];[1:a]aformat=channel_layouts=stereo[s];[v][s]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.79:level=false",
        "-ar", str(SR), "-c:a", "pcm_s24le", out])

def final_mix(montage_audio, voice, music, voice_I, out, wd):
    """TOPMOST post-montage layer: CC0 music, -23 dB under voice, sidechain-ducked by the voice."""
    mi = ebur(music)["I"]
    g = (voice_I + MUSIC_REL_DB) - mi
    ducked = os.path.join(wd, os.path.basename(out).replace(".wav", "_music_ducked.wav"))
    for _ in range(4):  # iterate so the DUCKED music sits at -23 dB (+/-0.5) under the voice
      sh(["ffmpeg", "-v", "error", "-y", "-i", music, "-i", voice, "-filter_complex",
        f"[0:a]volume={g:.3f}dB[m];[1:a]aformat=channel_layouts=stereo[sc];[m][sc]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=350:makeup=1",
        "-ar", str(SR), "-c:a", "pcm_s24le", ducked])
      dI = ebur(ducked)["I"]
      if abs(dI - (voice_I + MUSIC_REL_DB)) <= 0.5: break
      g += (voice_I + MUSIC_REL_DB) - dI
    pre = os.path.join(wd, os.path.basename(out).replace(".wav", "_pre.wav"))
    sh(["ffmpeg", "-v", "error", "-y", "-i", montage_audio, "-i", ducked, "-filter_complex",
        "[0:a][1:a]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.79:attack=3:release=60:level=false", "-ar", str(SR), "-c:a", "pcm_s24le", pre])
    m = json.loads(re.findall(r"\{[^{}]*\}", subprocess.run(["ffmpeg", "-hide_banner", "-i", pre, "-af", f"loudnorm=I={VOICE_I}:TP={TP}:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr)[-1])
    gain = VOICE_I - float(m["input_i"])
    sh(["ffmpeg", "-v", "error", "-y", "-i", pre, "-af", f"volume={gain:.3f}dB,alimiter=limit=0.79:attack=2:release=50:level=false", "-ar", str(SR), "-c:a", "pcm_s24le", out])
    return ducked
