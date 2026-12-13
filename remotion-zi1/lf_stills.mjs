// node lf_stills.mjs <props.json> <outDir> <frame,frame,...>  — preview stills of the LongForm composition
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs"; import path from "node:path";
const [propsPath, outDir, frames] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8"));
const root = path.dirname(new URL(import.meta.url).pathname);
// flags for the geo badges: copied from the flag-icons package (MIT) into public/ once
const flagsDir = path.join(root, "public/flags"); if (!fs.existsSync(flagsDir)) fs.cpSync(path.join(root, "node_modules/flag-icons/flags/4x3"), flagsDir, { recursive: true });
const browserExecutable = process.env.REMOTION_BROWSER || null;
const serveUrl = await bundle({ entryPoint: path.join(root, "src/LongForm.tsx"), publicDir: path.join(root, "public") });
const composition = await selectComposition({ serveUrl, id: "LongForm", inputProps, browserExecutable });
fs.mkdirSync(outDir, { recursive: true });
for (const fr of frames.split(",").map(Number)) {
  await renderStill({ composition, serveUrl, frame: fr, output: path.join(outDir, "f" + fr + ".png"), inputProps, chromiumOptions: { gl: "swangle" }, browserExecutable });
  console.log("still " + fr);
}
