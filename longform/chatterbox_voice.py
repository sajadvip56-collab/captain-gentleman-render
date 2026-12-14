#!/usr/bin/env python3
"""Chatterbox voice splitter for long-form episodes — the Chatterbox path for
longform-episode.yml (voice_source=chatterbox). The English master wav is
already generated (Kaggle, Chatterbox Multilingual V3) and shipped as the
release asset `<ep>-voice` with `<ep>_en_timings.json`; this script splits
the master back into per-segment wavs at the measured timing boundaries and
estimates word timings the same way Gemini's split_group does (char-
proportional over voiced intervals — Gemini TTS returns no word marks
either, so the estimation is identical in kind).
No API call, no Gemini, no Charon anywhere in this path.
Usage: chatterbox_voice.py EP03 [--offline] [--master P] [--timings P] [--lf-dir D]
  --offline : fail if the master wav or timings file is missing (CI render jobs)
  --master  : master wav (default: <lf-dir>/work/<EP>/<ep>_en_master.wav)
  --timings : timings json (default: <lf-dir>/work/<EP>/<ep>_en_timings.json)
  --lf-dir  : longform dir (default: $CG_LONGFORM_DIR or /workspace/captain-gentleman-longform)
Output: work/<EP>/tts/en_{sid:02d}.wav (48 kHz mono, same as gemini_tts output)
        + en_{sid:02d}.json (word timings [{"text","startMs","endMs"}])
        + work/<EP>/tts_report.json {"model": "chatterbox-multilingual-v3", "voice": "default", ...}"""
import json, os, subprocess, sys
import numpy as np
from scipy.io import wavfile

LF = os.environ.get("CG_LONGFORM_DIR", "/workspace/captain-gentleman-longform")
SR = 48000  # output sample rate, same as gemini_tts.py

def voiced(a, sr, thr_db=-38, min_sil=0.22):
    """return list of (start,end) voiced intervals in seconds using 10ms RMS frames.
    (copied approach from gemini_tts.py voiced())"""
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

def word_timings(seg24, sr, text):
    """Estimate word timings char-proportionally over the voiced intervals
    (same tmap approach as gemini_tts.py split_group)."""
    words = text.split()
    if not words: return []
    iv = voiced(seg24, sr)
    dur = len(seg24) / sr
    if not iv:  # silent segment: fall back to even char-proportional over the slice
        iv = [(0.0, dur)]
    wl = np.array([len(w) + 1 for w in words], float)
    tot_v = sum(y - x for x, y in iv)
    cw = np.concatenate([[0], np.cumsum(wl)]) / wl.sum() * tot_v
    def tmap(v):
        acc = 0.0
        for x, y in iv:
            if v <= acc + (y - x): return x + (v - acc)
            acc += y - x
        return iv[-1][1]
    return [{"text": w, "startMs": round(tmap(cw[i]) * 1000, 1),
             "endMs": round(tmap(cw[i + 1]) * 1000, 1)} for i, w in enumerate(words)]

def main():
    ep = sys.argv[1]
    offline = "--offline" in sys.argv
    lf_dir = sys.argv[sys.argv.index("--lf-dir") + 1] if "--lf-dir" in sys.argv else LF
    epl = ep.lower()
    master = sys.argv[sys.argv.index("--master") + 1] if "--master" in sys.argv else os.path.join(lf_dir, "work", ep, f"{epl}_en_master.wav")
    timings_p = sys.argv[sys.argv.index("--timings") + 1] if "--timings" in sys.argv else os.path.join(lf_dir, "work", ep, f"{epl}_en_timings.json")
    for p, what in ((master, "master wav"), (timings_p, "timings json")):
        if not os.path.exists(p):
            raise SystemExit(f"missing Chatterbox {what}: {p} (run the voice stage first)")
    timings = json.load(open(timings_p))
    segs = timings["segments"]
    sr, a = wavfile.read(master)
    if sr != 24000:
        raise SystemExit(f"master wav sample rate {sr}, expected 24000 (Chatterbox Multilingual V3 output)")
    total = len(a) / sr
    declared = timings.get("total_duration_sec", total)
    if abs(total - declared) > 0.5:
        raise SystemExit(f"master wav {total:.2f}s does not match timings total {declared:.2f}s")
    # boundaries = cumulative measured durations; must tile the master exactly
    bounds, t = [], 0.0
    for s in segs:
        bounds.append((t, t + s["duration_sec"])); t += s["duration_sec"]
    if abs(t - total) > 0.5:
        raise SystemExit(f"segment durations sum to {t:.2f}s but master is {total:.2f}s — timings do not match the master")
    wd = os.path.join(lf_dir, "work", ep, "tts"); os.makedirs(wd, exist_ok=True)
    last_ends = []
    for i, (s, (a0, b0)) in enumerate(zip(segs, bounds), 1):
        seg = a[int(a0 * sr): int(b0 * sr)]
        wt = word_timings(seg, sr, s["text"])
        if not wt:
            raise SystemExit(f"segment {s['id']}: no words in timings text")
        base = os.path.join(wd, f"en_{i:02d}")
        wavfile.write(base + "_24k.wav", sr, seg)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base + "_24k.wav", "-ac", "1", "-ar", str(SR), base + ".wav"], check=True)
        os.remove(base + "_24k.wav")
        json.dump(wt, open(base + ".json", "w"), ensure_ascii=False)
        last_ends.append(wt[-1]["endMs"] / 1000)
    report = {"model": "chatterbox-multilingual-v3", "voice": "default",
              "groups": [{"lang": "en", "g": 0, "segs": len(segs), "dur_s": round(total, 1)}]}
    json.dump(report, open(os.path.join(lf_dir, "work", ep, "tts_report.json"), "w"), indent=1)
    print(json.dumps({"speech_s": {"en": round(sum(last_ends), 1)}, "speech_min": {"en": round(sum(last_ends) / 60, 2)},
                      "groups": report["groups"], "last_word_ends_sum_s": round(sum(last_ends), 2),
                      "master_s": round(total, 2)}))

if __name__ == "__main__":
    main()
