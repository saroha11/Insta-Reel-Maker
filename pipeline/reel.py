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
            if k in ("card", "visual", "prompt", "clip", "say", "doors", "map") and v.strip():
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


def spoken(b):
    """What the voice actually says: 'say' (e.g. Devanagari for better Hindi) or the caption text."""
    return b.get("say") or b["text"]


def retime_from_words(spec, words):
    """Snap beat boundaries to real word timings, matching words to beats in order.
    When a beat has 'say' with the same word count as 'text', captions show 'text' words
    (e.g. Roman Hinglish) on the timings of the spoken 'say' words (e.g. Devanagari)."""
    i = 0
    for b in spec["beats"]:
        n = len(WORD_RE.findall(spoken(b)))
        chunk = words[i : i + n] or words[-1:]
        if b.get("say"):
            shown = WORD_RE.findall(b["text"])
            if len(shown) == len(chunk):
                for w, t in zip(chunk, shown):
                    w["w"] = t
            else:
                print(f"  warn: caption/say word counts differ ({len(shown)} vs {n}): {b['text']!r}")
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
    text = " ".join(spoken(b) for b in spec["beats"])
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


def _has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def cmd_cut(a):
    """clip: one or more 'file@start' joined by ',' - the beat's length is split evenly between them."""
    d = Path(a.dir)
    spec = load(d)
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1"
    n = 0
    for i, b in enumerate(spec["beats"], 1):
        if b.get("doors"):
            src, _, at = b["doors"].partition("@")
            img = f"doors{i:02d}.jpg"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", at or "0", "-i", str(d / src),
                            "-frames:v", "1", "-vf", vf, "-q:v", "2", str(d / img)], check=True)
            b["doorsImage"] = img
        if not b.get("clip"):
            continue
        parts = [c.strip() for c in b["clip"].split(",") if c.strip()]
        total = b["dur"] + 0.3
        each = total / len(parts)
        inputs, filters = [], []
        for k, c in enumerate(parts):
            src, _, start = c.partition("@")
            if not (d / src).exists():
                sys.exit(f"beat {i}: clip not found: {src}")
            inputs += ["-ss", start or "0", "-t", f"{each:.3f}", "-i", str(d / src)]
            a_in = f"[{k}:a:0]aresample=48000,aformat=channel_layouts=stereo" if _has_audio(d / src) \
                else f"anullsrc=r=48000:cl=stereo,atrim=0:{each:.3f}"
            filters.append(f"[{k}:v:0]{vf},trim=0:{each:.3f},setpts=PTS-STARTPTS[v{k}];"
                           f"{a_in},atrim=0:{each:.3f},asetpts=PTS-STARTPTS[a{k}]")
        cat = "".join(f"[v{k}][a{k}]" for k in range(len(parts)))
        fc = ";".join(filters) + f";{cat}concat=n={len(parts)}:v=1:a=1[v][a]"
        out = f"beat{i:02d}.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", fc,
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", str(d / out)], check=True)
        b["visual"] = out
        n += 1
    save(d, spec)
    print(f"cut {n} beats from your footage")


def _lonlat_to_px(lon, lat, z, tile=512):
    import math
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x * tile, y * tile


# Real highways around Delhi NCR / Haryana, fetched as OSRM routes between towns. Used to draw a
# clean, label-free "navigation app" style map without needing a map-tile API key.
NCR_TOWNS = {
    "delhi": (28.6315, 77.2167), "gurugram": (28.4595, 77.0266), "rohtak": (28.8955, 76.6066),
    "jhajjar": (28.6063, 76.6565), "bahadurgarh": (28.6920, 76.9240), "sonipat": (28.9931, 77.0151),
    "sampla": (28.7744, 76.7756), "farrukhnagar": (28.4469, 76.8238), "manesar": (28.3540, 76.9366),
    "kharkhoda": (28.8737, 76.9142), "badli": (28.5830, 76.8070), "airport": (28.5562, 77.1000),
    "bawana": (28.7990, 77.0330), "rewari": (28.1990, 76.6190), "pataudi": (28.3250, 76.7780),
}
AREA_R = {"delhi": 420, "gurugram": 260, "rohtak": 200, "sonipat": 150, "bahadurgarh": 120, "jhajjar": 110}
NCR_ROADS = [
    ("gurugram", "delhi"), ("delhi", "bahadurgarh"), ("bahadurgarh", "rohtak"), ("gurugram", "manesar"),
    ("manesar", "farrukhnagar"), ("farrukhnagar", "jhajjar"), ("jhajjar", "rohtak"), ("bahadurgarh", "jhajjar"),
    ("kharkhoda", "sonipat"), ("sampla", "kharkhoda"), ("sonipat", "delhi"), ("rohtak", "sonipat"),
    ("kharkhoda", "bahadurgarh"), ("gurugram", "badli"), ("badli", "jhajjar"), ("airport", "gurugram"),
    ("bawana", "kharkhoda"), ("delhi", "bawana"), ("manesar", "rewari"), ("pataudi", "jhajjar"),
    ("gurugram", "pataudi"), ("badli", "bahadurgarh"),
]


def _osrm(a, b):
    url = (f"https://router.project-osrm.org/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}"
           "?overview=full&geometries=geojson")
    for attempt in range(3):
        try:
            return json.loads(urllib.request.urlopen(url, timeout=60).read())["routes"][0]
        except Exception as e:  # OSRM demo server is rate limited; back off and retry
            err = e
            import time
            time.sleep(1.5 * (attempt + 1))
    raise err


def _simplify(pts, step):
    out = [pts[0]]
    for p in pts[1:-1]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= step:
            out.append(p)
    out.append(pts[-1])
    return out


def cmd_map(a):
    """Real road route + surrounding highways for the animated, label-free route intro."""
    d = Path(a.dir)
    spec = load(d)
    (flat, flon), (tlat, tlon) = [map(float, p.split(",")) for p in (a.src, a.dst)]
    route = _osrm((flat, flon), (tlat, tlon))
    z = a.zoom
    px = lambda lon, lat: _lonlat_to_px(lon, lat, z)
    pts = [px(lo, la) for lo, la in route["geometry"]["coordinates"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = 0.6 * max(max(xs) - min(xs), max(ys) - min(ys))
    ox, oy = min(xs) - pad, min(ys) - pad
    W, H = round(max(xs) + pad - ox), round(max(ys) + pad - oy)
    rel = lambda p: [round(p[0] - ox, 1), round(p[1] - oy, 1)]
    roads = []
    for u, v in NCR_ROADS:
        try:
            r = _osrm(NCR_TOWNS[u], NCR_TOWNS[v])
        except Exception as e:
            print(f"  skip road {u}-{v}: {e}")
            continue
        rp = [rel(px(lo, la)) for lo, la in r["geometry"]["coordinates"]]
        roads.append(_simplify(rp, 6))
    spec["map"] = {
        "width": W, "height": H,
        "path": [rel(p) for p in _simplify(pts, 3)],
        "roads": roads,
        "areas": [rel(px(lon, lat)) + [AREA_R.get(k, 60)] for k, (lat, lon) in NCR_TOWNS.items()],
        "from": {"label": a.src_label}, "to": {"label": a.dst_label},
        "km": round(route["distance"] / 1000), "minutes": round(route["duration"] / 60),
        "credit": "Map data © OpenStreetMap contributors",
    }
    save(d, spec)
    print(f"map {W}x{H}px, {len(roads)} highways, route {spec['map']['km']} km / ~{spec['map']['minutes']} min")


def cmd_pad(a):
    """Give the first beat (e.g. the map intro) extra time before the voice starts."""
    d = Path(a.dir)
    spec = load(d)
    pad = a.seconds - spec.get("audioOffset", 0)
    spec["audioOffset"] = a.seconds
    spec["beats"][0]["dur"] = round(spec["beats"][0]["dur"] + pad, 2)
    for b in spec["beats"][1:]:
        b["start"] = round(b["start"] + pad, 2)
    for w in spec.get("words", []):
        w["start"] = round(w["start"] + pad, 3)
        w["end"] = round(w["end"] + pad, 3)
    save(d, spec)
    print(f"intro is now {spec['beats'][0]['dur']}s; voice starts at {a.seconds}s")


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
    s = sub.add_parser("map"); s.add_argument("dir")
    s.add_argument("--src", required=True, help="lat,lon"); s.add_argument("--src-label", default="Start")
    s.add_argument("--dst", required=True, help="lat,lon"); s.add_argument("--dst-label", default="Destination")
    s.add_argument("--zoom", type=int, default=12)
    s = sub.add_parser("pad"); s.add_argument("dir"); s.add_argument("seconds", type=float)
    s = sub.add_parser("render"); s.add_argument("dir")
    s = sub.add_parser("check"); s.add_argument("dir")
    a = p.parse_args()
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
