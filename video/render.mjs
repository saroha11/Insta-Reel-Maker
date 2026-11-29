// Render a reel folder to MP4.
//   node render.mjs ../reels/my-reel            -> ../reels/my-reel/out.mp4
//   node render.mjs ../reels/my-reel --out x.mp4
// The folder holds reel.json plus any visuals / audio it references.
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const dir = path.resolve(args.find((a) => !a.startsWith("--")) ?? path.join(here, "sample"));
const outIdx = args.indexOf("--out");
const out = outIdx >= 0 ? path.resolve(args[outIdx + 1]) : path.join(dir, "out.mp4");

const spec = JSON.parse(readFileSync(path.join(dir, "reel.json"), "utf8"));
for (const f of [spec.audio, spec.music, spec.map?.image, ...spec.beats.map((b) => b.visual), ...spec.beats.map((b) => b.doorsImage)].filter(Boolean)) {
  if (!existsSync(path.join(dir, f))) {
    console.error(`missing file referenced in reel.json: ${f}`);
    process.exit(1);
  }
}

// Use a locally installed Chromium if REMOTION_BROWSER is set (e.g. in CI or cloud boxes).
const browserExecutable = process.env.REMOTION_BROWSER || null;

console.log(`bundling...`);
const serveUrl = await bundle({ entryPoint: path.join(here, "src/index.ts"), publicDir: dir });
const inputProps = { spec };
const composition = await selectComposition({ serveUrl, id: "Reel", inputProps, browserExecutable });
console.log(`rendering ${composition.durationInFrames} frames @ ${composition.fps}fps -> ${out}`);
let last = -1;
await renderMedia({
  composition,
  serveUrl,
  codec: "h264",
  outputLocation: out,
  inputProps,
  browserExecutable,
  onProgress: ({ progress }) => {
    const p = Math.floor(progress * 10);
    if (p !== last) { last = p; process.stdout.write(`${p * 10}% `); }
  },
});
console.log(`\ndone: ${out}`);
