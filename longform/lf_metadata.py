#!/usr/bin/env python3
"""YouTube metadata (AR + EN) for a long-form episode from its script + timeline: titles, descriptions with chapter
timestamps, AI-disclosure line, disclaimer, Quantum Gentleman links, hashtags, tags, pinned comments. Usage: lf_metadata.py EP01"""
import json, os, sys
LF = "/workspace/captain-gentleman-longform"; FINAL = "/workspace/captain-gentleman-final"
ep = sys.argv[1]; doc = json.load(open(os.path.join(LF, ep.lower() + "_script.json"))); tl = json.load(open(os.path.join(LF, "work", ep, "timeline.json")))
# Per-language timelines (lf_produce.py fix 2026-12-13): chapter timestamps
# must come from each language's own timeline — the old shared tl["segs"]
# put English chapters at Arabic timings.
# EN-only support (EP03 Chatterbox): a missing language falls back to the
# rendered language's timeline for its chapter timestamps (the rendered
# language's metadata stays exact); durations fall back the same way.
_avail = [l for l in ("ar", "en") if l in tl["langs"]]
if not _avail: raise SystemExit("timeline.json has no languages")
_fb = _avail[0]
segs_ar = tl["langs"].get("ar", {}).get("segs") or tl["langs"][_fb]["segs"]
segs_en = tl["langs"].get("en", {}).get("segs") or tl["langs"][_fb]["segs"]
dur_ar = tl["langs"].get("ar", {}).get("n_frames", tl["langs"][_fb]["n_frames"]) / 30
dur_en = tl["langs"].get("en", {}).get("n_frames", tl["langs"][_fb]["n_frames"]) / 30
_v = json.dumps(doc.get("voices", {})).lower()
TTS_NAME = "Google Gemini TTS" if "gemini" in _v else ("Chatterbox Multilingual V3" if "chatterbox" in _v else "Microsoft Edge Neural TTS")
def ts(ms):
    s = int(ms // 1000); return f"{s // 60}:{s % 60:02d}" if s < 3600 else f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"
def first(segs, pred): return next(s for s in segs if pred(s))
chap_ar = [("0:00", doc.get("meta_intro_ar", "المقدمة: 100 دولار أصبحت 55"))]; chap_en = [("0:00", doc.get("meta_intro_en", "Intro: $100 became $55"))]
chap_ar.append((ts(first(segs_ar, lambda s: s["id"] == "intro")["startMs"]), "خريطة الحلقة")); chap_en.append((ts(first(segs_en, lambda s: s["id"] == "intro")["startMs"]), "Episode map"))
for n, a, e in doc["chapters"]:
    st = first(segs_ar, lambda s: s["chapter"] == n)["startMs"]; chap_ar.append((ts(st), f"الفصل {n}: {a}")); chap_en.append((ts(first(segs_en, lambda s: s["chapter"] == n)["startMs"]), f"Chapter {n}: {e}"))
for key, a, e in (("take", "الخلاصة الكبرى", "The big takeaway"), ("gift1", doc.get("meta_gift_ar", "هديتك: 3 أدوات عملية (قاعدة 72، الراتب الحقيقي، جدول التآكل)"), doc.get("meta_gift_en", "Bonus toolkit: Rule of 72, real-wage check, erosion table"))):
    st = first(segs_ar, lambda s: s["id"] == key)["startMs"]; chap_ar.append((ts(st), a)); chap_en.append((ts(first(segs_en, lambda s: s["id"] == key)["startMs"]), e))
tags_h = doc.get("hashtags", ["#اقتصاد", "#التضخم", "#كابتن_جنتلمان", "#Inflation", "#Economy", "#CaptainGentleman"])
links = ["قناة Quantum Gentleman: https://www.youtube.com/@quantumgentleman", "كل الحلقات: https://www.youtube.com/@quantumgentleman/videos"]
links_en = ["Quantum Gentleman channel: https://www.youtube.com/@quantumgentleman", "All episodes: https://www.youtube.com/@quantumgentleman/videos"]
mins_ar = int(round(dur_ar / 60)); mins_en = int(round(dur_en / 60))
desc_ar = "\n".join([doc["hook_line_ar"], doc["promise_ar"].format(mins=mins_ar), "", "الفصول:"] + [f"{t} {x}" for t, x in chap_ar] + ["", "المصادر:"] + ["• " + s for s in doc["sources"]] + ["", *links, "",
    "إخلاء مسؤولية: هذا المحتوى تحليل اقتصادي تعليمي ولا يُعد نصيحة مالية أو استثمارية.",
    f"إفصاح الشفافية: يحتوي هذا الفيديو على مشاهد وصوت مولّدين بالذكاء الاصطناعي (شخصية كابتن جنتلمان وتعليق صوتي بتقنية {TTS_NAME}) لأغراض تعليمية وتوضيحية.",
    "الموسيقى والمؤثرات: أصلية مولّدة محلياً بالكود ومُتاحة CC0.", "", " ".join(tags_h)])
desc_en = "\n".join([doc["hook_line_en"], doc["promise_en"].format(mins=mins_en), "", "Chapters:"] + [f"{t} {x}" for t, x in chap_en] + ["", "Sources:"] + ["• " + s for s in doc["sources"]] + ["", *links_en, "",
    "Disclaimer: Educational economic analysis only. Not financial or investment advice.",
    f"Disclosure: This video contains altered or synthetic (AI-generated) visuals and voice (the Captain Gentleman character and {TTS_NAME} narration) for educational purposes.",
    "Music & SFX: original, generated locally in code, released CC0.", "", " ".join(tags_h)])
meta = {"id": ep, "title_ar": doc["yt_title_ar"], "title_en": doc["yt_title_en"], "description_ar": desc_ar, "description_en": desc_en, "chapters_ar": chap_ar, "chapters_en": chap_en,
        "hashtags": tags_h, "tags": doc["tags"], "pinned_comment_ar": doc["pinned_ar"], "pinned_comment_en": doc["pinned_en"], "categoryId": "27", "containsSyntheticMedia": True,
        "status_for_api": {"privacyStatus": "unlisted", "containsSyntheticMedia": True, "selfDeclaredMadeForKids": False}, "duration_s": round(dur_ar, 2), "duration_s_en": round(dur_en, 2)}
json.dump(meta, open(os.path.join(FINAL, f"{ep}_longform_metadata.json"), "w"), ensure_ascii=False, indent=1)
for k, v in (("description_AR", desc_ar), ("description_EN", desc_en), ("pinned_comment_AR", doc["pinned_ar"]), ("pinned_comment_EN", doc["pinned_en"])):
    open(os.path.join(FINAL, f"{ep}_longform_{k}.txt"), "w").write(v)
print(json.dumps({"title_ar": meta["title_ar"], "title_en": meta["title_en"], "chapters": len(chap_ar), "desc_ar_len": len(desc_ar), "desc_en_len": len(desc_en)}, ensure_ascii=False))
