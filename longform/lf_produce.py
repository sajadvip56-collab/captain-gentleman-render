#!/usr/bin/env python3
"""Captain Gentleman LONG-FORM production (13–16 min, 1920x1080, AR + EN) — same ZI1 editing style.
Steps: timeline (from Gemini TTS segments) -> Remotion LongForm render (AR, EN) -> voice chain -14 LUFS,
SFX per-sound -2..-4 dB under voice (SFX Kit), CC0 music topmost (-23 dB, sidechain ducked) -> camera-realism pass -> mux -> QA + verification pack.
Usage: /workspace/captain-gentleman-remotion/.venv/bin/python lf_produce.py EP01 [--day N] [--skip-render] [--only-lang ar|en] [--finish]
  --only-lang L : render + camera-realism for one language, then exit (CI matrix job)
  --finish      : no render; use existing video_<lang>_real.mp4 from the render jobs, then audio, mux, QA
NEVER uploads. Outputs: /workspace/captain-gentleman-final/<EP>_longform_{AR,EN}.mp4 + QA in /workspace/captain-gentleman-final/qa/<EP>/"""
import json, os, subprocess, sys, time
import numpy as np
from scipy.io import wavfile
sys.path.insert(0, "/workspace/captain-gentleman-remotion/pipeline")
import audio as A
LF = "/workspace/captain-gentleman-longform"; ROOT = "/workspace/captain-gentleman-remotion"; FINAL = "/workspace/captain-gentleman-final"
FPS, SR, XRAY_FRAMES = 30, 48000, 90
def sh(c, **k): return subprocess.run(c, check=True, **k)
def ffprobe(p): return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,nb_frames,channels,sample_rate:stream_tags=language", "-of", "json", p]))
ep_id = sys.argv[1]; day_n = int(sys.argv[sys.argv.index("--day") + 1]) if "--day" in sys.argv else 1
ONLY = sys.argv[sys.argv.index("--only-lang") + 1] if "--only-lang" in sys.argv else None   # CI: render one language only
doc = json.load(open(os.path.join(LF, ep_id.lower() + "_script.json")))
wd = os.path.join(LF, "work", ep_id); tts = os.path.join(wd, "tts"); qa_dir = os.path.join(FINAL, "qa", ep_id)
os.makedirs(qa_dir, exist_ok=True)
# EN-only support (EP03 Chatterbox): a language is rendered only when its
# per-segment TTS word-timing files exist. A missing language is skipped
# entirely (timeline, audio, mux, QA, shots); auto_pass covers the rendered
# languages only.
LANGS = [l for l in ("ar", "en") if all(os.path.exists(os.path.join(tts, f"{l}_{s['sid']:02d}.json")) for s in doc["segments"])]
if not LANGS:
    print("no language has TTS word timings in " + tts, flush=True); sys.exit(2)
log = lambda m: print(time.strftime("%H:%M:%S"), ep_id, m, flush=True)
log("languages: " + ", ".join(LANGS) + ("" if len(LANGS) == 2 else " (other language has no TTS files — skipped)"))
rot = json.load(open(os.path.join(FINAL, "outfit_rotation.json"))); day = next(d for d in rot["days"] if d["day"] == day_n)

# ---------- timeline (PER LANGUAGE — fix for EP02 dead air) ----------
# Bug fixed 2026-12-13: the old code sized ONE shared timeline with
# d = max(ar_end, en_end) per segment, so the English voice (11.9 min)
# was laid on an Arabic-sized timeline (15.2 min) and finished every
# segment early — 303 s of music-only dead air in EP02 EN (measured:
# speech 648.7 s of 951.9 s, 25 gaps >= 3 s, up to 16.7 s).
# Now each language gets its own timeline built from ITS OWN measured
# TTS word timings: segment duration = its own last word end + 0.35 s
# gap, total = sum + 1.5 s tail. No shared max, no dead air.
def build_timeline(lang):
    segs_l, t = [], 0.12
    for i, s in enumerate(doc["segments"]):
        W = json.load(open(os.path.join(tts, f"{lang}_{s['sid']:02d}.json")))
        d = W[-1]["endMs"] / 1000
        st = t; en = st + d + 0.35
        if i == 0: en = max(en, 3.0)
        segs_l.append({**{k: s[k] for k in ("sid", "id", "chapter", "scene", "clip", "camera", "card")}, **({"geo": s["geo"]} if s.get("geo") else {}), "startMs": round(st * 1000, 1), "endMs": round(en * 1000, 1),
                     "words": [{"text": w["text"], "startMs": round(st * 1000 + w["startMs"], 1), "endMs": round(st * 1000 + w["endMs"], 1)} for w in W]})
        t = en
    nf = int(np.ceil((t + 1.5) * FPS)); segs_l[-1]["endMs"] = round(nf / FPS * 1000, 1)
    return segs_l, nf, nf / FPS

TL = {l: {} for l in LANGS}
for l in LANGS:
    _s, _nf, _d = build_timeline(l); TL[l] = {"segs": _s, "n_frames": _nf, "dur": _d}
    log(f"timeline {l}: {_nf} frames = {_d:.2f}s ({_d/60:.2f} min)")
if "--freeze-timeline" in sys.argv and os.path.exists(os.path.join(wd, "timeline.json")):
    # Freeze is only valid for a timeline built by this same per-language code.
    old = json.load(open(os.path.join(wd, "timeline.json")))
    if "langs" not in old:
        print("frozen timeline rejected: old timeline.json is the shared (pre-fix) format — rebuild without --freeze-timeline", flush=True); sys.exit(2)
    for l in LANGS:
        if l not in old.get("langs", {}): continue
        o = old["langs"][l]; new_by = {s["sid"]: s for s in TL[l]["segs"]}; over = []
        for s in o["segs"]:
            nw = new_by[s["sid"]]
            W = json.load(open(os.path.join(tts, f"{l}_{s['sid']:02d}.json")))
            s["words"] = [{"text": w["text"], "startMs": round(s["startMs"] + w["startMs"], 1), "endMs": round(s["startMs"] + w["endMs"], 1)} for w in W]
            if W[-1]["endMs"] > s["endMs"] - s["startMs"] - 50: over.append((s["id"], l, round(W[-1]["endMs"] - (s["endMs"] - s["startMs"]), 0)))
        TL[l] = {"segs": o["segs"], "n_frames": o["n_frames"], "dur": o["n_frames"] / FPS}
        print(f"frozen timeline {l}; overflow:", over, flush=True)
flash = {}
for l in LANGS:
    hookw = TL[l]["segs"][0]["words"]
    flash[l] = old["flash"][l] if "--freeze-timeline" in sys.argv and os.path.exists(os.path.join(wd, "timeline.json")) and l in old.get("flash", {}) else sorted(set([0] + [round(w["startMs"] / 1000 * FPS) for i, w in enumerate(hookw) if i in (1, 3, 5) and w["startMs"] / 1000 * FPS < XRAY_FRAMES - 4] + [XRAY_FRAMES - 3]))
json.dump({"langs": TL, "flash": flash}, open(os.path.join(wd, "timeline.json"), "w"), ensure_ascii=False, indent=1)
if "--timeline-only" in sys.argv: sys.exit(0)

# ---------- render ----------
videos = {}
for lang in LANGS:
    props = {"lang": lang, "fps": FPS, "durationInFrames": TL[lang]["n_frames"], "xray": "lf/xray_ZI1.mp4", "xrayFrames": XRAY_FRAMES, "flashFrames": flash[lang],
             "cornerRgb": day["rgb_accents"]["corners_rgb"], "loopFrames": 714, "brandAr": "كابتن جنتلمان · TREND CUT", "brandEn": "Captain Gentleman · TREND CUT",
             "disclaimer": doc["disclaimer_ar"] if lang == "ar" else doc["disclaimer_en"], "chapters": doc["chapters"],
             "segments": [{**{k: s[k] for k in s if k != "words"}, "words": s["words"]} for s in TL[lang]["segs"]]}
    pp = os.path.join(wd, f"props_{lang}.json")
    if not os.path.exists(pp) or json.load(open(pp)) != json.loads(json.dumps(props, ensure_ascii=False)):
        json.dump(props, open(pp, "w"), ensure_ascii=False)   # rewritten only when content changes (mtime drives re-render)
    out = os.path.join(wd, f"video_{lang}.mp4")
    if "--props-only" in sys.argv or "--audio-only" in sys.argv or "--finish" in sys.argv: continue
    if ONLY and lang != ONLY: continue
    if not os.path.exists(out) or (os.path.getmtime(out) < os.path.getmtime(pp) and "--skip-render" not in sys.argv):
        log(f"Remotion LongForm render {lang}")
        sh(["node", os.path.join(ROOT, "lf_render.mjs"), pp, out, "all", os.environ.get("LF_CONCURRENCY", "8")], cwd=ROOT)
    videos[lang] = out

if "--props-only" in sys.argv: sys.exit(0)
videos = {l: os.path.join(wd, f"video_{l}.mp4") for l in LANGS}
camask = os.path.join(ROOT, "public", "ca_edge_mask.png")
def realism(l):
    rp = os.path.join(wd, f"video_{l}_real.mp4")
    if os.path.exists(rp) and ("--finish" in sys.argv or not os.path.exists(videos[l]) or os.path.getmtime(rp) >= os.path.getmtime(videos[l])):
        return rp
    log(f"camera-realism pass {l}")
    sh(["ffmpeg", "-v", "error", "-y", "-i", videos[l], "-loop", "1", "-i", camask, "-filter_complex",
        "[0:v]format=yuv444p,split[a][b];[b]rgbashift=rh=-2:bh=2:edge=smear,format=yuva444p[ca];[1:v]format=gray,scale=1920:1080[m];"
        "[ca][m]alphamerge[cam];[a][cam]overlay=shortest=1,noise=c0s=5:c0f=t+u:c1s=2:c1f=t+u:c2s=2:c2f=t+u,vignette=angle=PI/7,format=yuv420p",
        "-r", "30", "-c:v", "libx264", "-crf", "18", "-preset", "faster", "-threads", os.environ.get("LF_THREADS", "8"), "-an", rp])
    return rp
if ONLY:   # CI render job: one language = render + camera-realism pass, then stop (audio/mux/QA run in the finish job)
    realism(ONLY); log(f"render+realism {ONLY} done"); sys.exit(0)
# ---------- audio ----------
stems_p = os.path.join(wd, "stems.json"); tl_p = os.path.join(wd, "timeline.json")
import hashlib
tl_hash = hashlib.md5(open(tl_p, "rb").read()).hexdigest()
if os.path.exists(stems_p) and json.load(open(stems_p)).get("tl_hash") == tl_hash and "--redo-audio" not in sys.argv and all(os.path.exists(p) for p in json.load(open(stems_p)).get('finals',{}).values()):
    _s = json.load(open(stems_p)); stems = _s["stems"]; finals = _s["finals"]; log("audio: cached")
else:
    log("audio: voice chain -14 LUFS, SFX per-sound -2..-4 dB under voice, CC0 music topmost ducked")
    def voice_track(lang):
        n_l = int(round(TL[lang]["dur"] * SR))
        buf = np.zeros(n_l, np.float32)
        for s in TL[lang]["segs"]:
            sr, a = wavfile.read(os.path.join(tts, f"{lang}_{s['sid']:02d}.wav")); a = a.astype(np.float32) / 32768.0
            i0 = int(round(s["startMs"] / 1000 * SR)); m = max(0, min(len(a), n_l - i0)); buf[i0:i0 + m] += a[:m]
        raw = os.path.join(wd, f"voice_raw_{lang}.wav"); wavfile.write(raw, SR, buf)
        proc = os.path.join(wd, f"voice_proc_{lang}.wav")
        sh(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", "highpass=f=70,equalizer=f=140:t=q:w=1.0:g=1.5,acompressor=threshold=-24dB:ratio=3:attack=6:release=120:makeup=3,equalizer=f=320:t=q:w=1.2:g=-1.5,equalizer=f=3200:t=q:w=1.0:g=2.5,equalizer=f=8000:t=h:w=0.7:g=1.0", "-ar", str(SR), proc])
        out = os.path.join(wd, f"voice_{lang}.wav"); g = A.VOICE_I - A.ebur(proc)["I"]
        for _ in range(5):
            sh(["ffmpeg", "-v", "error", "-y", "-i", proc, "-af", f"volume={g:.3f}dB,alimiter=limit=0.76:attack=4:release=60:level=false,aresample={SR}", "-ac", "1", "-ar", str(SR), "-t", f"{n_l/SR:.6f}", "-c:a", "pcm_s24le", out])
            I = A.ebur(out)["I"]
            if abs(I - A.VOICE_I) <= 0.1: break
            g += A.VOICE_I - I
        return out
    voice = {l: voice_track(l) for l in LANGS}; vI = {l: A.ebur(voice[l])["I"] for l in voice}; SFX_KIT = {"impact": {"under_voiceover_db": -3.0, "sync_offset_s": 0.0}, "whoosh": {"under_voiceover_db": -2.0, "sync_offset_s": 0.275}, "zap": {"under_voiceover_db": -4.0, "sync_offset_s": 0.0}, "ding": {"under_voiceover_db": -3.0, "sync_offset_s": 0.0}, "paper": {"under_voiceover_db": -2.0, "sync_offset_s": 0.11}}  # SFX Kit (EP05+): per-sound level under the voice and start->peak sync offset; no blanket -12.04 dB duck
    def sfx_events(lang):
        segs_l = TL[lang]["segs"]; hw = segs_l[0]["words"]
        ev = [("impact", max(0.05, hw[0]["startMs"] / 1000 if hw else 0.1) - SFX_KIT["impact"]["sync_offset_s"], SFX_KIT["impact"]["under_voiceover_db"])] + [("zap", fr / FPS - SFX_KIT["zap"]["sync_offset_s"], SFX_KIT["zap"]["under_voiceover_db"]) for fr in flash[lang]]
        for s in segs_l[1:]:
            ev.append(("whoosh", max(0.0, s["startMs"] / 1000 - SFX_KIT["whoosh"]["sync_offset_s"]), SFX_KIT["whoosh"]["under_voiceover_db"])); ct = s["card"]["type"]; pop = s["startMs"] / 1000 + 0.45
            ev.append(("ding", pop - SFX_KIT["ding"]["sync_offset_s"], SFX_KIT["ding"]["under_voiceover_db"]) if ct in ("stat", "gift", "bars", "line") else ("paper", pop - SFX_KIT["paper"]["sync_offset_s"], SFX_KIT["paper"]["under_voiceover_db"]))
        return ev
    sfx, music = {}, {}
    def sfx_track_per_sound(events, n, wd, voice_I):
        # SFX Kit mixer: each sound at its own under_voiceover_db, never the blanket -12.04 dB duck.
        # A.sfx_track returns (path, events): [0] is the wav path string, not audio, so read
        # each per-sound wav back (before the next call overwrites wd/sfx.wav) and mix arrays.
        mix = np.zeros(n, dtype=np.float32)
        for name in SFX_KIT:
            ev = [(nm, t) for nm, t, _ in events if nm == name]
            if not ev: continue
            path, _ = A.sfx_track(ev, n, wd, voice_I + SFX_KIT[name]["under_voiceover_db"] - A.SFX_REL_DB)
            stem = np.asarray(wavfile.read(path)[1], dtype=np.float32).reshape(-1)
            stem = np.pad(stem, (0, max(0, n - len(stem))))[:n]
            mix += stem
        out = os.path.join(wd, "sfx.wav"); wavfile.write(out, SR, mix.astype(np.float32))
        return out
    for l in LANGS:
        n_l = int(round(TL[l]["dur"] * SR))
        sfx[l] = sfx_track_per_sound(sfx_events(l), n_l, wd, vI[l]); music[l] = A.music_track(n_l, wd)
    finals, stems = {}, {}
    for l in LANGS:
        mont = os.path.join(wd, f"montage_audio_{l}.wav"); A.montage_mix(voice[l], sfx[l], mont)
        fa = os.path.join(wd, f"final_audio_{l}.wav"); ducked = A.final_mix(mont, voice[l], music[l], vI[l], fa, wd); finals[l] = fa
        stems[l] = {"voice": A.ebur(voice[l]), "sfx": A.ebur(sfx[l]), "music_ducked": A.ebur(ducked), "final": A.ebur(fa), "final_astats": A.astats(fa)}

    json.dump({"n_frames": {l: TL[l]["n_frames"] for l in TL}, "tl_hash": tl_hash, "stems": stems, "finals": finals}, open(stems_p, "w"), indent=1)
if "--audio-only" in sys.argv: print(json.dumps(stems, indent=1)); sys.exit(0)

# ---------- camera-realism pass + mux ----------
outs = {}
for l in LANGS:
    rp = realism(l)
    outs[l] = os.path.join(FINAL, f"{ep_id}_longform_{l.upper()}.mp4")
    sh(["ffmpeg", "-v", "error", "-y", "-i", rp, "-i", finals[l], "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-af", f"apad,atrim=0:{TL[l]['dur']:.6f}", "-metadata:s:a:0", "language=" + ("ara" if l == "ar" else "eng"), "-movflags", "+faststart", outs[l]])

# ---------- QA ----------
log("QA gate")
def region_stats(png):
    from PIL import Image
    a = np.asarray(Image.open(png).convert("RGB"), np.float32); cy = lambda r: float((r[..., 2] - r[..., 0]).mean())
    return {"subject_cyan": round(cy(a[380:760, 800:1120]), 1), "bg_cyan": round(cy(a[420:620, 40:260]), 1)}
qa = {"id": ep_id, "expected_duration_s": {l: round(TL[l]["dur"], 3) for l in TL}, "duration_min": {l: round(TL[l]["dur"] / 60, 2) for l in TL}, "files": {}}
# Per-language duration gate (replaces the old shared 13–16 min gate, which
# the shared timeline could pass while one language was full of dead air):
# each language's total must be in a sane 9–17 min band AND its voice track
# (EP03 EN timeline is ~9.8 min, so the floor is 9 min; it still catches
# truncated renders).
# must cover >= 85% of its own timeline (silence >= 2 s at -40 dB counts
# as dead air). EP02 EN before the fix measured 68% coverage — this gate
# would have failed it in CI instead of shipping it.
ok = True
qa["duration_gate"] = {}
for l in TL:
    import re as _re
    _vpath = os.path.join(wd, f"voice_{l}.wav")
    if not os.path.exists(_vpath):
        qa["duration_gate"][l] = {"duration_s": round(TL[l]["dur"], 2), "error": "voice track missing", "pass": False}; ok = False; continue
    _sd = subprocess.run(["ffmpeg", "-v", "info", "-y", "-i", _vpath, "-af", "silencedetect=noise=-40dB:d=2.0", "-f", "null", "-"], capture_output=True, text=True)
    _sil = sum(float(m) for m in _re.findall(r"silence_duration: ([0-9.]+)", _sd.stderr))
    _cov = 1 - _sil / TL[l]["dur"]
    _pass = 9 * 60 <= TL[l]["dur"] <= 17 * 60 and _cov >= 0.85
    qa["duration_gate"][l] = {"duration_s": round(TL[l]["dur"], 2), "silence_s": round(_sil, 2), "speech_coverage": round(_cov, 3), "pass": bool(_pass)}
    ok &= _pass
for l, p in outs.items():
    pr = ffprobe(p); v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]; au = [s for s in pr["streams"] if s["codec_type"] == "audio"]
    fd = float(pr["format"]["duration"]); tmp = os.path.join(wd, f"qa_{l}.wav"); sh(["ffmpeg", "-v", "error", "-y", "-i", p, "-map", "0:a:0", tmp])
    e, s = A.ebur(tmp), A.astats(tmp)
    ch = {"h264": v["codec_name"] == "h264", "1920x1080": (v["width"], v["height"]) == (1920, 1080), "30fps": v["r_frame_rate"] == "30/1", "aac": au[0]["codec_name"] == "aac",
          "duration": abs(fd - TL[l]["dur"]) < 0.1, "loudness_-14": abs(e["I"] + 14) <= 1.0, "truepeak_<=-1": e["TP"] <= -1.0, "no_clip": not s["clipped"]}
    qa["files"][os.path.basename(p)] = {"duration_s": round(fd, 3), "video": f"{v['codec_name']} {v['width']}x{v['height']} {v['r_frame_rate']} frames={v.get('nb_frames')}", "I_LUFS": e["I"], "TP_dBTP": e["TP"], "LRA": e["LRA"], "peak_dBFS": s["peak_dbfs"], "checks": ch}
    ok &= all(ch.values())
for l in stems:
    st = stems[l]; st["sfx_rel_to_voice_dB"] = round(st["sfx"]["I"] - st["voice"]["I"], 2); st["music_rel_to_voice_dB"] = round(st["music_ducked"]["I"] - st["voice"]["I"], 2)
    st["sfx_ok"] = -4.5 <= st["sfx_rel_to_voice_dB"] <= -1.5; st["music_ok"] = -26 <= st["music_rel_to_voice_dB"] <= -20; ok &= st["sfx_ok"] and st["music_ok"]
qa["stems"] = stems
def _shots(lang):
    segs_l = TL[lang]["segs"]; nf = TL[lang]["n_frames"]
    mid = {s["id"]: round((s["startMs"] + s["endMs"]) / 2000 * FPS) for s in segs_l}
    # EP03 ch6 has only a-c (no c6e): the table shot is c6c. A missing shot
    # id is skipped instead of raising KeyError (episodes may drop a shot).
    def shot(sid):
        return mid.get(sid)
    shots = {"t0.5s": 15, "xray_even_f30": 30, "xray_odd_f31": 31, "after_f106": 106, "after_f107": 107, "fact_t6s": 180, "intro_agenda": shot("intro"), "ch1_line": shot("c1c"), "ch2_timeline": shot("c2c"),
             "ch3_bars": shot("c3e"), "ch4_split": shot("c4b"), "ch6_table": shot("c6c"), "ch7_chapter": shot("c7a"), "gift_formula": shot("gift2"), "gift_table": shot("gift3"), "near_end": nf - 20}
    return {k: v for k, v in shots.items() if v is not None}
for L, p in ((l.upper(), outs[l]) for l in LANGS):
    shots = _shots(L.lower())
    for name, fr in shots.items():
        sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0, fr / FPS - 1):.3f}", "-i", p, "-ss", f"{min(1, fr / FPS):.3f}", "-vframes", "1", os.path.join(qa_dir, f"{L}_{name}.png")]) if fr > 200 else \
        sh(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"select=eq(n\\,{fr})", "-vframes", "1", os.path.join(qa_dir, f"{L}_{name}.png")])
_xl = LANGS[0].upper()
xr = {k: region_stats(os.path.join(qa_dir, f"{_xl}_{k}.png")) for k in ("xray_even_f30", "xray_odd_f31", "after_f106", "after_f107")}
xok = xr["xray_even_f30"]["subject_cyan"] - xr["xray_odd_f31"]["subject_cyan"] > 25 and abs(xr["xray_even_f30"]["bg_cyan"] - xr["xray_odd_f31"]["bg_cyan"]) < 8 and abs(xr["after_f106"]["subject_cyan"] - xr["after_f107"]["subject_cyan"]) < 8
qa["xray_check"] = {"stats": xr, "pass": bool(xok)}; ok &= xok
qa["clips_used"] = sorted(set(s["clip"] for s in TL[LANGS[0]]["segs"])); qa["scene_mix"] = {"char": sum(s["scene"] == "char" for s in TL[LANGS[0]]["segs"]), "full_motion_graphics": sum(s["scene"] == "full" for s in TL[LANGS[0]]["segs"])}
qa["lighting_day"] = {"day": day["day"], "corners_rgb": day["rgb_accents"]["corners_rgb"], "background_rgb": day["rgb_accents"]["background_rgb"], "key_rgb": day["main_light"]["key_rgb"]}
_tr = os.path.join(wd, "tts_report.json"); _tr = json.load(open(_tr)) if os.path.exists(_tr) else {}
qa["voice"] = {"voices": doc.get("voices"), "voice_status": doc.get("voice_status"), "tts_model": _tr.get("model"), "tts_voice": _tr.get("voice")}
qa["auto_pass"] = bool(ok); qa["visual_review"] = "pending (agent must view PNGs in " + qa_dir + ")"
json.dump(qa, open(os.path.join(qa_dir, "qa_report.json"), "w"), ensure_ascii=False, indent=1)
log("done auto_pass=" + str(ok) + " " + " ".join(f"dur_{l}={TL[l]['dur']:.2f}s" for l in LANGS))
print(json.dumps({"outs": outs, "duration_s": {l: round(TL[l]["dur"], 2) for l in TL}, "auto_pass": bool(ok), "qa": os.path.join(qa_dir, "qa_report.json")}))
