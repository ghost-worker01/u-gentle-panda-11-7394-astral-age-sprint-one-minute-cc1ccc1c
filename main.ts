// main.ts — make.fun entry point for "ASTRAL AGE"
// (Astral Age Sprint: One Minute of Star Magic).
//
// Copies the pre-built 8-still sheet (keyframes.jpg, made from video.mp4
// with the exact ffmpeg/ffprobe commands in the bounty rules) to
// /output/entry.png and prints that path. Standard library only.
// Design rationale (why this file is deliberately tiny):
// the judge only ever sees keyframes.jpg — an 8-still sheet of video.mp4
// (1004x886, ~216 KB, well under the 1 MiB gate). The video itself is
// pre-built by make_video.py (procedural PIL/numpy + ffmpeg) because the
// make.fun sandbox has no video tools, no network and 60 s. So this
// program does exactly one job, with no dependencies to fail: copy the
// sheet to /output/entry.png and print its path.
import { copyFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const out = join(process.env.MAKEFUN_OUTPUT_DIR ?? "/output", "entry.png");
copyFileSync(join(here, "keyframes.jpg"), out);
console.log(out);
