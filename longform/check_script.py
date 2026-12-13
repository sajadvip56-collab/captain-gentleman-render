#!/usr/bin/env python3
"""Checks a long-form script before TTS/render. Usage: python3 longform/check_script.py EP02   (exit 1 on any problem)
- same 50-segment skeleton as EP01 (ids, chapters) and every card valid for its scene (full = chart cards, char = side cards)
- card fields the LongForm composition reads; QA-shot segments keep the card types lf_produce.py screenshots
- ar_tts: explicit case vowel on every ة (never sukun), every Arabic word diacritized, brand كَابْتِن جِنتِل مَان
- ar (captions) and ar_tts (voice) contain exactly the same words
- estimated length from word count, calibrated on EP01 (15.28 min)"""
import json, os, re, sys
LF = os.path.dirname(os.path.abspath(__file__))
ep = sys.argv[1]; doc = json.load(open(os.path.join(LF, ep.lower() + "_script.json"))); ref = json.load(open(os.path.join(LF, "ep01_script.json")))
P = []
FULL = {"line", "bars", "split", "table", "timeline", "formula", "agenda"}
REQ = {"headline": ["ar", "en"], "stat": ["big", "ar", "en"], "gift": ["big", "ar", "en"], "chapter": ["n", "ar", "en"], "term": ["ar", "en", "sub_ar", "sub_en"],
       "takeaway": ["ar", "en"], "line": ["title_ar", "title_en", "labels", "values", "source"], "bars": ["title_ar", "title_en", "labels", "values", "source"],
       "split": ["title_ar", "title_en", "left", "right"], "table": ["title_ar", "title_en", "headers", "rows"], "timeline": ["title_ar", "title_en", "events"],
       "formula": ["title_ar", "title_en", "formula", "ar", "en"], "agenda": ["title_ar", "title_en", "items"]}
for k in ref:
    if k not in doc: P.append(f"missing top-level key {k}")
if len(doc["segments"]) != len(ref["segments"]): P.append(f"{len(doc['segments'])} segments, EP01 has {len(ref['segments'])}")
for s, r in zip(doc["segments"], ref["segments"]):
    if (s["id"], s["chapter"]) != (r["id"], r["chapter"]): P.append(f"sid {s['sid']}: {s['id']}/{s['chapter']} expected {r['id']}/{r['chapter']}")
    c = s["card"]; t = c.get("type")
    if t not in REQ: P.append(f"{s['id']}: unknown card type {t}"); continue
    if (s["scene"] == "full") != (t in FULL): P.append(f"{s['id']}: card {t} not valid for scene {s['scene']}")
    P += [f"{s['id']}: card {t} missing {f}" for f in REQ[t] if f not in c]
    if t in ("line", "bars") and (len(c["labels"]) != len(c["values"]) or not all(isinstance(v, (int, float)) for v in c["values"])): P.append(f"{s['id']}: labels/values")
    if t == "table" and any(len(row) != len(c["headers"]) for row in c["rows"]): P.append(f"{s['id']}: table row width")
    if t == "chapter" and c["n"] != s["chapter"]: P.append(f"{s['id']}: chapter number")
ids = {s["id"]: s["card"]["type"] for s in doc["segments"]}
for sid, t in {"intro": "agenda", "c1c": "line", "c2c": "timeline", "c3e": "bars", "c4b": "split", "c6e": "table", "c7a": "chapter", "gift2": "formula", "gift3": "table"}.items():
    if ids.get(sid) != t: P.append(f"QA shot {sid} should be a {t} card")
DIAC = set("ًٌٍَُِّْٰ"); HAR = "ًٌٍَُِ"
strip = lambda t: "".join(ch for ch in t if ch not in DIAC)
words = lambda t: re.sub(r"[^\w\s]", " ", strip(t).replace("ٱ", "ا").replace("ـ", "")).split()
for s in doc["segments"]:
    tts = s["ar_tts"]
    for m in re.finditer("ة", tts):
        n = tts[m.end():m.end() + 2]
        if not (n[:1] in HAR or (n[:1] == "ّ" and n[1:2] in HAR)): P.append(f"{s['id']}: ة without case vowel …{tts[max(0, m.start() - 12):m.end() + 2]}…")
    for w in tts.split():
        core = re.sub(r"[^ء-يً-ْٰ]", "", w)
        if len(strip(core)) >= 2 and not any(ch in DIAC for ch in core): P.append(f"{s['id']}: undiacritized word {w}")
    a, b = words(s["ar"].replace("جنتلمان", "جنتل مان")), words(tts)
    if a != b:
        i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        P.append(f"{s['id']}: ar and ar_tts differ at word {i}: {a[i:i + 1]} vs {b[i:i + 1]}")
    if "جنتل" in s["ar"] and "كَابْتِن جِنتِل مَان" not in tts: P.append(f"{s['id']}: brand must be written كَابْتِن جِنتِل مَان in ar_tts")
# geo cues (flag + map when a country is named): fields present and the trigger word really occurs in that segment's text
for s in doc["segments"]:
    for g in s.get("geo") or []:
        if not g.get("countries") or not all(str(c).isdigit() for c in g["countries"]): P.append(f"{s['id']}: geo needs numeric ISO 3166 country ids (world-atlas), got {g.get('countries')}")
        if g.get("flag") and not re.fullmatch(r"[a-z]{2}(-[a-z]+)?", g["flag"]): P.append(f"{s['id']}: geo flag must be a flag-icons code like 'us'")
        for k in ("label_ar", "label_en"):
            if not g.get(k): P.append(f"{s['id']}: geo missing {k}")
        for lang, key in (("ar", "match_ar"), ("en", "match_en")):
            text = " " + " ".join(words(s[lang])).lower() + " "
            if not any(" " + strip(m).lower() + " " in text or strip(m).lower() in text for m in g.get(key) or []): P.append(f"{s['id']}: geo {key} {g.get(key)} not found in the {lang} text (badge would appear at segment start)")
wc = lambda d, l: sum(len(x[l].split()) for x in d["segments"])
est = 15.28 * wc(doc, "ar") / wc(ref, "ar")
print(f"{ep}: {len(doc['segments'])} segments, AR {wc(doc, 'ar')} words ≈ {est:.1f} min, EN {wc(doc, 'en')} words")
if not 13 <= est <= 16: P.append(f"estimated length {est:.1f} min outside 13-16")
print("ALL CHECKS PASSED" if not P else "PROBLEMS:\n  " + "\n  ".join(P)); sys.exit(1 if P else 0)
