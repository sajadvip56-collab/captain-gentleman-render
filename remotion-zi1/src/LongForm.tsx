import React, { useEffect, useState } from "react";
import { AbsoluteFill, OffthreadVideo, Sequence, Loop, continueRender, delayRender, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing, registerRoot, Composition } from "remotion";
import { Img } from "remotion";
import { feature } from "topojson-client";
import { geoMercator, geoPath, geoArea } from "d3-geo";
import world from "world-atlas/countries-50m.json";

// Captain Gentleman LONG-FORM composition: same ZI1 visual language (14px cards, Cairo RTL type, amber accents,
// grade + grain, red LED corners, light leaks, flash cuts, masked-only X-ray in 0–3 s) + per-segment camera angle
// switching across all 10 front clips + full-screen motion-graphics scenes with picture-in-picture character.
type Word = { text: string; startMs: number; endMs: number };
// geo: flag + map shown when a country/region is named in the narration (Omar's standing rule, 13 Dec 2026)
type Geo = { flag?: string; countries: string[]; label_ar: string; label_en: string; match_ar?: string[]; match_en?: string[]; hold_s?: number };
type Seg = { sid: number; id: string; chapter: number; scene: "char" | "full"; clip: string; camera: string; card: any; startMs: number; endMs: number; words: Word[]; geo?: Geo[] };
export type LFProps = { lang: "ar" | "en"; fps: number; durationInFrames: number; xray: string; xrayFrames: number; flashFrames: number[]; cornerRgb: number[]; loopFrames: number; brandAr: string; brandEn: string; disclaimer: string; chapters: [number, string, string][]; segments: Seg[] };

const AMBER = "#F2C46D", MINT = "#7FE0C8", RADIUS = 14, FONT = "CairoLocal";
const hasArabic = (s: string) => /[\u0600-\u06FF]/.test(s);
const f = (ms: number, fps: number) => Math.round((ms / 1000) * fps);
const pick = (s: string | undefined, lang: string) => { const t = s || ""; return t.includes("|") ? t.split("|")[lang === "ar" ? 0 : 1] : t; };
const fixArrows = (s: string, lang: string) => (lang === "ar" && hasArabic(s) ? s.replace(/→/g, "←") : s);

const useFont = () => {
  const [h] = useState(() => delayRender("font"));
  useEffect(() => {
    const ff = new FontFace(FONT, "url(" + staticFile("fonts/Cairo.ttf") + ")", { weight: "200 1000" });
    ff.load().then((l) => { (document.fonts as any).add(l); return document.fonts.ready; }).then(() => continueRender(h)).catch(() => continueRender(h));
  }, [h]);
};
const Txt: React.FC<{ s: string; lang: string; style?: React.CSSProperties; center?: boolean }> = ({ s, lang, style, center }) => {
  const t = fixArrows(s, lang);
  return <div dir={hasArabic(t) ? "rtl" : "ltr"} style={{ unicodeBidi: "isolate", textAlign: center ? "center" : lang === "ar" ? "right" : "left", ...style }}>{t}</div>;
};
const cardShell: React.CSSProperties = { borderRadius: RADIUS, background: "linear-gradient(160deg, rgba(24,26,38,0.88), rgba(10,11,18,0.82))", border: "1.5px solid rgba(242,196,109,0.55)", boxShadow: "0 18px 50px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.08)", padding: "28px 34px", color: "#fff", fontFamily: FONT, overflow: "hidden" };

// ---------- plates ----------
const Plate: React.FC<{ clip: string; loopFrames: number }> = ({ clip, loopFrames }) => (
  <Loop durationInFrames={loopFrames} layout="none"><OffthreadVideo src={staticFile("lf/" + clip + ".mp4")} muted style={{ position: "absolute", width: "100%", height: "100%" }} /></Loop>
);
const CharCamera: React.FC<{ s: Seg; idx: number; hookEnd: number; children: React.ReactNode }> = ({ s, idx, hookEnd, children }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); // frame is local to segment
  const len = f(s.endMs - s.startMs, fps);
  const pans: Record<string, [number, number]> = { punch_in: [0, -10], drift_left: [34, -6], push_in: [0, -18], slow_push_hero: [-12, -24], drift_right: [-34, -14], push_in_tight: [6, -30], pull_back_reveal: [0, 0] };
  const p = pans[s.camera] || [0, -10];
  const t = interpolate(frame, [0, Math.max(1, len)], [0, 1], { extrapolateRight: "clamp", easing: Easing.inOut(Easing.cubic) });
  const base = 1.06 + (idx % 4) * 0.035;
  let scale = s.camera === "pull_back_reveal" ? 1.16 - 0.08 * t : base + 0.05 * t;
  const x = p[0] * t, y = p[1] * t;
  const abs = frame + f(s.startMs, fps);
  if (abs < hookEnd) scale = interpolate(abs, [0, hookEnd], [1.26, 1.1], { easing: Easing.out(Easing.cubic) });
  const d = frame; const k = d < 14 ? Math.exp(-d / 4) : 0;
  const punch = s.sid > 0 ? 0.035 * k : 0, rot = s.sid > 0 ? 0.35 * k * (s.sid % 2 ? 1 : -1) : 0, blur = s.sid > 0 && d <= 2 ? 2.2 * (1 - d / 3) : 0;
  const shake = abs < hookEnd ? Math.sin(abs * 1.7) * 3 + Math.sin(abs * 2.9) * 2 : Math.sin(abs / 40) * 2;
  return <AbsoluteFill style={{ transform: "translate(" + (x + shake) + "px," + y + "px) scale(" + (scale + punch) + ") rotate(" + rot + "deg)", transformOrigin: "50% 42%", filter: blur > 0 ? "blur(" + blur.toFixed(2) + "px)" : undefined }}>{children}</AbsoluteFill>;
};
const XrayHook: React.FC<{ xray: string; xrayFrames: number }> = ({ xray, xrayFrames }) => {
  const frame = useCurrentFrame();
  const on = frame < xrayFrames && frame % 2 === 0; // masked X-ray, even frames only, 0..89 (first 3.0 s)
  return <Sequence from={0} durationInFrames={xrayFrames} layout="none"><AbsoluteFill style={{ opacity: on ? 1 : 0 }}><OffthreadVideo src={staticFile(xray)} muted style={{ width: "100%", height: "100%" }} /></AbsoluteFill></Sequence>;
};

// ---------- ZI1 look layers ----------
const Grade: React.FC = () => { const frame = useCurrentFrame(); return (<>
  <AbsoluteFill style={{ background: "radial-gradient(ellipse 75% 70% at 50% 45%, rgba(0,0,0,0) 55%, rgba(8,5,2,0.55) 100%)" }} />
  <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(255,170,80,0.05), rgba(10,30,50,0.08))", mixBlendMode: "soft-light" }} />
  <AbsoluteFill style={{ opacity: 0.07, mixBlendMode: "overlay" }}><svg width="1920" height="1080"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={frame % 12} /></filter><rect width="100%" height="100%" filter="url(#g)" /></svg></AbsoluteFill>
</>); };
const Corners: React.FC<{ rgb: number[] }> = ({ rgb }) => { const frame = useCurrentFrame(); const c = "rgba(" + rgb.join(",") + ","; const pulse = 0.85 + 0.15 * Math.sin(frame / 22);
  const g = (pos: string) => "radial-gradient(circle at " + pos + ", " + c + (0.30 * pulse).toFixed(3) + ") 0%, " + c + "0.12) 14%, " + c + "0) 30%)";
  return <AbsoluteFill style={{ background: [g("0% 0%"), g("100% 0%"), g("0% 100%"), g("100% 100%")].join(","), mixBlendMode: "screen" }} />; };
const Flashes: React.FC<{ frames: number[] }> = ({ frames }) => { const frame = useCurrentFrame(); let o = 0;
  for (const fl of frames) { const d = frame - fl; if (d >= 0 && d < 4) o = Math.max(o, [0.92, 0.55, 0.22, 0.06][d]); }
  return o <= 0 ? null : <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 40%, #fffaf0 0%, #ffe7b8 60%, #f5c98a 100%)", opacity: o, mixBlendMode: "screen" }} />; };
const LightLeaks: React.FC<{ segs: Seg[] }> = ({ segs }) => { const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  return <>{segs.slice(1).map((s) => { const d = frame - f(s.startMs, fps) + 6; if (d < 0 || d > 16) return null;
    const x = interpolate(d, [0, 16], [-40, 140]); const o = interpolate(d, [0, 5, 16], [0, 0.38, 0]);
    return <AbsoluteFill key={s.sid} style={{ background: "radial-gradient(ellipse 35% 80% at " + x + "% 45%, rgba(255,190,110,0.9), rgba(255,140,60,0) 70%)", opacity: o, mixBlendMode: "screen" }} />; })}</>; };

// ---------- character-scene cards ----------
const SideCard: React.FC<{ s: Seg; lang: "ar" | "en" }> = ({ s, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const c = s.card;
  const len = f(s.endMs - s.startMs, fps); const st = 8; const local = frame - st;
  if (local < -1) return null;
  const sp = spring({ frame: local, fps, config: { damping: 14, stiffness: 140 } });
  const out = interpolate(frame, [len - 8, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const side = lang === "ar" ? { right: 64 } : { left: 64 }; const dirX = lang === "ar" ? 1 : -1;
  const par = Math.sin((frame + s.sid * 20) / 45) * 6;
  const body = (lang === "ar" ? c.ar : c.en) || ""; const big = (lang === "en" && c.big_en) ? c.big_en : (c.big || "");
  const badge: Record<string, [string, string]> = { term: ["مفهوم أساسي", "KEY CONCEPT"], stat: ["بالأرقام", "BY THE NUMBERS"], takeaway: ["الخلاصة الكبرى", "THE BIG TAKEAWAY"], gift: ["الحلقة الجاية", "NEXT EPISODE"] };
  if (c.type === "chapter") {
    const ch = (lang === "ar" ? "الفصل " : "CHAPTER ") + c.n;
    return (<div style={{ position: "absolute", top: 150 + par, ...side, width: 640, opacity: Math.min(1, sp) * out, transform: "translateX(" + (1 - sp) * 90 * dirX + "px)" }}>
      <div style={{ ...cardShell, padding: "30px 38px" }}>
        <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "inline-block", fontSize: 28, fontWeight: 900, letterSpacing: lang === "en" ? 3 : 0, color: "#111", background: AMBER, borderRadius: RADIUS, padding: "4px 18px", marginBottom: 14 }}>{ch} / 7</div>
        <Txt lang={lang} s={body} style={{ fontSize: 66, fontWeight: 900, lineHeight: 1.25 }} />
        <div style={{ height: 6, marginTop: 18, borderRadius: 6, background: "rgba(255,255,255,0.15)" }}><div style={{ width: (c.n / 7) * 100 * Math.min(1, sp) + "%", height: "100%", borderRadius: 6, background: AMBER, marginLeft: lang === "ar" ? "auto" : 0 }} /></div>
      </div></div>);
  }
  const b = badge[c.type] || ["", ""]; const accent = c.type === "gift" ? MINT : AMBER;
  let inner: React.ReactNode = null;
  if (c.type === "term") inner = (<><Txt lang={lang} s={body} style={{ fontSize: 58, fontWeight: 900, color: AMBER, lineHeight: 1.25 }} /><Txt lang={lang} s={(lang === "ar" ? c.sub_ar : c.sub_en) || ""} style={{ fontSize: 34, fontWeight: 600, opacity: 0.92, marginTop: 10, lineHeight: 1.45 }} /></>);
  if (c.type === "stat" || c.type === "gift") { const pop = spring({ frame: local - 6, fps, config: { damping: 9, stiffness: 180 } });
    inner = (<><div style={{ transform: "scale(" + (0.6 + 0.4 * pop) + ")", transformOrigin: lang === "ar" ? "right center" : "left center" }}>
      <div dir="ltr" style={{ textAlign: lang === "ar" ? "right" : "left", fontSize: big.length > 14 ? 46 : big.length > 9 ? 62 : 84, fontWeight: 900, color: accent, lineHeight: 1.2, textShadow: "0 0 24px rgba(242,196,109,0.35)" }}>{big}</div></div>
      <Txt lang={lang} s={body} style={{ fontSize: 34, fontWeight: 600, marginTop: 10, lineHeight: 1.45 }} /></>); }
  if (c.type === "takeaway") inner = <Txt lang={lang} s={body} style={{ fontSize: 50, fontWeight: 900, color: AMBER, lineHeight: 1.35 }} />;
  return (<div style={{ position: "absolute", top: 200 + par, width: 540, ...side, opacity: Math.min(1, sp) * out, transform: "translateX(" + (1 - sp) * 80 * dirX + "px) scale(" + (0.92 + 0.08 * sp) + ")" }}>
    <div style={cardShell}><div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "inline-block", fontSize: 24, fontWeight: 800, letterSpacing: lang === "en" ? 2 : 0, color: "#111", background: accent, borderRadius: RADIUS, padding: "4px 16px", marginBottom: 16 }}>{lang === "ar" ? b[0] : b[1]}</div>{inner}</div></div>);
};
const Headline: React.FC<{ s: Seg; lang: "ar" | "en" }> = ({ s, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig();
  const text = fixArrows((lang === "ar" ? s.card.ar : s.card.en) || "", lang); const words = text.split(" ");
  const sw = s.words; const end = f(s.endMs - s.startMs, fps);
  const out = interpolate(frame, [end - 6, end], [1, 0], { extrapolateLeft: "clamp" });
  return (<div style={{ position: "absolute", bottom: 90, width: "100%", display: "flex", justifyContent: "center", opacity: out }}>
    <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", gap: 22, padding: "6px 40px 14px", borderRadius: RADIUS, background: "rgba(8,9,14,0.55)", border: "1.5px solid rgba(242,196,109,0.45)", fontFamily: FONT }}>
      {words.map((w, i) => { const wi = sw.length ? sw[Math.min(sw.length - 1, Math.floor((i * sw.length) / words.length))] : { startMs: 100 };
        const st = Math.max(0, f(wi.startMs - s.startMs, fps) - 2); const sp = spring({ frame: frame - st, fps, config: { damping: 8, stiffness: 220 } });
        if (frame < st) return null;
        return <span key={i} style={{ display: "inline-block", fontSize: 100, fontWeight: 900, color: i === words.length - 1 ? AMBER : "#fff", transform: "scale(" + (0.4 + 0.6 * sp) + ") translateY(" + (1 - sp) * 30 + "px)", textShadow: "0 6px 30px rgba(0,0,0,0.75)" }}>{w}</span>; })}
    </div></div>);
};

// ---------- full-screen motion graphics ----------
const FullBg: React.FC<{ rgb: number[] }> = ({ rgb }) => { const frame = useCurrentFrame();
  return (<AbsoluteFill style={{ background: "radial-gradient(ellipse 60% 70% at 50% 45%, rgba(40,255,120,0.10), rgba(0,0,0,0) 70%), linear-gradient(160deg, #0d1016 0%, #07080c 100%)" }}>
    <AbsoluteFill style={{ backgroundImage: "linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)", backgroundSize: "80px 80px", backgroundPosition: (frame * 0.4) % 80 + "px " + (frame * 0.25) % 80 + "px" }} />
  </AbsoluteFill>); };
const Pip: React.FC<{ clip: string; loopFrames: number; lang: string }> = ({ clip, loopFrames, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const sp = spring({ frame, fps, config: { damping: 15 } });
  const side = lang === "ar" ? { left: 56 } : { right: 56 };
  return (<div style={{ position: "absolute", top: 300, ...side, width: 540, height: 304, borderRadius: RADIUS, overflow: "hidden", border: "2px solid rgba(242,196,109,0.6)", boxShadow: "0 20px 60px rgba(0,0,0,0.6), 0 0 40px rgba(40,255,120,0.12)", transform: "scale(" + (0.85 + 0.15 * sp) + ")", opacity: sp }}>
    <div style={{ position: "absolute", width: 1920, height: 1080, transform: "scale(" + 540 / 1920 * 1.18 + ")", transformOrigin: "0 0", left: -540 * 0.09, top: -304 * 0.12 }}><Plate clip={clip} loopFrames={loopFrames} /></div>
  </div>);
};
const Panel: React.FC<{ lang: "ar" | "en"; children: React.ReactNode; title: string; source?: string; gift?: boolean }> = ({ lang, children, title, source, gift }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const sp = spring({ frame: frame - 3, fps, config: { damping: 14, stiffness: 120 } });
  const side = lang === "ar" ? { right: 64 } : { left: 64 };
  return (<div style={{ position: "absolute", top: 90, ...side, width: 1210, height: 760, opacity: Math.min(1, sp), transform: "translateY(" + (1 - sp) * 40 + "px)" }}>
    <div style={{ ...cardShell, height: "100%", boxSizing: "border-box", padding: "30px 40px", border: "1.5px solid " + (gift ? "rgba(127,224,200,0.7)" : "rgba(242,196,109,0.55)") }}>
      {gift ? <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "inline-block", fontSize: 24, fontWeight: 800, color: "#111", background: MINT, borderRadius: RADIUS, padding: "4px 16px", marginBottom: 10, float: lang === "ar" ? "right" : "left" }}>{lang === "ar" ? "هديتك لأنك بقيت للنهاية" : "YOUR BONUS FOR STAYING"}</div> : null}
      <Txt lang={lang} s={title} style={{ fontSize: 44, fontWeight: 900, color: gift ? MINT : AMBER, lineHeight: 1.3, clear: "both" }} />
      <div style={{ position: "relative", height: 560, marginTop: 18 }}>{children}</div>
      {source ? <div dir="ltr" style={{ position: "absolute", bottom: 16, [lang === "ar" ? "left" : "right"]: 40, fontSize: 20, opacity: 0.6 } as any}>Source: {source}</div> : null}
    </div></div>);
};
const ease = (frame: number, a: number, b: number) => interpolate(frame, [a, b], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
const LineChart: React.FC<{ c: any; lang: string }> = ({ c, lang }) => {
  const frame = useCurrentFrame(); const W = 1110, H = 470, pad = 60; const v: number[] = c.values; const mn = Math.min(...v) * 0.9, mx = Math.max(...v) * 1.05;
  const pts = v.map((y, i) => [pad + (i * (W - 2 * pad)) / (v.length - 1), H - pad - ((y - mn) / (mx - mn)) * (H - 2 * pad)]);
  const d = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
  const g = ease(frame, 10, 70); const len = 3000;
  return (<svg width={W} height={H + 30} style={{ fontFamily: FONT }}>
    <defs><linearGradient id="lg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={AMBER} stopOpacity="0.35" /><stop offset="1" stopColor={AMBER} stopOpacity="0" /></linearGradient></defs>
    {[0, 1, 2, 3].map((k) => <line key={k} x1={pad} x2={W - pad} y1={pad + (k * (H - 2 * pad)) / 3} y2={pad + (k * (H - 2 * pad)) / 3} stroke="rgba(255,255,255,0.12)" />)}
    <path d={d + " L" + pts[pts.length - 1][0] + "," + (H - pad) + " L" + pts[0][0] + "," + (H - pad) + " Z"} fill="url(#lg)" opacity={g} />
    <path d={d} fill="none" stroke={AMBER} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={len} strokeDashoffset={len * (1 - g)} />
    {pts.map((p, i) => { const o = ease(frame, 10 + (60 * i) / (v.length - 1), 18 + (60 * i) / (v.length - 1)); return (<g key={i} opacity={o}>
      <circle cx={p[0]} cy={p[1]} r={11} fill="#111" stroke={AMBER} strokeWidth={5} />
      <text x={p[0]} y={p[1] - 24} fill="#fff" fontSize={32} fontWeight={800} textAnchor="middle">{v[i].toLocaleString("en-US")}</text>
      <text x={p[0]} y={H - pad + 44} fill="rgba(255,255,255,0.85)" fontSize={28} fontWeight={700} textAnchor="middle">{pick(c.labels[i], lang)}</text></g>); })}
  </svg>);
};
const Bars: React.FC<{ c: any; lang: string }> = ({ c, lang }) => {
  const frame = useCurrentFrame(); const v: number[] = c.values; const mx = Math.max(...v);
  return (<div dir="ltr" style={{ display: "flex", alignItems: "flex-end", gap: 34, height: 500, padding: "0 30px" }}>
    {v.map((x, i) => { const g = ease(frame, 8 + i * 8, 30 + i * 8); return (<div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: "100%" }}>
      <div dir="ltr" style={{ fontSize: 40, fontWeight: 900, color: AMBER, opacity: g }}>{(x * g).toLocaleString("en-US", { maximumFractionDigits: 1 })}</div>
      <div style={{ width: "100%", height: (x / mx) * 380 * g, borderRadius: RADIUS, background: i === v.length - 1 ? "linear-gradient(180deg,#F2C46D,#B9772E)" : "linear-gradient(180deg,rgba(255,255,255,0.8),rgba(255,255,255,0.3))" }} />
      <Txt lang={lang} s={pick(c.labels[i], lang)} center style={{ fontSize: 28, fontWeight: 700, marginTop: 10, opacity: 0.9 }} /></div>); })}
  </div>);
};
const Split: React.FC<{ c: any; lang: "ar" | "en" }> = ({ c, lang }) => {
  const frame = useCurrentFrame();
  const box = (o: any, i: number) => { const g = ease(frame, 8 + i * 14, 28 + i * 14); return (<div key={i} style={{ flex: 1, borderRadius: RADIUS, padding: "34px 30px", background: i ? "rgba(242,196,109,0.10)" : "rgba(255,255,255,0.06)", border: "1.5px solid " + (i ? "rgba(242,196,109,0.6)" : "rgba(255,255,255,0.25)"), opacity: g, transform: "translateY(" + (1 - g) * 40 + "px)" }}>
    <div dir={hasArabic(pick(o.big, lang)) ? "rtl" : "ltr"} style={{ textAlign: "center", fontSize: pick(o.big, lang).length > 12 ? 50 : 76, fontWeight: 900, color: i ? AMBER : "#fff", lineHeight: 1.2 }}>{fixArrows(pick(o.big, lang), lang)}</div>
    <Txt lang={lang} s={lang === "ar" ? o.ar : o.en} center style={{ fontSize: 36, fontWeight: 700, marginTop: 26, lineHeight: 1.45 }} /></div>); };
  const vs = ease(frame, 20, 32);
  return (<div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", gap: 40, alignItems: "stretch", height: 470, position: "relative", marginTop: 20 }}>{box(c.left, 0)}{box(c.right, 1)}
    <div style={{ position: "absolute", left: "50%", top: "50%", transform: "translate(-50%,-50%) scale(" + vs + ")", width: 86, height: 86, borderRadius: 43, background: AMBER, color: "#111", fontWeight: 900, fontSize: 34, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT }}>VS</div></div>);
};
const Table: React.FC<{ c: any; lang: "ar" | "en" }> = ({ c, lang }) => {
  const frame = useCurrentFrame();
  return (<div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 10 }}>
    {[c.headers, ...c.rows].map((r: string[], i: number) => { const g = ease(frame, 6 + i * 7, 22 + i * 7); return (<div key={i} style={{ display: "flex", gap: 12, opacity: g, transform: "translateX(" + (1 - g) * (lang === "ar" ? 40 : -40) + "px)" }}>
      {r.map((cell, j) => <div key={j} dir={hasArabic(pick(cell, lang)) ? "rtl" : "ltr"} style={{ flex: j === r.length - 1 && r.length === 3 ? 2.2 : 1, borderRadius: RADIUS, padding: "16px 20px", textAlign: "center", fontSize: i ? 34 : 30, fontWeight: i ? 700 : 900, color: i ? (j === 0 ? AMBER : "#fff") : "#111", background: i ? "rgba(255,255,255,0.07)" : AMBER }}>{pick(cell, lang)}</div>)}</div>); })}
  </div>);
};
const Timeline: React.FC<{ c: any; lang: "ar" | "en" }> = ({ c, lang }) => {
  const frame = useCurrentFrame(); const n = c.events.length; const g = ease(frame, 6, 60);
  return (<div dir={lang === "ar" ? "rtl" : "ltr"} style={{ position: "relative", height: 520 }}>
    <div style={{ position: "absolute", top: 192, [lang === "ar" ? "right" : "left"]: 40, height: 8, width: (1050) * g, borderRadius: 6, background: AMBER } as any} />
    <div style={{ display: "flex", justifyContent: "space-between", padding: "0 20px" }}>
      {c.events.map((e: string[], i: number) => { const o = ease(frame, 10 + i * 14, 24 + i * 14); return (<div key={i} style={{ width: 1050 / n - 10, display: "flex", flexDirection: "column", alignItems: "center", opacity: o, transform: "translateY(" + (1 - o) * 30 + "px)" }}>
        <div dir="ltr" style={{ fontSize: 62, fontWeight: 900, color: AMBER, height: 150, display: "flex", alignItems: "flex-end" }}>{e[0]}</div>
        <div style={{ width: 34, height: 34, borderRadius: 17, background: "#111", border: "6px solid " + AMBER, margin: "12px 0 22px" }} />
        <Txt lang={lang} s={lang === "ar" ? e[1] : e[2]} center style={{ fontSize: 37, fontWeight: 700, lineHeight: 1.4, borderRadius: RADIUS, background: "rgba(255,255,255,0.07)", padding: "18px 14px" }} /></div>); })}
    </div></div>);
};
const Formula: React.FC<{ c: any; lang: "ar" | "en" }> = ({ c, lang }) => {
  const frame = useCurrentFrame(); const parts: string[] = c.formula.split("|").map((x: string) => x.trim());
  return (<div style={{ display: "flex", flexDirection: "column", gap: 26, marginTop: 30 }}>
    {parts.map((p, i) => { const g = ease(frame, 8 + i * 16, 26 + i * 16); const chars = Math.round(p.length * ease(frame, 8 + i * 16, 40 + i * 16)); return (<div key={i} dir="ltr" style={{ borderRadius: RADIUS, padding: "28px 34px", background: i ? "rgba(255,255,255,0.06)" : "rgba(242,196,109,0.12)", border: "1.5px solid " + (i ? "rgba(255,255,255,0.2)" : "rgba(242,196,109,0.7)"), fontSize: p.length > 40 ? 50 : p.length > 30 ? 58 : 72, fontWeight: 900, color: i ? "#fff" : AMBER, textAlign: "center", opacity: g, fontFamily: FONT }}>{p.slice(0, chars)}</div>); })}
    <Txt lang={lang} s={lang === "ar" ? c.ar : c.en} center style={{ fontSize: 48, fontWeight: 800, marginTop: 16, opacity: ease(frame, 30, 45), lineHeight: 1.4 }} />
  </div>);
};
const Agenda: React.FC<{ c: any; lang: "ar" | "en" }> = ({ c, lang }) => {
  const frame = useCurrentFrame();
  // compact rows when titles wrap to 2 lines (always for EN; for AR when a title is longer than 24 chars, e.g. EP02), so all 7 chapters fit the panel
  const en = lang === "en" || c.items.some((it: string) => pick(it, "ar").length > 24);
  // Shrink the rows only when the 7 titles would overflow the panel's 560px
  // content area (EP03 EN: ch.6 wraps to 3 lines at 38px, grid 742px, so the
  // 7th card was clipped). Measure the real word widths (canvas, same
  // font/weight as the render) and take the largest font 38..20 whose grid
  // fits; episodes that already fit keep the exact current layout.
  const fit = React.useMemo(() => fitAgenda(c.items, lang, en), [c.items, lang, en]);
  return (<div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: fit.gap, marginTop: fit.marginTop }}>
    {c.items.map((it: string, i: number) => { const g = ease(frame, 10 + i * 9, 26 + i * 9); return (<div key={i} style={{ display: "flex", alignItems: "center", gap: 18, borderRadius: RADIUS, padding: fit.padV + "px 24px", background: "rgba(255,255,255,0.06)", border: "1px solid rgba(242,196,109,0.35)", opacity: g, transform: "scale(" + (0.9 + 0.1 * g) + ")" }}>
      <div style={{ minWidth: fit.badge, height: fit.badge, borderRadius: RADIUS, background: AMBER, color: "#111", fontWeight: 900, fontSize: Math.round(fit.badge * 0.59), display: "flex", alignItems: "center", justifyContent: "center" }}>{i + 1}</div>
      <Txt lang={lang} s={pick(it, lang)} style={{ fontSize: fit.font, fontWeight: 800 }} /></div>); })}
  </div>);
};
// Panel content area is 560px tall (Panel height 760 - padding - title -
// margin). A row is 2x padV + max(badge, lines x line height); Cairo's
// normal line height is ~1.89em, modelled as 1.95em, and the grid must fit
// with an 8px safety margin. Panel inner width 1130, two columns, so each
// cell is 558px and the text column is 558 - 48 (row padding) - badge - 18.
const MAP_H = 560, MAP_SAFETY = 8;
let mapCanvas: HTMLCanvasElement | null = null;
const mapWordWidth = (word: string, font: number): number => {
  if (typeof document !== "undefined" && (document as any).fonts && (document as any).fonts.check && (document as any).fonts.check("800 38px CairoLocal")) {
    if (!mapCanvas) mapCanvas = document.createElement("canvas");
    const ctx = mapCanvas.getContext("2d"); if (ctx) { ctx.font = "800 " + font + "px CairoLocal"; return ctx.measureText(word).width; }
  }
  return word.length * 0.55 * font;   // font not loaded yet: conservative estimate, can only pick a smaller font, never a larger one
};
const mapLines = (title: string, font: number, textW: number): number => {
  let lines = 1, cur = 0; const space = mapWordWidth(" ", font);
  for (const w of title.split(" ")) {
    const wl = mapWordWidth(w, font);
    if (cur > 0 && cur + space + wl > textW) { lines++; cur = wl; }
    else cur += (cur > 0 ? space : 0) + wl;
  }
  return lines;
};
const fitAgenda = (items: string[], lang: string, compact: boolean) => {
  const marginTop = compact ? 12 : 20, basePadV = compact ? 14 : 26, baseGap = compact ? 14 : 24;
  for (let font = 38; font >= 20; font--) {
    const padV = font >= 34 ? basePadV : font >= 30 ? 10 : 8;
    const gap = font >= 34 ? baseGap : font >= 30 ? 10 : 8;
    const badge = Math.max(36, Math.round(font * 1.42));
    const textW = 558 - 48 - badge - 18, lh = 1.95 * font;
    const rows = [0, 1, 2, 3].map((r) => {
      const pair = [2 * r, 2 * r + 1].filter((i) => i < items.length);
      const lines = Math.max(...pair.map((i) => mapLines(pick(items[i], lang), font, textW)));
      return 2 * padV + Math.max(badge, lines * lh);
    });
    if (marginTop + rows.reduce((a, b) => a + b, 0) + (rows.length - 1) * gap <= MAP_H - MAP_SAFETY) return { font, padV, gap, badge, marginTop };
  }
  return { font: 20, padV: 8, gap: 8, badge: 36, marginTop };
};
const FullScene: React.FC<{ s: Seg; lang: "ar" | "en"; p: LFProps }> = ({ s, lang, p }) => {
  const c = s.card; const title = lang === "ar" ? c.title_ar : c.title_en;
  const body = c.type === "line" ? <LineChart c={c} lang={lang} /> : c.type === "bars" ? <Bars c={c} lang={lang} /> : c.type === "split" ? <Split c={c} lang={lang} /> : c.type === "table" ? <Table c={c} lang={lang} /> : c.type === "timeline" ? <Timeline c={c} lang={lang} /> : c.type === "formula" ? <Formula c={c} lang={lang} /> : <Agenda c={c} lang={lang} />;
  return (<AbsoluteFill><FullBg rgb={p.cornerRgb} /><Pip clip={s.clip} loopFrames={p.loopFrames} lang={lang} /><Panel lang={lang} title={title} source={c.source} gift={c.gift}>{body}</Panel></AbsoluteFill>);
};

// ---------- geo: flag + map synced to the spoken country name ----------
const WORLD: any = feature(world as any, (world as any).objects.countries);
const norm = (t: string) => t.replace(/[\u064B-\u0652\u0670\u0640]/g, "").replace(/[^\p{L}\p{N}]+/gu, " ").trim().toLowerCase();
const geoStart = (g: Geo, s: Seg, lang: string, fps: number) => {
  const keys = ((lang === "ar" ? g.match_ar : g.match_en) || []).map(norm).filter(Boolean);
  const w = s.words.find((x) => { const n = " " + norm(x.text) + " "; return keys.some((k) => n.includes(" " + k + " ") || norm(x.text).endsWith(k)); });
  return w ? Math.max(0, f(w.startMs - s.startMs, fps) - 4) : 12;
};
const mainland = (ft: any) => {   // fit the map to the largest polygon (mainland), so Alaska/Hawaii or overseas islands do not zoom it out
  if (ft.geometry.type !== "MultiPolygon") return ft;
  let best: any = null, ba = -1;
  for (const c of ft.geometry.coordinates) { const g = { type: "Feature", geometry: { type: "Polygon", coordinates: c } }; const a = geoArea(g as any); if (a > ba) { ba = a; best = g; } }
  return best;
};
const GeoMap: React.FC<{ g: Geo; w: number; h: number; t: number }> = ({ g, w, h, t }) => {
  const m = React.useMemo(() => {
    const targets = WORLD.features.filter((x: any) => g.countries.includes(String(x.id)));
    if (!targets.length) return null;
    const fit = { type: "FeatureCollection", features: targets.map(mainland) };
    const pr = geoMercator().fitExtent([[w * 0.28, h * 0.22], [w * 0.72, h * 0.78]], fit as any);   // target in the middle, neighbours around it
    const path = geoPath(pr);
    const near = WORLD.features.map((x: any) => ({ id: String(x.id), d: path(x) || "" })).filter((x: any) => x.d && !g.countries.includes(x.id));
    const tg = targets.map((x: any) => path(x) || ""); const c = path.centroid(fit as any);
    return { near, tg, c };
  }, [g, w, h]);
  if (!m) return null;
  const pulse = (t * 1.6) % 1;
  return (<svg width={w} height={h} style={{ display: "block", borderRadius: RADIUS, background: "radial-gradient(circle at 50% 50%, #1d2a3a, #0b1018)" }}>
    {m.near.map((x: any) => <path key={x.id} d={x.d} fill="rgba(255,255,255,0.10)" stroke="rgba(255,255,255,0.28)" strokeWidth={0.8} />)}
    {m.tg.map((d: string, i: number) => <path key={i} d={d} fill={AMBER} fillOpacity={0.35 + 0.55 * Math.min(1, t * 3)} stroke="#FFE1A3" strokeWidth={2} style={{ filter: "drop-shadow(0 0 10px rgba(242,196,109,0.75))" }} />)}
    {isFinite(m.c[0]) ? <circle cx={m.c[0]} cy={m.c[1]} r={8 + pulse * 46} fill="none" stroke={AMBER} strokeWidth={3} opacity={1 - pulse} /> : null}
  </svg>);
};
const GeoBadge: React.FC<{ s: Seg; lang: "ar" | "en" }> = ({ s, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const len = f(s.endMs - s.startMs, fps);
  if (!s.geo || !s.geo.length) return null;
  const full = s.scene === "full"; const side = lang === "ar" ? { left: 56 } : { right: 56 };
  return (<>{s.geo.map((g, i) => {
    const st = geoStart(g, s, lang, fps); const en = Math.min(len - 6, st + Math.round((g.hold_s || 3.6) * fps));
    if (frame < st || frame > en) return null;
    const sp = spring({ frame: frame - st, fps, config: { damping: 13, stiffness: 150 } }); const out = interpolate(frame, [en - 8, en], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const label = lang === "ar" ? g.label_ar : g.label_en; const t = (frame - st) / fps;
    const flag = g.flag ? <Img src={staticFile("flags/" + g.flag + ".svg")} style={{ width: full ? 104 : 132, height: full ? 78 : 99, borderRadius: 8, objectFit: "cover", boxShadow: "0 6px 18px rgba(0,0,0,0.5)", border: "1px solid rgba(255,255,255,0.35)" }} /> : null;
    const name = <Txt lang={lang} s={label} style={{ fontSize: full ? 30 : 36, fontWeight: 900, color: "#fff", lineHeight: 1.25 }} />;
    return (<div key={i} style={{ position: "absolute", top: full ? 92 : 128, ...side, width: full ? 540 : 470, opacity: Math.min(1, sp) * out, transform: "translateY(" + (1 - sp) * -30 + "px) scale(" + (0.9 + 0.1 * sp) + ")", transformOrigin: "top center" }}>
      <div style={{ ...cardShell, padding: 14, display: "flex", flexDirection: full ? (lang === "ar" ? "row-reverse" : "row") : "column", gap: 12, alignItems: full ? "center" : "stretch" }}>
        <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", flexDirection: full ? "column" : "row", alignItems: full ? "center" : "center", gap: 14, padding: full ? 0 : "2px 4px", width: full ? 200 : undefined }}>{flag}{name}</div>
        <GeoMap g={g} w={full ? 300 : 442} h={full ? 166 : 240} t={t} />
      </div></div>);
  })}</>);
};

// ---------- captions / chrome ----------
const Captions: React.FC<{ segs: Seg[]; lang: "ar" | "en" }> = ({ segs, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const ms = (frame / fps) * 1000; const per = lang === "ar" ? 4 : 5;
  const s = segs.find((x) => ms >= x.startMs && ms < x.endMs); if (!s || s.card.type === "headline" || !s.words.length) return null;
  const chunks: Word[][] = []; for (let i = 0; i < s.words.length; i += per) chunks.push(s.words.slice(i, i + per));
  for (let c = 0; c < chunks.length; c++) {
    const st = chunks[c][0].startMs - 60; const en = c + 1 < chunks.length ? chunks[c + 1][0].startMs - 60 : Math.min(s.endMs - 40, chunks[c][chunks[c].length - 1].endMs + 450);
    if (ms >= st && ms < en) { const sp = spring({ frame: frame - f(st, fps), fps, config: { damping: 15, stiffness: 200 } });
      return (<div style={{ position: "absolute", bottom: 70, width: "100%", display: "flex", justifyContent: "center" }}>
        <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ display: "flex", gap: 16, padding: "8px 30px", borderRadius: RADIUS, background: "rgba(8,9,14,0.66)", border: "1px solid rgba(242,196,109,0.25)", fontFamily: FONT, transform: "translateY(" + (1 - sp) * 24 + "px)", opacity: sp }}>
          {chunks[c].map((w, i) => { const active = ms >= w.startMs - 30 && ms < w.endMs + 60; const done = ms >= w.endMs + 60;
            return <span key={i} style={{ fontSize: 54, fontWeight: 800, lineHeight: 1.5, color: active ? AMBER : "#fff", opacity: active || done ? 1 : 0.55, transform: active ? "scale(1.08)" : "scale(1)", display: "inline-block", textShadow: "0 3px 12px rgba(0,0,0,0.7)" }}>{w.text}</span>; })}
        </div></div>); }
  }
  return null;
};
const ChapterTag: React.FC<{ segs: Seg[]; chapters: [number, string, string][]; lang: string }> = ({ segs, chapters, lang }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const ms = (frame / fps) * 1000;
  const s = segs.find((x) => ms >= x.startMs && ms < x.endMs); if (!s || !s.chapter || s.card.type === "chapter" || s.scene === "full") return null;
  const ch = chapters.find((c) => c[0] === s.chapter); if (!ch) return null;
  const side = lang === "ar" ? { left: 56 } : { right: 56 };
  return <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ position: "absolute", top: 46, ...side, fontFamily: FONT, fontSize: 26, fontWeight: 800, color: "#fff", background: "rgba(8,9,14,0.62)", border: "1px solid rgba(242,196,109,0.45)", borderRadius: RADIUS, padding: "6px 18px" }}><span style={{ color: AMBER }}>{(lang === "ar" ? "الفصل " : "Ch. ") + ch[0]}</span> · {lang === "ar" ? ch[1] : ch[2]}</div>;
};
const Brand: React.FC<{ text: string; lang: string; from: number }> = ({ text, lang, from }) => {
  const frame = useCurrentFrame(); const { fps } = useVideoConfig(); const en = from + 120; if (frame < from || frame > en) return null;
  const sp = spring({ frame: frame - from, fps, config: { damping: 16 } }); const out = interpolate(frame, [en - 10, en], [1, 0], { extrapolateLeft: "clamp" });
  const side = lang === "ar" ? { left: 64 } : { right: 64 };
  return (<div style={{ position: "absolute", top: 64, ...side, opacity: out, transform: "translateY(" + (1 - sp) * -40 + "px)" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 14, borderRadius: RADIUS, background: "rgba(10,11,18,0.78)", border: "1.5px solid rgba(242,196,109,0.6)", padding: "10px 24px", fontFamily: FONT, color: "#fff", fontSize: 32, fontWeight: 800 }}>
      <div style={{ width: 10, height: 34, borderRadius: 6, background: AMBER, transform: "scaleY(" + sp + ")" }} /><span dir={lang === "ar" ? "rtl" : "ltr"}>{text}</span></div></div>);
};
const Progress: React.FC = () => { const frame = useCurrentFrame(); const { durationInFrames } = useVideoConfig();
  return <div style={{ position: "absolute", top: 18, left: 40, right: 40, height: 6, borderRadius: 6, background: "rgba(255,255,255,0.15)" }}><div style={{ width: (frame / (durationInFrames - 1)) * 100 + "%", height: "100%", borderRadius: 6, background: AMBER }} /></div>; };
const Disclaimer: React.FC<{ text: string; lang: string; ranges: [number, number][] }> = ({ text, lang, ranges }) => {
  const frame = useCurrentFrame(); if (!ranges.some(([a, b]) => frame >= a && frame < b)) return null;
  const side = lang === "ar" ? { left: 64 } : { right: 64 };
  return <div dir={lang === "ar" ? "rtl" : "ltr"} style={{ position: "absolute", bottom: 20, ...side, fontFamily: FONT, fontSize: 22, fontWeight: 600, color: "#fff", background: "rgba(8,9,14,0.6)", borderRadius: RADIUS, padding: "4px 14px", opacity: 0.9 }}>{text}</div>;
};

export const LongForm: React.FC<LFProps> = (p) => {
  useFont();
  const { fps } = useVideoConfig(); const segs = p.segments; const hookEnd = f(segs[0].endMs, fps);
  const total = p.durationInFrames; const last = segs[segs.length - 1];
  return (<AbsoluteFill style={{ backgroundColor: "#000" }}>
    {segs.map((s, i) => { const from = f(s.startMs, fps); const dur = Math.max(1, f(s.endMs, fps) - from);
      return (<Sequence key={s.sid} from={from} durationInFrames={dur}>
        {s.scene === "char" ? (<>
          <CharCamera s={s} idx={i} hookEnd={hookEnd}><Plate clip={s.clip} loopFrames={p.loopFrames} />{i === 0 ? <XrayHook xray={p.xray} xrayFrames={p.xrayFrames} /> : null}</CharCamera>
        </>) : <FullScene s={s} lang={p.lang} p={p} />}
      </Sequence>); })}
    <Grade />
    <Corners rgb={p.cornerRgb} />
    <LightLeaks segs={segs} />
    <Flashes frames={p.flashFrames} />
    {segs.map((s) => { const from = f(s.startMs, fps); const dur = Math.max(1, f(s.endMs, fps) - from);
      if (s.scene !== "char") return null;
      return <Sequence key={"c" + s.sid} from={from} durationInFrames={dur} layout="none">{s.card.type === "headline" ? <Headline s={s} lang={p.lang} /> : <SideCard s={s} lang={p.lang} />}</Sequence>; })}
    {segs.map((s) => { if (!s.geo || !s.geo.length) return null; const from = f(s.startMs, fps); const dur = Math.max(1, f(s.endMs, fps) - from);
      return <Sequence key={"g" + s.sid} from={from} durationInFrames={dur} layout="none"><GeoBadge s={s} lang={p.lang} /></Sequence>; })}
    <ChapterTag segs={segs} chapters={p.chapters} lang={p.lang} />
    <Brand text={p.lang === "ar" ? p.brandAr : p.brandEn} lang={p.lang} from={f(segs[1].startMs, fps)} />
    <Captions segs={segs} lang={p.lang} />
    <Disclaimer text={p.disclaimer} lang={p.lang} ranges={[[f(segs[2].startMs, fps), f(segs[2].startMs, fps) + 300], [f(last.startMs, fps), total]]} />
    <Progress />
  </AbsoluteFill>);
};

const defaults: LFProps = { lang: "ar", fps: 30, durationInFrames: 300, xray: "", xrayFrames: 90, flashFrames: [], cornerRgb: [255, 40, 50], loopFrames: 714, brandAr: "", brandEn: "", disclaimer: "", chapters: [], segments: [] };
const Root: React.FC = () => (<Composition id="LongForm" component={LongForm as any} width={1920} height={1080} fps={30} durationInFrames={300} defaultProps={defaults}
  calculateMetadata={({ props }: any) => ({ durationInFrames: props.durationInFrames, fps: props.fps })} />);
registerRoot(Root);
