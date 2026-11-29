# Insta Reel Maker

- Making a reel end to end: follow `skills/reel-make/SKILL.md`.
- Pipeline CLI: `pipeline/reel.py` (stdlib only). Renderer: `video/` (Remotion 4, React).
- Reel folders: `reels/<slug>/` holds `script.txt`, `reel.json`, visuals (`beatNN.*`), `voice.mp3`, `out.mp4`.
- Safe zone on 1080x1920: keep text between y=230 and y=1440, and the right 230px clear.
- Never publish anything without the user's explicit yes.
- If headless Chrome won't download, set `REMOTION_BROWSER` to a local chrome-headless-shell binary.
