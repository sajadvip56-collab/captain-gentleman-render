// node lf_render.mjs <props.json> <out.mp4> [frameRange a-b] [concurrency]  — LongForm composition (src/LongForm.tsx)
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import fs from "node:fs"; import path from "node:path";
const [propsPath, out, range, conc] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8"));
const root = path.dirname(new URL(import.meta.url).pathname);
// flags for the geo badges: copied from the flag-icons package (MIT) into public/ once
const flagsDir = path.join(root, "public/flags"); if (!fs.existsSync(flagsDir)) fs.cpSync(path.join(root, "node_modules/flag-icons/flags/4x3"), flagsDir, { recursive: true });
const browserExecutable = process.env.REMOTION_BROWSER || null;
const serveUrl = await bundle({ entryPoint: path.join(root, "src/LongForm.tsx"), publicDir: path.join(root, "public") });
const composition = await selectComposition({ serveUrl, id: "LongForm", inputProps, browserExecutable });
const frameRange = range && range !== "all" ? range.split("-").map(Number) : null;
let last = -1; const t0 = Date.now();
await renderMedia({ composition, serveUrl, codec: "h264", crf: 17, pixelFormat: "yuv420p", muted: true, outputLocation: out, inputProps, frameRange,
  concurrency: Number(conc || 6), chromiumOptions: { gl: "swangle" }, browserExecutable, timeoutInMilliseconds: 180000, offthreadVideoCacheSizeInBytes: 1500 * 1024 * 1024,
  onProgress: ({ progress, renderedFrames }) => { const p = Math.floor(progress * 50); if (p !== last) { last = p; console.log("render " + p * 2 + "% frames=" + renderedFrames + " t=" + Math.round((Date.now() - t0) / 1000) + "s"); } } });
console.log("done " + out);
