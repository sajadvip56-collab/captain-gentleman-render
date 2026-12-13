#!/usr/bin/env python3
"""Readable script (.md) from epNN_script.json + timeline. Usage: make_script_md.py EP01"""
import json, sys
ep = sys.argv[1]; LF = "/workspace/captain-gentleman-longform"
d = json.load(open(f"{LF}/{ep.lower()}_script.json")); t = json.load(open(f"{LF}/work/{ep}/timeline.json"))
st = {s["id"]: s["startMs"] for s in t["segs"]}
L = [f"# {ep} — {d['title_ar']}", f"## {d['title_en']}", "", f"- Voices: AR {d['voices']['ar']} (full tashkeel Fusha) / EN {d['voices']['en']}",
     f"- Voice status: {json.dumps(d['voice_status'], ensure_ascii=False)}", f"- Delivery: {d['delivery']}", f"- Duration: {t['n_frames']/30/60:.2f} min (1920x1080, 30 fps)", ""]
for s in d["segments"]:
    ms = st[s["id"]] / 1000
    L += [f"### [{int(ms//60)}:{int(ms%60):02d}] {s['id']} | chapter {s['chapter']} | {s['scene']} | clip {s['clip']} | card {s['card']['type']}", "", "AR (TTS, full tashkeel): " + s["ar_tts"], "", "EN: " + s["en"], ""]
L += ["## Sources"] + ["- " + x for x in d["sources"]]
open(f"{LF}/{ep.lower()}_script.md", "w").write("\n".join(L)); print(len(L))
