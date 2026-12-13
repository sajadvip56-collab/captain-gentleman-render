#!/usr/bin/env python3
"""Build graded slow-mo DoF plates (rembg mask, background glow, white key) for all 10 front clips.
Usage: build_plates.py [--day N] [clip ...]   (day N lighting from outfit_rotation.json; default day 1 = green bg / white key)
Day 1 -> work/plates/<clip>/ ; day N>1 -> work/plates_dayN/<clip>/ (rembg masks reused from day 1, only relit)."""
import os, sys, json, shutil
sys.path.insert(0, "/workspace/captain-gentleman-remotion/pipeline")
import plates as P
SRC = "/workspace/captain-gentleman-local-videos/videos_front"
LF = "/workspace/captain-gentleman-longform"
args = sys.argv[1:]; day = 1
if "--day" in args:
    i = args.index("--day"); day = int(args[i + 1]); del args[i:i + 2]
ids = args or ["ZI1","ZI2","ZI3","ZI4","ZI5","ZO1","ZO2","ZO3","ZO4","ZO5"]
rot = json.load(open("/workspace/captain-gentleman-final/outfit_rotation.json")); d = next(x for x in rot["days"] if x["day"] == day)
light = {"bg_glow_rgb": d["rgb_accents"]["background_rgb"], "bg_glow_strength": 0.30, "key_rgb": d["main_light"]["key_rgb"], "key_side": d["main_light"]["key_side"], "key_strength": 0.10}
OUT = os.path.join(LF, "work", "plates" if day == 1 else f"plates_day{day}")
for cid in ids:
    wd = os.path.join(OUT, cid); os.makedirs(wd, exist_ok=True)
    base = os.path.join(LF, "work", "plates", cid)
    if day != 1:
        for f in ("slow_graded.mp4", "masks.npy"):
            if os.path.exists(os.path.join(base, f)) and not os.path.exists(os.path.join(wd, f)): shutil.copy(os.path.join(base, f), os.path.join(wd, f))
    elif cid == "ZI1" and not os.path.exists(os.path.join(wd, "dof_slow.mp4")) and os.path.isdir("/workspace/captain-gentleman-remotion/work/ZI1/plates"):
        src = "/workspace/captain-gentleman-remotion/work/ZI1/plates"
        for f in ("slow_graded.mp4", "masks.npy", "dof_slow.mp4", "xray_hook.mp4", "light.json"):
            shutil.copy(os.path.join(src, f), os.path.join(wd, f))
    r = P.build(cid, os.path.join(SRC, cid + ".mp4"), wd, 60, 90, light=light)
    print(cid, json.dumps({k: r[k] for k in ("slow_frames", "hook_start_slow_frame")}), flush=True)
print("ALL_DONE", OUT, flush=True)
