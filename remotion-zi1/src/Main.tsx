import React, { useEffect, useState } from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing } from "remotion";

type Word = { text: string; startMs: number; endMs: number };
type Card = { type: string; ar?: string; en?: string; big?: string; big_en?: string; sub_ar?: string; sub_en?: string; values?: number[]; labels?: string[] };
type Section = { sid: number; role: string; camera: string; startMs: number; endMs: number; card: Card; words: Word[] };
export type MainProps = { lang: "ar" | "en"; fps: number; durationInFrames: number; plate: string; xray: string; xrayFrames: number; flashFrames: number[]; cornerRgb?: number[]; brandAr: string; brandEn: string; disclaimer: string; sections: Section[] };

const AMBER = "#F2C46D";
const RADIUS = 14; // rounded corners on every card/overlay (12–16px spec)
const FONT = "CairoLocal";
const hasArabic = (s: string) => /[\u0600-\u06FF]/.test(s);
const f = (ms: number, fps: number) => Math.round((ms / 1000) * fps);

const useFont = () => {
  const [h] = useState(() => delayRender("font"));
  useEffect(() => {
    const ff = new FontFace(FONT, "url(" + staticFile("fonts/Cairo.ttf") + ")", { weight: "200 1000" });
    ff.load().then((l) => { (document.fonts as any).add(l); return document.fonts.ready; }).then(() => continueRender(h)).catch(() => continueRender(h));
  }, [h]);
};

const camFor = (s: Section, i: number) => {
  const base = Math.min(1.06 + 0.028 * i, 1.24);
  const pans: Record<string, [number, number]> = { punch_in: [0, -10], drift_left: [34, -6], push_in: [0, -18], slow_push_hero: [-12, -24], drift_right: [-34, -14], push_in_tight: [6, -30], pull_back_reveal: [0, 0] };
  const p = pans[s.camera] || [0, -10];
  return { scale: s.camera === "pull_back_reveal" ? 1.08 : base, x: p[0], y: p[1] };
};

const Camera: React.FC<{ secs: Section[]; children: React.ReactNode }> = ({ secs, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const kf = secs.map((s, i) => ({ fr: f(s.startMs, fps), ...camFor(s, i) }));
  const endFr = f(secs[secs.length - 1].endMs, fps);
  kf.push({ fr: endFr, scale: kf[kf.length - 1].scale + 0.04, x: kf[kf.length - 1].x, y: kf[kf.length - 1].y });
  let scale = kf[0].scale, x = 0, y = 0;
  for (let i = 0; i < kf.length - 1; i++) {
    const a = kf[i], b = kf[i + 1];
    if (frame >= a.fr && frame <= b.fr) {
      const t = interpolate(frame, [a.fr, b.fr], [0, 1], { easing: Easing.inOut(Easing.cubic) });
      scale = a.scale + (b.scale - a.scale) * t; x = a.x + (b.x - a.x) * t; y = a.y + (b.y - a.y) * t;
    }
  }
  // peak opening: strongest framing (tight punch-in) easing out over the 3s hook
  const hookEnd = f(secs[0].endMs, fps);
  if (frame < hookEnd) scale = interpolate(frame, [0, hookEnd], [1.26, kf[1] ? kf[1].scale : 1.1], { easing: Easing.out(Easing.cubic) });
  // boundary punch + micro-rotation (seamless section transition)
  let punch = 0, rot = 0, blur = 0;
  for (const s of secs.slice(1)) {
    const d = frame - f(s.startMs, fps);
    if (d >= -4 && d < 14) { const k = d < 0 ? (d + 4) / 4 : Math.exp(-d / 4); punch += 0.035 * k; rot += 0.35 * k * (s.sid % 2 ? 1 : -1); blur += d >= -2 && d <= 2 ? 2.2 * (1 - Math.abs(d) / 3) : 0; }
  }
  const shake = frame < hookEnd ? Math.sin(frame * 1.7) * 3 + Math.sin(frame * 2.9) * 2 : Math.sin(frame / 40) * 2;
  return (
    <AbsoluteFill style={{ transform: "translate(" + (x + shake) + "px," + y + "px) scale(" + (scale + punch) + ") rotate(" + rot + "deg)", transformOrigin: "50% 42%", filter: blur > 0 ? "blur(" + blur.toFixed(2) + "px)" : undefined }}>
      {children}
    </AbsoluteFill>
  );
};

const Plates: React.FC<{ plate: string; xray: string; xrayFrames: number }> = ({ plate, xray, xrayFrames }) => {
  const frame = useCurrentFrame();
  // X-ray ONLY inside the subject mask (baked into the xray plate), ONLY frames 0..xrayFrames-1, ONLY even frames.
  const xrayOn = frame < xrayFrames && frame % 2 === 0;
  return (
    <AbsoluteFill>
      <OffthreadVideo src={staticFile(plate)} muted style={{ width: "100%", height: "100%" }} />
      <Sequence from={0} durationInFrames={xrayFrames} layout="none">
        <AbsoluteFill style={{ opacity: xrayOn ? 1 : 0 }}>
          <OffthreadVideo src={staticFile(xray)} muted style={{ width: "100%", height: "100%" }} />
        </AbsoluteFill>
      </Sequence>
    </AbsoluteFill>
  );
};

const Corners: React.FC<{ rgb: number[] }> = ({ rgb }) => {
  const frame = useCurrentFrame();
  const c = "rgba(" + rgb.join(",") + ",";
  const pulse = 0.85 + 0.15 * Math.sin(frame / 22);
  const g = (pos: string) => "radial-gradient(circle at " + pos + ", " + c + (0.30 * pulse).toFixed(3) + ") 0%, " + c + "0.12) 14%, " + c + "0) 30%)";
  return <AbsoluteFill style={{ background: [g("0% 0%"), g("100% 0%"), g("0% 100%"), g("100% 100%")].join(","), mixBlendMode: "screen" }} />;
};

const Flashes: React.FC<{ frames: number[] }> = ({ frames }) => {
  const frame = useCurrentFrame();
  let o = 0;
  for (const fl of frames) { const d = frame - fl; if (d >= 0 && d < 4) o = Math.max(o, [0.92, 0.55, 0.22, 0.06][d]); }
  if (o <= 0) return null;
  return <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 40%, #fffaf0 0%, #ffe7b8 60%, #f5c98a 100%)", opacity: o, mixBlendMode: "screen" }} />;
};

const LightLeaks: React.FC<{ secs: Section[] }> = ({ secs }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  return <>{secs.slice(1).map((s) => {
    const d = frame - f(s.startMs, fps) + 6;
    if (d < 0 || d > 16) return null;
    const x = interpolate(d, [0, 16], [-40, 140]);
    const o = interpolate(d, [0, 5, 16], [0, 0.38, 0]);
    return <AbsoluteFill key={s.sid} style={{ background: "radial-gradient(ellipse 35% 80% at " + x + "% 45%, rgba(255,190,110,0.9), rgba(255,140,60,0) 70%)", opacity: o, mixBlendMode: "screen" }} />;
  })}</>;
};

const Grade: React.FC = () => {
  const frame = useCurrentFrame();
  return (<>
    <AbsoluteFill style={{ background: "radial-gradient(ellipse 75% 70% at 50% 45%, rgba(0,0,0,0) 55%, rgba(8,5,2,0.55) 100%)" }} />
    <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(255,170,80,0.05), rgba(10,30,50,0.08))", mixBlendMode: "soft-light" }} />
    <AbsoluteFill style={{ opacity: 0.07, mixBlendMode: "overlay" }}>
      <svg width="1920" height="1080"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={frame % 12} /></filter><rect width="100%" height="100%" filter="url(#g)" /></svg>
    </AbsoluteFill>
  </>);
};

const fixArrows = (s: string, lang: string) => (lang === "ar" && hasArabic(s) ? s.replace(/→/g, "←") : s);
const Txt: React.FC<{ s: string; lang: string; style?: React.CSSProperties }> = ({ s, lang, style }) => {
  const t = fixArrows(s, lang);
  return <div dir={hasArabic(t) ? "rtl" : "ltr"} style={{ unicodeBidi: "isolate", textAlign: lang === "ar" ? "right" : "left", ...style }}>{t}</div>;
};

const cardShell: React.CSSProperties = { borderRadius: RADIUS, background: "linear-gradient(160deg, rgba(24,26,38,0.86), rgba(10,11,18,0.80))", border: "1.5px solid rgba(242,196,109,0.55)", boxShadow: "0 18px 50px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.08)", padding: "28px 34px", color: "#fff", fontFamily: FONT, overflow: "hidden" };

const SideCard: React.FC<{ s: Section; lang: "ar" | "en"; idx: number }> = ({ s, lang, idx }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const c = s.card; if (c.type === "headline") return null;
  const st = f(s.startMs, fps) + (s.words[0] ? f(s.words[0].startMs - s.startMs, fps) : 0) + 2;
  const en = f(s.endMs, fps);
  const local = frame - st;
  if (local < -1 || frame > en) return null;
  const sp = spring({ frame: local, fps, config: { damping: 14, stiffness: 140 } });
  const out = interpolate(frame, [en - 8, en], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const side = lang === "ar" ? { right: 64 } : { left: 64 };
  const dirX = lang === "ar" ? 1 : -1;
  const par = Math.sin((frame + idx * 20) / 45) * 6; // parallax float
  const label = (a: string, e: string) => (lang === "ar" ? a : e);
  const body = (lang === "ar" ? c.ar : c.en) || "";
  const big = (lang === "en" && c.big_en) ? c.big_en : (c.big || "");
  const badge: Record<string, [string, string]> = { term: ["معلومة سريعة", "QUICK FACT"], stat: ["بالأرقام", "BY THE NUMBERS"], bars: ["بالأرقام", "BY THE NUMBERS"], takeaway: ["الخلاصة الكبرى", "THE BIG TAKEAWAY"], gift: ["هديتك لأنك بقيت للنهاية", "YOUR BONUS FOR STAYING"] };
  const b = badge[c.type] || ["", ""];
  const roleBadge = s.role === "tier1" ? ["معلومة سريعة", "QUICK FACT"] : b;
  const accent = c.type === "gift" ? "#7FE0C8" : AMBER;
  let inner: React.ReactNode = null;
  if (c.type === "term") inner = (<>
    <Txt lang={lang} s={label((c.ar || ""), (c.en || ""))} style={{ fontSize: 64, fontWeight: 900, color: AMBER, lineHeight: 1.25 }} />
    <Txt lang={lang} s={(lang === "ar" ? c.sub_ar : c.sub_en) || ""} style={{ fontSize: 34, fontWeight: 600, opacity: 0.92, marginTop: 8, lineHeight: 1.45 }} />
  </>);
  if (c.type === "stat" || c.type === "gift") {
    const pop = spring({ frame: local - 6, fps, config: { damping: 9, stiffness: 180 } });
    inner = (<>
      <div style={{ transform: "scale(" + (0.6 + 0.4 * pop) + ")", transformOrigin: lang === "ar" ? "right center" : "left center" }}>
        <Txt lang={lang} s={big} style={{ fontSize: big.length > 14 ? 50 : 76, fontWeight: 900, color: accent, lineHeight: 1.2, textShadow: "0 0 24px rgba(242,196,109,0.35)" }} />
      </div>
      <Txt lang={lang} s={body} style={{ fontSize: 34, fontWeight: 600, marginTop: 10, lineHeight: 1.45 }} />
    </>);
  }
  if (c.type === "takeaway") inner = <Txt lang={lang} s={body} style={{ fontSize: 54, fontWeight: 900, color: AMBER, lineHeight: 1.35 }} />;
  if (c.type === "bars") {
    const vals = c.values || []; const mx = Math.max(...vals);
    const dur = Math.max(20, en - st - 10);
    inner = (<>
      <Txt lang={lang} s={body} style={{ fontSize: 30, fontWeight: 700, marginBottom: 16, lineHeight: 1.4 }} />
      <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", alignItems: "flex-end", gap: 18, height: 260 }}>
        {vals.map((v, i) => {
          const g = interpolate(local, [6 + i * 7, 20 + i * 7], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
          const lb = (c.labels || [])[i] || ""; const lbs = lb.includes("|") ? lb.split("|")[lang === "ar" ? 0 : 1] : lb;
          return (<div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: "100%" }}>
            <div style={{ fontSize: 28, fontWeight: 800, color: AMBER, opacity: g }}>{Math.round(v * g).toLocaleString("en-US")}</div>
            <div style={{ width: "100%", height: (v / mx) * 190 * g, borderRadius: 12, background: i === vals.length - 1 ? "linear-gradient(180deg,#F2C46D,#B9772E)" : "linear-gradient(180deg,rgba(255,255,255,0.75),rgba(255,255,255,0.35))" }} />
            <div dir={hasArabic(lbs) ? "rtl" : "ltr"} style={{ fontSize: 24, fontWeight: 600, marginTop: 8, opacity: 0.9 }}>{lbs}</div>
          </div>);
        })}
      </div>
    </>);
  }
  return (
    <div style={{ position: "absolute", top: 210 + par, width: 500, ...side, opacity: Math.min(1, sp) * out, transform: "translateX(" + (1 - sp) * 80 * dirX + "px) scale(" + (0.92 + 0.08 * sp) + ")" }}>
      <div style={cardShell}>
        <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "inline-block", fontSize: 24, fontWeight: 800, letterSpacing: lang === "en" ? 2 : 0, color: "#111", background: accent, borderRadius: RADIUS, padding: "4px 16px", marginBottom: 16 }}>{lang === "ar" ? roleBadge[0] : roleBadge[1]}</div>
        {inner}
      </div>
    </div>
  );
};

const Headline: React.FC<{ s: Section; lang: "ar" | "en" }> = ({ s, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const text = fixArrows((lang === "ar" ? s.card.ar : s.card.en) || "", lang);
  const words = text.split(" ");
  const sw = s.words; const end = f(s.endMs, fps);
  if (frame > end) return null;
  const out = interpolate(frame, [end - 6, end], [1, 0], { extrapolateLeft: "clamp" });
  return (
    <div style={{ position: "absolute", bottom: 90, width: "100%", display: "flex", justifyContent: "center", opacity: out }}>
    <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", gap: 22, padding: "6px 40px 14px", borderRadius: RADIUS, background: "rgba(8,9,14,0.55)", border: "1.5px solid rgba(242,196,109,0.45)", fontFamily: FONT }}>
      {words.map((w, i) => {
        const wi = sw.length ? sw[Math.min(sw.length - 1, Math.floor((i * sw.length) / words.length))] : { startMs: 100 };
        const st = Math.max(0, f(wi.startMs, fps) - 2);
        const sp = spring({ frame: frame - st, fps, config: { damping: 8, stiffness: 220 } });
        if (frame < st) return null; // words appear one by one; pill grows with them (no empty box)
        return <span key={i} style={{ display: "inline-block", fontSize: 108, fontWeight: 900, color: i === words.length - 1 ? AMBER : "#fff", transform: "scale(" + (frame < st ? 0 : 0.4 + 0.6 * sp) + ") translateY(" + (1 - sp) * 30 + "px)", textShadow: "0 6px 30px rgba(0,0,0,0.75), 0 0 2px rgba(0,0,0,0.9)" }}>{w}</span>;
      })}
    </div>
    </div>
  );
};

const Captions: React.FC<{ secs: Section[]; lang: "ar" | "en" }> = ({ secs, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const ms = (frame / fps) * 1000;
  const per = lang === "ar" ? 4 : 5;
  for (const s of secs) {
    if (s.role === "hook") continue; // hook line is shown as the big kinetic headline
    const chunks: Word[][] = [];
    for (let i = 0; i < s.words.length; i += per) chunks.push(s.words.slice(i, i + per));
    for (let c = 0; c < chunks.length; c++) {
      const st = chunks[c][0].startMs - 60;
      const en = c + 1 < chunks.length ? chunks[c + 1][0].startMs - 60 : Math.min(s.endMs - 40, chunks[c][chunks[c].length - 1].endMs + 450);
      if (ms >= st && ms < en) {
        const local = frame - f(st, fps);
        const sp = spring({ frame: local, fps, config: { damping: 15, stiffness: 200 } });
        return (
          <div style={{ position: "absolute", bottom: 86, width: "100%", display: "flex", justifyContent: "center" }}>
            <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", gap: 16, padding: "10px 30px", borderRadius: RADIUS, background: "rgba(8,9,14,0.62)", border: "1px solid rgba(242,196,109,0.25)", fontFamily: FONT, transform: "translateY(" + (1 - sp) * 24 + "px)", opacity: sp }}>
              {chunks[c].map((w, i) => {
                const active = ms >= w.startMs - 30 && ms < w.endMs + 60;
                const done = ms >= w.endMs + 60;
                return <span key={i} style={{ fontSize: 60, fontWeight: 800, lineHeight: 1.5, color: active ? AMBER : "#fff", opacity: active || done ? 1 : 0.55, transform: active ? "scale(1.08)" : "scale(1)", display: "inline-block", textShadow: "0 3px 12px rgba(0,0,0,0.7)" }}>{w.text}</span>;
              })}
            </div>
          </div>
        );
      }
    }
  }
  return null;
};

const LowerThird: React.FC<{ secs: Section[]; text: string; lang: string }> = ({ secs, text, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const s = secs[1]; if (!s) return null;
  const st = f(s.startMs, fps); const en = st + 105;
  if (frame < st || frame > en) return null;
  const sp = spring({ frame: frame - st, fps, config: { damping: 16 } });
  const out = interpolate(frame, [en - 10, en], [1, 0], { extrapolateLeft: "clamp" });
  const side = lang === "ar" ? { left: 64 } : { right: 64 };
  return (
    <div style={{ position: "absolute", top: 64, ...side, opacity: out, transform: "translateY(" + (1 - sp) * -40 + "px)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 14, borderRadius: RADIUS, background: "rgba(10,11,18,0.78)", border: "1.5px solid rgba(242,196,109,0.6)", padding: "10px 24px", fontFamily: FONT, color: "#fff", fontSize: 32, fontWeight: 800 }}>
        <div style={{ width: 10, height: 34, borderRadius: 6, background: AMBER, transform: "scaleY(" + sp + ")" }} />
        <span dir={lang === "ar" ? "rtl" : "ltr"}>{text}</span>
      </div>
    </div>
  );
};

const Progress: React.FC = () => {
  const frame = useCurrentFrame(); const { durationInFrames } = useVideoConfig();
  return <div style={{ position: "absolute", top: 18, left: 40, right: 40, height: 6, borderRadius: 6, background: "rgba(255,255,255,0.15)" }}><div style={{ width: (frame / (durationInFrames - 1)) * 100 + "%", height: "100%", borderRadius: 6, background: AMBER }} /></div>;
};

const Disclaimer: React.FC<{ secs: Section[]; text: string; lang: string }> = ({ secs, text, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const last = secs[secs.length - 1]; const st = f(last.startMs, fps);
  if (frame < st) return null;
  const o = interpolate(frame, [st, st + 12], [0, 1], { extrapolateRight: "clamp" });
  const side = lang === "ar" ? { left: 64 } : { right: 64 };
  return <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ position: "absolute", top: 64, ...side, opacity: o * 0.92, fontFamily: FONT, fontSize: 24, fontWeight: 600, color: "#fff", background: "rgba(8,9,14,0.6)", borderRadius: RADIUS, padding: "6px 16px" }}>{text}</div>;
};

export const Main: React.FC<MainProps> = (p) => {
  useFont();
  const secs = p.sections;
  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <Camera secs={secs}><Plates plate={p.plate} xray={p.xray} xrayFrames={p.xrayFrames} /></Camera>
      <Grade />
      <Corners rgb={p.cornerRgb || [255, 40, 50]} />
      <LightLeaks secs={secs} />
      <Flashes frames={p.flashFrames} />
      <Headline s={secs[0]} lang={p.lang} />
      {secs.map((s, i) => <SideCard key={s.sid} s={s} lang={p.lang} idx={i} />)}
      <LowerThird secs={secs} text={p.lang === "ar" ? p.brandAr : p.brandEn} lang={p.lang} />
      <Captions secs={secs} lang={p.lang} />
      <Disclaimer secs={secs} text={p.disclaimer} lang={p.lang} />
      <Progress />
    </AbsoluteFill>
  );
};
