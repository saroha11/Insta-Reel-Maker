#!/usr/bin/env python3
"""
reel.py - the Insta Reel Maker pipeline. Standard library only.

  idea -> /ig-reel script -> reel.json -> OpenArt visuals -> voiceover -> captions -> MP4

Commands (each works on one reel folder, e.g. reels/proposal-time):

  new      <dir> <script.txt> [--wpm 165]   build reel.json from a script
  prompts  <dir>                            write openart_prompts.md (one prompt per beat)
  attach   <dir>                            link beat01.png / beat02.mp4 ... into reel.json
  voice    <dir> [--voice ID]               ElevenLabs voiceover + exact word timings
  captions <dir> [--audio voice.mp3]        word timings from your own recording (faster-whisper)
  cut      <dir>                            cut your own footage ("clip: raw/IMG_1.MOV@3.5") to beat length
  render   <dir>                            render out.mp4 with Remotion
  check    <dir>                            show what's done and what's missing

Script format, one beat per line, extra fields after a "|":

  Proposals used to take me five hours. | card: 5 HOURS -> 20 MIN | prompt: tired freelancer at 2am desk, cinematic
  Now it takes twenty minutes. | card: 20 MINUTES | visual: beat02.mp4

"clip" uses your own footage: file (relative to the reel folder) @ start second,
cut to the beat's exact length by `cut` (run it after `voice`, so lengths are final).
Only the spoken line is required. "card" is the on-screen text (6 words max),
"prompt" is what OpenArt should generate for that beat, "visual" is a file you
already have in the reel folder.
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / "video"
MEDIA = (".mp4", ".mov", ".webm", ".m4v", ".png", ".jpg", ".jpeg", ".webp")
WORD_RE = re.compile(r"\S+")


def load(d):
    p = Path(d) / "reel.json"
    if not p.exists():
        sys.exit(f"no reel.json in {d}. Run: reel.py new {d} script.txt")
    return json.loads(p.read_text())


def save(d, spec):
    (Path(d) / "reel.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")


def parse_script(text):
    beats = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        beat = {"text": parts[0]}
        for p in parts[1:]:
            k, _, v = p.partition(":")
            k = k.strip().lower()
            if k in ("card", "visual", "prompt", "clip") and v.strip():
                beat[k] = v.strip()
        beats.append(beat)
    if not beats:
        sys.exit("script is empty")
    return beats


def estimate_timing(beats, wpm):
    wps = wpm / 60.0
    t = 0.0
    for b in beats:
        n = len(WORD_RE.findall(b["text"]))
        b["start"] = round(t, 2)
        b["dur"] = round(max(1.0, n / wps) + 0.15, 2)
        t += b["dur"]


def retime_from_words(spec, words):
    """Snap beat boundaries to real word timings, matching words to beats in order."""
    i = 0
    for b in spec["beats"]:
        n = len(WORD_RE.findall(b["text"]))
        chunk = words[i : i + n] or words[-1:]
        i += n
        b["start"] = round(chunk[0]["start"], 2)
    for a, b in zip(spec["beats"], spec["beats"][1:]):
        a["dur"] = round(b["start"] - a["start"], 2)
    last = spec["beats"][-1]
    last["dur"] = round(max(0.8, words[-1]["end"] - last["start"] + 0.3), 2)
    spec["words"] = words


# ---------- commands ----------

def cmd_new(a):
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    beats = parse_script(Path(a.script).read_text())
    estimate_timing(beats, a.wpm)
    spec = {"fps": 30, "accent": "#FFD400", "captions": True, "audio": None, "music": None, "beats": beats}
    save(d, spec)
    total = beats[-1]["start"] + beats[-1]["dur"]
    print(f"reel.json written: {len(beats)} beats, ~{total:.1f}s at {a.wpm} wpm")
    long_cards = [b["card"] for b in beats if len(b.get("card", "").split()) > 6]
    for c in long_cards:
        print(f"  warn: card over 6 words: {c!r}")
    if beats[0].get("card") is None:
        print("  warn: the hook beat has no on-screen card")


def cmd_prompts(a):
    spec = load(a.dir)
    out = Path(a.dir) / "openart_prompts.md"
    lines = [
        "# OpenArt prompts",
        "",
        "Generate one visual per beat in OpenArt (9:16 / 1080x1920). Save each into this",
        "folder as beat01.png, beat02.mp4, ... then run: reel.py attach <this folder>",
        "",
    ]
    for i, b in enumerate(spec["beats"], 1):
        prompt = b.get("prompt") or f"vertical 9:16 cinematic shot illustrating: {b['text']}"
        lines += [f"## beat{i:02d}  ({b['dur']}s)", f"spoken: {b['text']}", "", "```", prompt + ", vertical 9:16, no text", "```", ""]
    out.write_text("\n".join(lines))
    print(f"wrote {out}")


def cmd_attach(a):
    d = Path(a.dir)
    spec = load(d)
    n = 0
    for i, b in enumerate(spec["beats"], 1):
        for f in sorted(d.iterdir()):
            if f.stem.lower() == f"beat{i:02d}" and f.suffix.lower() in MEDIA:
                b["visual"] = f.name
                n += 1
                break
    save(d, spec)
    print(f"attached {n}/{len(spec['beats'])} visuals")


def cmd_voice(a):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("set ELEVENLABS_API_KEY (or record voice.mp3 yourself and run: reel.py captions <dir>)")
    d = Path(a.dir)
    spec = load(d)
    text = " ".join(b["text"] for b in spec["beats"])
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{a.voice}/with-timestamps",
        data=json.dumps({"text": text, "model_id": a.model}).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs error {e.code}: {e.read().decode(errors='replace')[:400]}")
    (d / "voice.mp3").write_bytes(base64.b64decode(res["audio_base64"]))
    al = res["alignment"]
    words, cur = [], None
    for ch, s, e in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            if cur:
                words.append(cur)
            cur = None
        elif cur is None:
            cur = {"w": ch, "start": round(s, 3), "end": round(e, 3)}
        else:
            cur["w"] += ch
            cur["end"] = round(e, 3)
    if cur:
        words.append(cur)
    spec["audio"] = "voice.mp3"
    retime_from_words(spec, words)
    save(d, spec)
    print(f"voice.mp3 written, {len(words)} words timed, beats re-timed to the audio")


def cmd_captions(a):
    d = Path(a.dir)
    spec = load(d)
    audio = d / a.audio
    if not audio.exists():
        sys.exit(f"no {audio}. Put your recording in the reel folder first.")
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("pip install faster-whisper   (then re-run)")
    model = WhisperModel(a.model, compute_type="int8")
    segs, _ = model.transcribe(str(audio), word_timestamps=True)
    words = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segs for w in s.words]
    if not words:
        sys.exit("no speech found in the audio")
    spec["audio"] = a.audio
    retime_from_words(spec, words)
    save(d, spec)
    print(f"{len(words)} words timed from {a.audio}, beats re-timed")


def cmd_cut(a):
    d = Path(a.dir)
    spec = load(d)
    n = 0
    for i, b in enumerate(spec["beats"], 1):
        if not b.get("clip"):
            continue
        src, _, start = b["clip"].partition("@")
        if not (d / src).exists():
            sys.exit(f"beat {i}: clip not found: {src}")
        out = f"beat{i:02d}.mp4"
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30"
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-ss", start or "0", "-i", str(d / src),
             "-t", f"{b['dur'] + 0.3:.2f}", "-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast",
             "-crf", "18", "-pix_fmt", "yuv420p", str(d / out)],
            check=True,
        )
        b["visual"] = out
        n += 1
    save(d, spec)
    print(f"cut {n} clips to beat length")


def cmd_render(a):
    if not (VIDEO / "node_modules").exists():
        subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=VIDEO, check=True)
    subprocess.run(["node", "render.mjs", str(Path(a.dir).resolve())], cwd=VIDEO, check=True)


def cmd_check(a):
    spec = load(a.dir)
    b = spec["beats"]
    total = b[-1]["start"] + b[-1]["dur"]
    vis = sum(1 for x in b if x.get("visual"))
    cards = sum(1 for x in b if x.get("card"))
    print(f"beats:     {len(b)}  (~{total:.1f}s)")
    print(f"cards:     {cards}/{len(b)}" + ("" if b[0].get("card") else "   <- hook has no card"))
    print(f"visuals:   {vis}/{len(b)}" + ("" if vis == len(b) else "   <- run prompts, generate in OpenArt, then attach"))
    print(f"voice:     {spec.get('audio') or 'none   <- run voice, or record voice.mp3 + captions'}")
    print(f"word sync: {'yes' if spec.get('words') else 'estimated from script'}")
    print(f"rendered:  {'yes' if (Path(a.dir) / 'out.mp4').exists() else 'no'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("dir"); s.add_argument("script"); s.add_argument("--wpm", type=int, default=165)
    s = sub.add_parser("prompts"); s.add_argument("dir")
    s = sub.add_parser("attach"); s.add_argument("dir")
    s = sub.add_parser("voice"); s.add_argument("dir")
    s.add_argument("--voice", default=os.environ.get("ELEVENLABS_VOICE_ID", "TX3LPaxmHKxFdv7VOQHJ"))
    s.add_argument("--model", default="eleven_multilingual_v2")
    s = sub.add_parser("captions"); s.add_argument("dir"); s.add_argument("--audio", default="voice.mp3"); s.add_argument("--model", default="small")
    s = sub.add_parser("cut"); s.add_argument("dir")
    s = sub.add_parser("render"); s.add_argument("dir")
    s = sub.add_parser("check"); s.add_argument("dir")
    a = p.parse_args()
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
