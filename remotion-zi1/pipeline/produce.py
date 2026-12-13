#!/usr/bin/env python3
"""Captain Gentleman — full local production for ONE episode id (AR + EN + multilang) with QA gate.
Usage: .venv/bin/python pipeline/produce.py ZI1 [--force]
NEVER uploads anything. Outputs to /workspace/captain-gentleman-final/."""
import json, os, shutil, subprocess, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import audio as A
import plates as P

ROOT = "/workspace/captain-gentleman-remotion"
FINAL = "/workspace/captain-gentleman-final"
SCRIPTS = os.path.join(FINAL, "scripts_all_10.json")
FPS = 30
XRAY_FRAMES = 90  # 0..89 = first 3.0 s only

def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def ffprobe(path):
    return json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,nb_frames,channels,sample_rate:stream_tags=language:stream_disposition=default", "-of", "json", path]))

def fmt_ts(sec):
    return f"{int(sec // 60):02d}:{int(sec % 60):02d}"

def metadata(doc, ep, secs, duration):
    t1 = ep["sections"][1]; t2 = next(s for s in ep["sections"] if s["role"] == "tier2"); t3 = ep["sections"][-1]
    clean = lambda s: s.replace(A_CTA_AR, "").replace(A_CTA_EN, "").strip()
    tag_topic_ar = "#" + ep["topic_ar"].replace(" ", "_"); tag_topic_en = "#" + "".join(w.capitalize() for w in ep["topic_en"].split())
    tags = ["#اقتصاد", "#شرح_اقتصادي", tag_topic_ar, "#كابتن_جنتلمان", "#اقتصاد_مبسط", "#Economy", tag_topic_en, "#CaptainGentleman"]
    desc_ar = "\n".join([
        f"{ep['topic_ar']} بشرح كابتن جنتلمان: {clean(ep['sections'][0]['ar'])}",
        f"في أقل من {int(round(duration))} ثانية: معلومة سريعة، ثم الخلاصة الكبرى، ثم هدية عملية تطبّقها فوراً.",
        "",
        "أهم النقاط:",
        f"• معلومة سريعة: {clean(t1['ar']).replace('معلومة سريعة: ', '')}",
        f"• الخلاصة الكبرى: {clean(t2['ar']).replace('الخلاصة الكبرى: ', '')}",
        f"• هديتك العملية: {clean(t3['ar']).replace('وهديتك: ', '')}",
        "",
        "قناة TREND CUT: https://www.youtube.com/@Trende_plus",
        "فيديوهات مرتبطة: https://www.youtube.com/@Trende_plus/videos",
        "",
        f"الكلمات المفتاحية: {ep['topic_ar']}، اقتصاد، شرح اقتصادي، اقتصاد مبسط، كابتن جنتلمان",
        "",
        "إخلاء مسؤولية: هذا المحتوى تحليل اقتصادي تعليمي ولا يُعد نصيحة مالية أو استثمارية.",
        "إفصاح الشفافية: يحتوي هذا الفيديو على مشاهد وصوت مولّدين بالذكاء الاصطناعي لأغراض تعليمية وتوضيحية.",
        "الموسيقى: مقطوعة أصلية مولّدة محلياً بالكود ومُتاحة CC0 (بدون حقوق طرف ثالث).",
        "",
        " ".join(tags)])
    desc_en = "\n".join([
        f"{ep['topic_en']} explained by Captain Gentleman: {clean(ep['sections'][0]['en'])}",
        f"In under {int(round(duration))} seconds: a quick fact, the big takeaway, then a practical bonus you can use right away.",
        "",
        "Key points:",
        f"• Quick fact: {clean(t1['en']).replace('Quick fact: ', '')}",
        f"• Big takeaway: {clean(t2['en']).replace('The big takeaway: ', '')}",
        f"• Your bonus: {clean(t3['en']).replace('Your bonus: ', '')}",
        "",
        "TREND CUT channel: https://www.youtube.com/@Trende_plus",
        "Related videos: https://www.youtube.com/@Trende_plus/videos",
        "",
        "Disclaimer: Educational economic analysis only. Not financial or investment advice.",
        "Disclosure: This video contains altered or synthetic (AI-generated) visuals and audio for educational purposes.",
        "Music: original track generated locally in code, released CC0 (no third-party rights).",
        "",
        " ".join(tags)])
    pinned_ar = (f"هدية الحلقة: {clean(t3['ar']).replace('وهديتك: ', '')}\n"
                 f"جرّبها الآن واكتب نتيجتك في التعليقات 👇\n"
                 f"باقي الحلقات: https://www.youtube.com/@Trende_plus/videos\n"
                 "محتوى تعليمي وليس نصيحة مالية.")
    pinned_en = (f"Episode bonus: {clean(t3['en']).replace('Your bonus: ', '')}\n"
                 "Try it now and drop your result below 👇\n"
                 "More episodes: https://www.youtube.com/@Trende_plus/videos\n"
                 "Educational content, not financial advice.")
    return {"id": ep["id"], "title_ar": ep["title_ar"], "title_en": ep["title_en"], "description_ar": desc_ar, "description_en": desc_en,
            "hashtags": tags, "tags": [ep["topic_ar"], ep["topic_en"], "اقتصاد", "شرح اقتصادي", "economy explained", "Captain Gentleman", "كابتن جنتلمان", "TREND CUT"],
            "pinned_comment_ar": pinned_ar, "pinned_comment_en": pinned_en, "categoryId": "27", "defaultLanguage": "ar", "defaultAudioLanguage": "ar",
            "containsSyntheticMedia": True, "status_for_api": {"privacyStatus": "unlisted", "containsSyntheticMedia": True, "selfDeclaredMadeForKids": False}, "madeForKids": False, "privacyStatus_if_uploaded": "unlisted (manual approval only; produce pipeline never uploads)",
            "basis": "Template from /workspace/captain-gentleman-complete-package.md §3–4 (keyword-led first line, curiosity line, key points, links, disclaimer, AI disclosure, 3 core + few extended hashtags, <15) and competitor formats in /workspace/captain-gentleman-reverse-engineering.md."}

MUSIC_LICENSE = """Background music in every Captain Gentleman video produced by this pipeline
Origin: synthesised locally, note by note, by /workspace/captain-gentleman-remotion/pipeline/audio.py (music_track):
sine/harmonic pads on an Am-F-C-G progression, low-pass filter, synthetic noise-reverb. No samples, loops, presets,
recordings or third-party audio of any kind are used. Author: Captain Gentleman pipeline (generated 2026-12-12).
License: CC0 1.0 Universal (public domain dedication) - https://creativecommons.org/publicdomain/zero/1.0/
Sound effects (impact, whoosh, zap, coin ding, paper) are also synthesised from noise/sine in audio.py - same CC0 status.
Voices: Microsoft Edge neural TTS via the free edge-tts library (ar-SA-HamedNeural, en-GB-ThomasNeural (voice standard v2; was en-GB-RyanNeural)).
"""

A_CTA_AR = "تابع كابتن جنتلمان."
A_CTA_EN = "Follow Captain Gentleman."

def region_stats(png):
    from PIL import Image
    a = np.asarray(Image.open(png).convert("RGB"), np.float32)
    cyan = lambda r: float((r[..., 2] - r[..., 0]).mean())
    subj = a[380:760, 800:1120]      # torso/face area of a centred subject
    bg = a[420:620, 40:260]           # left background strip
    return {"subject_cyan": round(cyan(subj), 1), "bg_cyan": round(cyan(bg), 1)}

ROTATION = os.path.join(FINAL, "outfit_rotation.json")
def lighting_for(ep_id):
    """Day entry assigned to this video (used_for == id) else the next unused day, which is then assigned."""
    rot = json.load(open(ROTATION))
    d = next((x for x in rot["days"] if x.get("used_for") == ep_id), None)
    if d is None:
        d = next(x for x in rot["days"] if x["status"] == "unused")
        d["status"], d["used_on"], d["used_for"] = "used", time.strftime("%Y-%m-%d"), ep_id
        d["note"] = "lighting/RGB applied in montage; raw clip outfit is F1 (clip generated before rotation)"
        json.dump(rot, open(ROTATION, "w"), ensure_ascii=False, indent=1)
    return d

def produce(ep_id, force=False):
    doc = json.load(open(SCRIPTS))
    ep = next(e for e in doc["episodes"] if e["id"] == ep_id)
    wd = os.path.join(ROOT, "work", ep_id); os.makedirs(wd, exist_ok=True)
    qa_dir = os.path.join(FINAL, "qa", ep_id); os.makedirs(qa_dir, exist_ok=True)
    log = lambda m: print(time.strftime("%H:%M:%S"), ep_id, m, flush=True)

    log("TTS + WordBoundary timings")
    tts = A.tts_all(ep, doc["voices"], wd, force)
    secs, n_frames = A.timeline(ep, tts)
    hookw = secs[0]["words"]["ar"]
    flash = sorted(set([0] + [A_f for A_f in [round(w["startMs"] / 1000 * FPS) for i, w in enumerate(hookw) if i in (1, 3, 5)] if A_f < XRAY_FRAMES - 4] + [XRAY_FRAMES - 3]))
    json.dump({"secs": secs, "n_frames": n_frames, "flash": flash}, open(os.path.join(wd, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    log(f"timeline {n_frames} frames = {n_frames / FPS:.3f}s, flashes {flash}")

    log("plates (slow-mo, grade, rembg mask, DoF, X-ray-in-mask)")
    day = lighting_for(ep_id)
    light = {"bg_glow_rgb": day["rgb_accents"]["background_rgb"], "bg_glow_strength": 0.30, "key_rgb": day["main_light"]["key_rgb"], "key_side": day["main_light"]["key_side"], "key_strength": 0.10}
    pl = P.build(ep_id, ep["source_clip"], os.path.join(wd, "plates"), n_frames, XRAY_FRAMES, force=force, light=light)
    pub = os.path.join(ROOT, "public"); os.makedirs(os.path.join(pub, "plates"), exist_ok=True); os.makedirs(os.path.join(pub, "fonts"), exist_ok=True)
    font = os.path.join(pub, "fonts", "Cairo.ttf")
    if not os.path.exists(font):
        shutil.copy("/usr/share/fonts/truetype/sand-box/google/Cairo/Cairo-VariableFont_slnt,wght.ttf", font)
    for f in os.listdir(os.path.join(pub, "plates")):
        os.remove(os.path.join(pub, "plates", f))  # only this pipeline's own copies
    shutil.copy(pl["dof_long"], os.path.join(pub, "plates", f"{ep_id}_dof.mp4"))
    shutil.copy(pl["xray_hook"], os.path.join(pub, "plates", f"{ep_id}_xray.mp4"))

    videos = {}
    for lang in ("ar", "en"):
        props = {"lang": lang, "fps": FPS, "durationInFrames": n_frames, "plate": f"plates/{ep_id}_dof.mp4", "xray": f"plates/{ep_id}_xray.mp4",
                 "xrayFrames": XRAY_FRAMES, "flashFrames": flash, "cornerRgb": day["rgb_accents"]["corners_rgb"], "brandAr": "كابتن جنتلمان · TREND CUT", "brandEn": "Captain Gentleman · TREND CUT",
                 "disclaimer": doc["disclaimer_ar"] if lang == "ar" else doc["disclaimer_en"],
                 "sections": [{"sid": s["sid"], "role": s["role"], "camera": s["camera"], "card": s["card"], "startMs": sc["startMs"], "endMs": sc["endMs"], "words": sc["words"][lang]} for s, sc in zip(ep["sections"], secs)]}
        pp = os.path.join(wd, f"props_{lang}.json"); json.dump(props, open(pp, "w"), ensure_ascii=False)
        out = os.path.join(wd, f"video_{lang}.mp4")
        if force or not os.path.exists(out):
            log(f"Remotion render {lang}")
            sh(["node", os.path.join(ROOT, "render.mjs"), pp, out], cwd=ROOT)
        videos[lang] = out

    log("audio: voice chain, SFX 25%, montage mix, CC0 music topmost")
    n = int(round(n_frames / FPS * A.SR))
    voice = {l: A.voice_track(ep, tts, secs, l, n_frames, wd) for l in ("ar", "en")}
    vI = {l: A.ebur(voice[l])["I"] for l in voice}
    events = A.sfx_events(ep, secs, flash)
    sfx, _ = A.sfx_track(events, n, wd, vI["ar"])
    music = A.music_track(n, wd)
    finals_audio, stems = {}, {}
    for l in ("ar", "en"):
        mont = os.path.join(wd, f"montage_audio_{l}.wav"); A.montage_mix(voice[l], sfx, mont)
        # stage 1 (montage complete): video + voice + SFX
        sh(["ffmpeg", "-v", "error", "-y", "-i", videos[l], "-i", mont, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", os.path.join(wd, f"montage_{l}.mp4")])
        fa = os.path.join(wd, f"final_audio_{l}.wav")
        ducked = A.final_mix(mont, voice[l], music, vI[l], fa, wd)
        finals_audio[l] = fa
        stems[l] = {"voice": A.ebur(voice[l]), "sfx": A.ebur(sfx), "music_ducked": A.ebur(ducked), "final": A.ebur(fa), "final_astats": A.astats(fa), "voice_astats": A.astats(voice[l])}

    log("camera-realism pass (grain, edge chromatic aberration, vignette)")
    camask = os.path.join(ROOT, "public", "ca_edge_mask.png")
    if not os.path.exists(camask):
        from PIL import Image
        yy, xx = np.mgrid[0:1080, 0:1920].astype(np.float32)
        r = np.sqrt(((xx - 960) / 960) ** 2 + ((yy - 540) / 540) ** 2)
        Image.fromarray((np.clip((r - 0.55) / 0.6, 0, 1) ** 1.5 * 255).astype(np.uint8)).save(camask)
    for l in ("ar", "en"):
        rp = os.path.join(wd, f"video_{l}_real.mp4")
        if force or not os.path.exists(rp) or os.path.getmtime(rp) < os.path.getmtime(videos[l]):
            sh(["ffmpeg", "-v", "error", "-y", "-i", videos[l], "-loop", "1", "-i", camask, "-filter_complex",
                "[0:v]format=yuv444p,split[a][b];[b]rgbashift=rh=-2:bh=2:edge=smear,format=yuva444p[ca];[1:v]format=gray,scale=1920:1080[m];"
                "[ca][m]alphamerge[cam];[a][cam]overlay=shortest=1,noise=c0s=5:c0f=t+u:c1s=2:c1f=t+u:c2s=2:c2f=t+u,vignette=angle=PI/7,format=yuv420p",
                "-r", "30", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-an", rp])
        videos[l] = rp

    log("mux finals")
    dur = n_frames / FPS
    outs = {"ar": os.path.join(FINAL, f"{ep_id}_final_AR.mp4"), "en": os.path.join(FINAL, f"{ep_id}_final_EN.mp4"), "multi": os.path.join(FINAL, f"{ep_id}_final_multilang.mp4")}
    for l, key in (("ar", "ar"), ("en", "en")):
        lang3 = "ara" if l == "ar" else "eng"
        sh(["ffmpeg", "-v", "error", "-y", "-i", videos[l], "-i", finals_audio[l], "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-af", f"apad,atrim=0:{dur:.6f}", "-metadata:s:a:0", f"language={lang3}", "-movflags", "+faststart", outs[key]])
    sh(["ffmpeg", "-v", "error", "-y", "-i", videos["ar"], "-i", finals_audio["ar"], "-i", finals_audio["en"], "-map", "0:v", "-map", "1:a", "-map", "2:a",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-filter:a:0", f"apad,atrim=0:{dur:.6f}", "-filter:a:1", f"apad,atrim=0:{dur:.6f}",
        "-metadata:s:a:0", "language=ara", "-metadata:s:a:0", "title=العربية", "-metadata:s:a:1", "language=eng", "-metadata:s:a:1", "title=English",
        "-disposition:a:0", "default", "-disposition:a:1", "0", "-movflags", "+faststart", outs["multi"]])

    log("QA gate")
    qa = {"id": ep_id, "expected_duration_s": round(dur, 3), "files": {}}
    ok = True
    for k, p in outs.items():
        pr = ffprobe(p)
        v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]
        auds = [s for s in pr["streams"] if s["codec_type"] == "audio"]
        fdur = float(pr["format"]["duration"])
        checks = {"h264": v["codec_name"] == "h264", "1920x1080": (v["width"], v["height"]) == (1920, 1080), "30fps": v["r_frame_rate"] == "30/1",
                  "aac": all(a["codec_name"] == "aac" for a in auds), "audio_tracks": len(auds) == (2 if k == "multi" else 1), "duration": abs(fdur - dur) < 0.05}
        loud = [A.ebur(p if i == 0 else p) for i in range(1)]
        tracks = []
        for ai in range(len(auds)):
            tmp = os.path.join(wd, f"qa_{k}_{ai}.wav")
            sh(["ffmpeg", "-v", "error", "-y", "-i", p, "-map", f"0:a:{ai}", tmp])
            e, s = A.ebur(tmp), A.astats(tmp)
            tracks.append({"lang": auds[ai].get("tags", {}).get("language"), "I_LUFS": e["I"], "TP_dBTP": e["TP"], "LRA": e["LRA"], "peak_dBFS": s["peak_dbfs"], "clipped": s["clipped"]})
            checks[f"a{ai}_loudness"] = abs(e["I"] + 14) <= 1.0
            checks[f"a{ai}_truepeak"] = e["TP"] <= -1.0
            checks[f"a{ai}_noclip"] = not s["clipped"]
        qa["files"][os.path.basename(p)] = {"duration_s": round(fdur, 3), "video": f"{v['codec_name']} {v['width']}x{v['height']} {v['r_frame_rate']} frames={v.get('nb_frames')}", "audio": tracks, "checks": checks}
        ok &= all(checks.values())
    for l in stems:
        st = stems[l]
        st["sfx_rel_to_voice_dB"] = round(st["sfx"]["I"] - st["voice"]["I"], 2)
        st["sfx_amplitude_ratio"] = round(10 ** (st["sfx_rel_to_voice_dB"] / 20), 3)
        st["music_rel_to_voice_dB"] = round(st["music_ducked"]["I"] - st["voice"]["I"], 2)
        ok &= abs(st["sfx_rel_to_voice_dB"] + 12.04) <= 0.6 and -26 <= st["music_rel_to_voice_dB"] <= -20
    qa["stems"] = stems
    # frames: 0.5s, 2.0s, mid, near-end + X-ray proof pairs (even/odd inside 0–3 s, pair after 3.5 s)
    shots = {"t0.5s": 15, "t2.0s": 60, "mid": n_frames // 2, "near_end": n_frames - 20, "xray_even_f30": 30, "xray_odd_f31": 31, "after_f106": 106, "after_f107": 107}
    for l, p in (("AR", outs["ar"]), ("EN", outs["en"])):
        for name, fr in shots.items():
            sh(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"select=eq(n\\,{fr})", "-vframes", "1", os.path.join(qa_dir, f"{l}_{name}.png")])
    xr = {name: region_stats(os.path.join(qa_dir, f"AR_{name}.png")) for name in ("xray_even_f30", "xray_odd_f31", "after_f106", "after_f107")}
    xray_ok = (xr["xray_even_f30"]["subject_cyan"] - xr["xray_odd_f31"]["subject_cyan"] > 25 and abs(xr["xray_even_f30"]["bg_cyan"] - xr["xray_odd_f31"]["bg_cyan"]) < 8
               and abs(xr["after_f106"]["subject_cyan"] - xr["after_f107"]["subject_cyan"]) < 8)
    qa["xray_check"] = {"stats": xr, "pass": bool(xray_ok)}
    ok &= xray_ok
    sh(["ffmpeg", "-v", "error", "-y", "-i", outs["ar"], "-vf", f"select='eq(n\\,15)+eq(n\\,30)+eq(n\\,31)+eq(n\\,60)+eq(n\\,106)+eq(n\\,{n_frames//2})+eq(n\\,{n_frames-20})+eq(n\\,{n_frames//3})',scale=640:-1,tile=4x2", "-vframes", "1", os.path.join(qa_dir, "AR_contact_sheet.png")])
    qa["auto_pass"] = bool(ok)
    qa["visual_review"] = "pending (agent must Read the PNGs in " + qa_dir + ")"
    json.dump(qa, open(os.path.join(qa_dir, "qa_report.json"), "w"), ensure_ascii=False, indent=1)
    meta = metadata(doc, ep, secs, dur)
    open(os.path.join(FINAL, "MUSIC_LICENSE_CC0.txt"), "w").write(MUSIC_LICENSE)
    json.dump(meta, open(os.path.join(FINAL, f"{ep_id}_metadata.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(FINAL, f"{ep_id}_description_AR.txt"), "w").write(meta["description_ar"]); open(os.path.join(FINAL, f"{ep_id}_description_EN.txt"), "w").write(meta["description_en"])
    open(os.path.join(FINAL, f"{ep_id}_pinned_comment_AR.txt"), "w").write(meta["pinned_comment_ar"])
    log(f"done auto_pass={ok}")
    return {"files": [os.path.basename(p) for p in outs.values()], "duration_s": round(dur, 3), "resolution": "1920x1080", "fps": FPS, "qa_auto_pass": bool(ok), "qa_report": os.path.join(qa_dir, "qa_report.json")}

if __name__ == "__main__":
    print(json.dumps(produce(sys.argv[1], "--force" in sys.argv), ensure_ascii=False, indent=1))
