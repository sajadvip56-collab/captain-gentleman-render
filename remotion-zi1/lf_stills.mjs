// node lf_stills.mjs <props.json> <outDir> <frame,frame,...>  — preview stills of the LongForm composition
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import fs from "node:fs"; import path from "node:path";
const [propsPath, outDir, frames] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsPath, "utf8"));
const root = path.dirname(new URL(import.meta.url).pathname);
const serveUrl = await bundle({ entryPoint: path.join(root, "src/LongForm.tsx"), publicDir: path.join(root, "public") });
const composition = await selectComposition({ serveUrl, id: "LongForm", inputProps });
fs.mkdirSync(outDir, { recursive: true });
for (const fr of frames.split(",").map(Number)) {
  await renderStill({ composition, serveUrl, frame: fr, output: path.join(outDir, "f" + fr + ".png"), inputProps, chromiumOptions: { gl: "swangle" } });
  console.log("still " + fr);
}
