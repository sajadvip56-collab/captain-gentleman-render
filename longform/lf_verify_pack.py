#!/usr/bin/env python3
"""Private-copy verification pack for a long-form episode: desktop (16:9 player) + mobile (portrait app) framing mockups
for AR and EN, each with X-ray proof frames (f30 X-ray ON, f31 OFF, f106 after 3 s) and scene samples.
Usage: lf_verify_pack.py EP01  -> /workspace/captain-gentleman-final/qa/EP01/verify/<ep>_verify_{desktop,mobile}_{ar,en}.png"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
FINAL = "/workspace/captain-gentleman-final"; LF = "/workspace/captain-gentleman-longform"
ep = sys.argv[1]; qa = os.path.join(FINAL, "qa", ep); out = os.path.join(qa, "verify"); os.makedirs(out, exist_ok=True)
meta = json.load(open(os.path.join(FINAL, f"{ep}_longform_metadata.json"))); tl = json.load(open(os.path.join(LF, "work", ep, "timeline.json")))
FONT = "/workspace/captain-gentleman-remotion/public/fonts/Cairo.ttf"
def font(sz, w=700):
    f = ImageFont.truetype(FONT, sz)
    try: f.set_variation_by_axes([0, w])
    except Exception:
        try: f.set_variation_by_axes([w])
        except Exception: pass
    return f
def grab(video, sec, path):
    if not os.path.exists(path):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{sec:.3f}", "-i", video, "-vframes", "1", path], check=True)
    return Image.open(path).convert("RGB")
def exact(video, n, path):
    if not os.path.exists(path):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"select=eq(n\\,{n})", "-vframes", "1", path], check=True)
    return Image.open(path).convert("RGB")
def rr(im, r=14):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], r, fill=255); o = Image.new("RGBA", im.size); o.paste(im, (0, 0), m); return o
def text(d, xy, s, f, fill, rtl, anchor_right=None):
    kw = {"direction": "rtl", "language": "ar"} if rtl else {}
    if anchor_right is not None:
        w = d.textlength(s, font=f, **kw); xy = (anchor_right - w, xy[1])
    d.text(xy, s, font=f, fill=fill, **kw)
# EN-only support (EP03 Chatterbox): only languages present in the timeline
# AND with a rendered file on disk get a verification pack.
_langs = [l for l in ("ar", "en") if l in tl["langs"] and os.path.exists(os.path.join(FINAL, f"{ep}_longform_{l.upper()}.mp4"))]
mid = {l: {s["id"]: (s["startMs"] + s["endMs"]) / 2000 for s in tl["langs"][l]["segs"]} for l in _langs}
res = {}
for lang in _langs:
    v = os.path.join(FINAL, f"{ep}_longform_{lang.upper()}.mp4"); rtl = lang == "ar"; tmp = os.path.join(out, "_frames"); os.makedirs(tmp, exist_ok=True)
    fx = [exact(v, n, os.path.join(tmp, f"{lang}_n{n}.png")) for n in (30, 31, 106)]
    scenes = [grab(v, mid[lang][k], os.path.join(tmp, f"{lang}_{k}.png")) for k in ("c1c", "c2a", "c4b", "gift2")]
    title = meta["title_ar" if rtl else "title_en"]; ch = "TREND CUT · كابتن جنتلمان" if rtl else "TREND CUT · Captain Gentleman"
    badge = "غير مدرج — نسخة تحقق خاصة" if rtl else "UNLISTED — private verification copy"
    dur = meta["duration_s_en"] if lang == "en" else meta["duration_s"]; dtxt = f"{int(dur // 60)}:{int(dur % 60):02d}"
    # ---- desktop ----
    W, H = 1920, 1080; c = Image.new("RGB", (W, H), (15, 15, 15)); d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 56], fill=(33, 33, 33)); d.text((24, 10), "YouTube  (desktop · 16:9 player)", font=font(26, 800), fill=(255, 255, 255))
    p = scenes[0].resize((1248, 702)); c.paste(rr(p), (40, 80), rr(p))
    d.rectangle([40, 772, 1288, 778], fill=(80, 80, 80)); d.rectangle([40, 772, 40 + int(1248 * mid[lang]["c1c"] / dur), 778], fill=(255, 0, 0)); d.text((52, 740), f"{int(mid[lang]['c1c'] // 60)}:{int(mid[lang]['c1c'] % 60):02d} / {dtxt}", font=font(22), fill=(255, 255, 255))
    text(d, (40, 795), title[:70], font(34, 800), (255, 255, 255), rtl, anchor_right=1288 if rtl else None)
    text(d, (40, 855), ch, font(26, 700), (200, 200, 200), rtl, anchor_right=1288 if rtl else None)
    d.rounded_rectangle([40, 905, 560, 950], 14, fill=(60, 45, 10)); text(d, (56, 909), badge, font(24, 800), (242, 196, 109), rtl)
    d.text((1320, 80), "X-ray proof (masked, 0–3 s only)", font=font(24, 800), fill=(242, 196, 109))
    for i, (im, lab) in enumerate(zip(fx, ["f30  X-ray ON", "f31  normal", "f106  after 3 s"])):
        t = im.resize((560, 315)); c.paste(rr(t), (1320, 118 + i * 345), rr(t)); d.text((1330, 118 + i * 345 + 278), lab, font=font(22, 800), fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    for i, im in enumerate(scenes[1:]):
        t = im.resize((400, 225)); c.paste(rr(t), (40 + i * 424, 965 - 0), rr(t).crop((0, 0, 400, 100))) if False else None
    pd = os.path.join(out, f"{ep.lower()}_verify_desktop_{lang}.png"); c.save(pd)
    # ---- mobile ----
    W, H = 1080, 2340; c = Image.new("RGB", (W, H), (15, 15, 15)); d = ImageDraw.Draw(c)
    d.rectangle([0, 0, W, 90], fill=(33, 33, 33)); d.text((30, 22), "YouTube app (mobile · portrait)", font=font(34, 800), fill=(255, 255, 255))
    p = scenes[2].resize((1080, 608)); c.paste(p, (0, 90))
    d.rectangle([0, 698, 1080, 706], fill=(80, 80, 80)); d.rectangle([0, 698, int(1080 * mid[lang]["c4b"] / dur), 706], fill=(255, 0, 0))
    f_t = font(42, 800); words = title.split(); lines, cur = [], ""
    for w_ in words:
        kw = {"direction": "rtl", "language": "ar"} if rtl else {}
        if d.textlength((cur + " " + w_).strip(), font=f_t, **kw) > 1000: lines.append(cur); cur = w_
        else: cur = (cur + " " + w_).strip()
    lines.append(cur)
    for i, ln in enumerate(lines[:3]): text(d, (40, 730 + i * 64), ln, f_t, (255, 255, 255), rtl, anchor_right=1040 if rtl else None)
    y = 730 + 64 * min(3, len(lines)) + 16
    text(d, (40, y), ch + "  ·  " + dtxt, font(32, 700), (200, 200, 200), rtl, anchor_right=1040 if rtl else None)
    d.rounded_rectangle([40, y + 60, 1040, y + 120], 14, fill=(60, 45, 10)); text(d, (60, y + 68), badge, font(32, 800), (242, 196, 109), rtl, anchor_right=1020 if rtl else None)
    y += 160; d.text((40, y), "X-ray proof: f30 ON · f31 OFF · f106 after 3 s", font=font(30, 800), fill=(242, 196, 109)); y += 56
    for i, im in enumerate(fx):
        t = im.resize((320, 180)); c.paste(rr(t), (40 + i * 340, y), rr(t))
    y += 210; d.text((40, y), "Scene variety samples", font=font(30, 800), fill=(242, 196, 109)); y += 56
    for i, im in enumerate([scenes[0], scenes[1], scenes[3]]):
        t = im.resize((1000, 562)) if i == 0 else im.resize((490, 276))
        if i == 0: c.paste(rr(t), (40, y), rr(t))
        else: c.paste(rr(t), (40 + (i - 1) * 510, y + 582), rr(t))
    pm = os.path.join(out, f"{ep.lower()}_verify_mobile_{lang}.png"); c.save(pm)
    res[lang] = {"desktop": pd, "mobile": pm}
print(json.dumps(res, indent=1))
