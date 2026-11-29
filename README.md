# Insta Reel Maker

Turns one idea into a finished Instagram Reel MP4 (1080×1920).

```
idea → hook + script → humanizer → OpenArt visuals → voiceover → word-synced captions → MP4
       (/ig-reel)      (/ig-human)  (per beat)       (ElevenLabs   (ElevenLabs/Whisper)   (Remotion)
                                                      or your voice)
```

Nothing gets posted unless you say yes.

## Quick start

```bash
cd video && npm install && cd ..
python3 pipeline/reel.py new reels/my-reel reels/sample/script.txt
python3 pipeline/reel.py prompts reels/my-reel   # → openart_prompts.md
# generate the visuals in OpenArt and save them as beat01.png, beat02.mp4 ... in reels/my-reel/
python3 pipeline/reel.py attach reels/my-reel
python3 pipeline/reel.py voice reels/my-reel     # needs ELEVENLABS_API_KEY; or record voice.mp3 and run `captions`
python3 pipeline/reel.py render reels/my-reel    # → reels/my-reel/out.mp4
```

Or, in Claude Code: **`/reel-make <your idea>`**, which runs the whole flow for you.

Preview and tweak the design live with `cd video && npm run studio`.

## Script format

One beat per line. Only the spoken line is required:

```
Proposals used to take me five hours. | card: 5 HOURS -> 20 MIN | prompt: exhausted freelancer at 2am, cinematic
Now it takes twenty minutes. | card: 20 MINUTES | visual: my-own-clip.mp4
```

| field | meaning |
|---|---|
| `card` | On-screen text, 6 words max. Placed inside the Instagram safe zone |
| `prompt` | What OpenArt should generate for this beat (9:16, no text) |
| `visual` | A file you already have in the reel folder (image or video) |

A beat with no visual gets an animated gradient, so you can render a draft at any time.

## What's in here

| path | what |
|---|---|
| `skills/reel-make` | The end-to-end skill that ties everything together |
| `skills/ig-*` | 13 Instagram skills: reel scripts with scored hooks, humanizer, captions, carousels, profile audit, planning… |
| `pipeline/reel.py` | Pipeline CLI (Python standard library only) |
| `video/` | Remotion renderer: cards, Ken Burns on images, word-highlight captions, voice + music |
| `reels/sample` | Example reel |
| `templates/voice.md` | Your voice profile. Fill it in, because every skill reads it |

## Tools

- **OpenArt**: per-beat visuals (images or short clips). Generated automatically if the OpenArt connector is in the session, otherwise via `openart_prompts.md`.
- **ElevenLabs** (optional): AI voiceover with exact word timings. Set `ELEVENLABS_API_KEY`, and optionally `ELEVENLABS_VOICE_ID`.
- **faster-whisper** (optional): word timings from your own recording. `pip install faster-whisper`.
- **Remotion + FFmpeg**: rendering.

## Keys & credits

This repo contains **no accounts, keys or credits**. Everyone who uses it brings their own:

- **OpenArt** is used through *your own* OpenArt connection or account. Cloning this repo gives you prompts, not anyone else's credits.
- **ElevenLabs** reads `ELEVENLABS_API_KEY` from your environment at run time and never writes it to disk.
- Never commit keys. `.env` is gitignored. Put secrets in environment variables only.

## Credits

The `skills/ig-*` skills and `templates/voice.md` come from
[Jakeschincariol/instagram-agent-skill](https://github.com/Jakeschincariol/instagram-agent-skill)
(MIT, © 2026 Jake Schincariol, see `skills/LICENSE-instagram-agent-skill`).
