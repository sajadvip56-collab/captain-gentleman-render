#!/usr/bin/env python3
"""Readable script (.md) from epNN_script.json + timeline. Usage: make_script_md.py EP01"""
import json, sys
ep = sys.argv[1]; LF = "/workspace/captain-gentleman-longform"
d = json.load(open(f"{LF}/{ep.lower()}_script.json")); t = json.load(open(f"{LF}/work/{ep}/timeline.json"))
# Per-language timelines (fix 2026-12-13): show both AR and EN timestamps.
# EN-only support (EP03 Chatterbox): a missing language shows "—" timestamps.
st_ar = {s["id"]: s["startMs"] for s in t["langs"]["ar"]["segs"]} if "ar" in t["langs"] else {}
st_en = {s["id"]: s["startMs"] for s in t["langs"]["en"]["segs"]} if "en" in t["langs"] else {}
def _ts(ms):
    return f"{int(ms // 60000)}:{int(ms % 60000 // 1000):02d}" if ms is not None else "—"
_av = [l for l in ("ar", "en") if l in t["langs"]]
L = [f"# {ep} — {d['title_ar']}", f"## {d['title_en']}", "", f"- Voices: AR {d['voices']['ar']} (full tashkeel Fusha) / EN {d['voices']['en']}",
     f"- Voice status: {json.dumps(d['voice_status'], ensure_ascii=False)}", f"- Delivery: {d['delivery']}", "- Duration: " + " / ".join(f"{l.upper()} {t['langs'][l]['n_frames']/30/60:.2f} min" for l in _av) + " (1920x1080, 30 fps)", ""]
for s in d["segments"]:
    L += [f"### [AR {_ts(st_ar.get(s['id']))} / EN {_ts(st_en.get(s['id']))}] {s['id']} | chapter {s['chapter']} | {s['scene']} | clip {s['clip']} | card {s['card']['type']}", "", "AR (TTS, full tashkeel): " + s["ar_tts"], "", "EN: " + s["en"], ""]
L += ["## Sources"] + ["- " + x for x in d["sources"]]
open(f"{LF}/{ep.lower()}_script.md", "w").write("\n".join(L)); print(len(L))
