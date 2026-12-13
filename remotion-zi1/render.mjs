// node render.mjs <props.json> <out.mp4> [publicDir]
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import fs from "node:fs"; import path from "node:path";
const [propsPath, out, publicDir] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8"));
const root = path.dirname(new URL(import.meta.url).pathname);
const serveUrl = await bundle({ entryPoint: path.join(root, "src/index.tsx"), publicDir: publicDir || path.join(root, "public") });
const composition = await selectComposition({ serveUrl, id: "Main", inputProps });
let last = -1;
await renderMedia({ composition, serveUrl, codec: "h264", crf: 17, pixelFormat: "yuv420p", muted: true, outputLocation: out, inputProps,
  concurrency: 6, chromiumOptions: { gl: "swangle" }, timeoutInMilliseconds: 120000,
  onProgress: ({ progress }) => { const p = Math.floor(progress * 10); if (p !== last) { last = p; console.log("render " + p * 10 + "%"); } } });
console.log("done " + out);
