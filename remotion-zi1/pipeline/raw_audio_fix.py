#!/usr/bin/env python3
"""Denoise + broadcast-normalise the audio track of the raw videos_front clips IN PLACE (video stream copied bit-exact).
Originals are backed up once to videos_front_original_audio_backup/. Chain: highpass 80 Hz, afftdn, loudnorm -14 LUFS / -1.5 dBTP (two-pass, linear)."""
import json, os, re, shutil, subprocess, sys
D = "/workspace/captain-gentleman-local-videos/videos_front"
B = "/workspace/captain-gentleman-local-videos/videos_front_original_audio_backup"
os.makedirs(B, exist_ok=True)
res = {}
for fn in sorted(f for f in os.listdir(D) if f.endswith(".mp4")):
    src = os.path.join(D, fn); bak = os.path.join(B, fn)
    if not os.path.exists(bak): shutil.copy2(src, bak)
    has_a = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", bak]).strip()
    if not has_a: res[fn] = "no audio stream"; continue
    pre = "highpass=f=80,afftdn=nr=12:nf=-40:tn=1"
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", bak, "-map", "0:a", "-af", pre + ",loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(re.findall(r"\{[^{}]*\}", e)[-1])
    af = pre + f",loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000"
    tmp = src + ".tmp.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", bak, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp], check=True)
    os.replace(tmp, src)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-map", "0:a", "-af", "ebur128=peak=true,astats=measure_overall=Peak_level:measure_perchannel=none", "-f", "null", "-"], capture_output=True, text=True).stderr
    summ = r[r.rfind("Summary:"):]
    res[fn] = {"before_I": float(m["input_i"]), "before_TP": float(m["input_tp"]), "after_I": float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1)), "after_TP": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1)), "sample_peak_dB": float(re.findall(r"Peak level dB:\s+(-?[\d.]+)", r)[-1])}
json.dump(res, open(os.path.join(D, "audio_fix_report.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
