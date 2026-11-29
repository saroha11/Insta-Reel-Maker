---
name: reel-make
description: >-
  Make a finished Instagram Reel (1080x1920 MP4) from a raw idea: hook and
  script via /ig-reel, humanized via /ig-human, visuals from OpenArt, voiceover,
  word-synced captions, rendered with Remotion. Use when the user says "make a
  reel", "turn this into a video", "render the reel", or wants an MP4 rather
  than just a script.
---

# reel-make

The end-to-end Reel Maker. Everything runs through `pipeline/reel.py` at the
repo root. Each reel lives in its own folder under `reels/<slug>/`.

## The flow

1. **Script.** Run `/ig-reel` on the idea. Pick the winning hook (score 50+),
   write the script, run `beats.py`, then `/ig-human`. Do not skip the
   humanizer: these lines get spoken out loud.

2. **Write `reels/<slug>/script.txt`**, one beat per line:

   ```
   Spoken line. | card: ON-SCREEN TEXT | prompt: what OpenArt should generate
   ```

   - `card` is 6 words or fewer. The first beat must have one (the hook card).
   - `prompt` describes a vertical 9:16 shot with motion and no text in it.
     The frame should change every beat.
   - Never invent numbers, clients or results. Use `{{your number}}` and flag it.

3. **Build the spec:** `python3 pipeline/reel.py new reels/<slug> reels/<slug>/script.txt`

4. **Visuals (OpenArt).**
   - If OpenArt tools are available in this session (search tools for
     "openart"), generate one image or short video per beat from its `prompt`
     at 9:16, and save them into the reel folder as `beat01.png`,
     `beat02.mp4`, and so on.
   - If not, run `python3 pipeline/reel.py prompts reels/<slug>`. That writes
     `openart_prompts.md` for the user to paste into openart.ai. They download
     the results with the same names.
   - Then run `python3 pipeline/reel.py attach reels/<slug>`. Beats with no
     visual get an animated gradient, so the user can render before every
     visual is ready.

5. **Voice.** Pick one:
   - AI voice: `ELEVENLABS_API_KEY=... python3 pipeline/reel.py voice reels/<slug>`.
     This writes `voice.mp3` and re-times every beat to the real audio.
   - The user's own voice: they record `voice.mp3` into the folder, then run
     `python3 pipeline/reel.py captions reels/<slug>` (needs
     `pip install faster-whisper`).
   - Neither: captions are timed from the script estimate, and the reel is
     silent until audio is added.

6. **Render:** `python3 pipeline/reel.py render reels/<slug>` → `reels/<slug>/out.mp4`.
   Check with `python3 pipeline/reel.py check reels/<slug>`.

7. **Caption + post.** Run `/ig-caption` for the post caption. **Never publish
   without an explicit "yes" from the user.** If they say yes and a publishing
   tool (for example vidIQ's Instagram publish) is connected, use it.
   Otherwise hand over the file.

## Report

```
REEL RENDERED
file:      reels/<slug>/out.mp4  (1080x1920, 28.4s)
hook:      #5 Time Collapse, scored 86
visuals:   8/8 from OpenArt
voice:     ElevenLabs, word-synced captions
next:      /ig-caption, then reply "post" to publish
```
