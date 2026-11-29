import React from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { Beat, ReelSpec, Word } from "./types";
import { MapIntro } from "./MapIntro";

// Instagram UI covers everything outside this box on a 1080x1920 frame.
const SAFE = { top: 230, bottom: 1440, right: 230, left: 60 };
const FONT = "'Inter', 'Helvetica Neue', Arial, sans-serif";

export const reelDuration = (spec: ReelSpec, fps: number) => {
  const end = Math.max(1, ...spec.beats.map((b) => b.start + b.dur));
  return Math.ceil((end + 0.4) * fps);
};

const isVideo = (f: string) => /\.(mp4|mov|webm|m4v)$/i.test(f);

// No word timings from Whisper? Spread each beat's words evenly across it.
export const wordsFromBeats = (beats: Beat[]): Word[] =>
  beats.flatMap((b) => {
    const ws = b.text.split(/\s+/).filter(Boolean);
    const step = b.dur / Math.max(1, ws.length);
    return ws.map((w, i) => ({ w, start: b.start + i * step, end: b.start + (i + 1) * step }));
  });

const Visual: React.FC<{ beat: Beat; index: number; spec: ReelSpec }> = ({ beat, index, spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const len = beat.dur * fps;
  const zoom = interpolate(frame, [0, len], [1.0, 1.12]);
  const panX = interpolate(frame, [0, len], index % 2 ? [-20, 20] : [20, -20]);
  const fadeIn = interpolate(frame, [0, 4], [0, 1], { extrapolateRight: "clamp" });

  if (beat.map && spec.map) {
    return <MapIntro map={spec.map} durationInFrames={Math.round(beat.dur * fps)} />;
  }

  if (beat.visual) {
    const src = staticFile(beat.visual);
    return (
      <AbsoluteFill style={{ opacity: fadeIn }}>
        {isVideo(beat.visual) ? (
          <OffthreadVideo
            src={src}
            muted={!spec.clipVolume}
            volume={spec.clipVolume ?? 0}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        ) : (
          <Img
            src={src}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${zoom}) translateX(${panX}px)`,
            }}
          />
        )}
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,.35), rgba(0,0,0,0) 35%, rgba(0,0,0,.55))" }} />
      </AbsoluteFill>
    );
  }

  // Fallback: animated gradient, a different angle every beat so the frame changes.
  const [a, b] = spec.background ?? ["#111827", "#4c1d95"];
  const angle = 140 + index * 37 + frame * 0.4;
  return <AbsoluteFill style={{ background: `linear-gradient(${angle}deg, ${a}, ${b})`, opacity: fadeIn }} />;
};

// Two halves of a still (a closed gate) swing open like doors, revealing the beat underneath.
const Doors: React.FC<{ image: string }> = ({ image }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const p = interpolate(frame, [0.15 * fps, 1.0 * fps], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });
  if (p >= 1) return null;
  const half = (side: "left" | "right"): React.CSSProperties => ({
    position: "absolute",
    top: 0,
    bottom: 0,
    [side]: 0,
    width: width / 2,
    backgroundImage: `url(${staticFile(image)})`,
    backgroundSize: `${width}px 100%`,
    backgroundPosition: side === "left" ? "left top" : "right top",
    transformOrigin: side === "left" ? "left center" : "right center",
    transform: `perspective(1400px) rotateY(${(side === "left" ? 1 : -1) * p * 95}deg)`,
    boxShadow: `0 0 ${60 * p}px rgba(0,0,0,${0.6 * p})`,
  });
  return (
    <AbsoluteFill>
      <div style={half("left")} />
      <div style={half("right")} />
    </AbsoluteFill>
  );
};

const Card: React.FC<{ text: string; accent: string; hook: boolean; beatFrames: number }> = ({ text, accent, hook, beatFrames }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // "A / B / C" shows one card per equal slice of the beat (matches multi-clip beats).
  const segs = text.split(" / ");
  const segLen = beatFrames / segs.length;
  const idx = Math.min(segs.length - 1, Math.floor(frame / segLen));
  const local = frame - idx * segLen;
  text = segs[idx];
  // The hook card is up at frame 1 (no entrance), the rest pop in.
  const s = hook && idx === 0 ? 1 : spring({ frame: local, fps, config: { damping: 14, mass: 0.6 } });
  return (
    <div
      style={{
        position: "absolute",
        top: SAFE.top + 120,
        left: SAFE.left,
        right: SAFE.right,
        transform: `scale(${0.85 + 0.15 * s})`,
        opacity: s,
        transformOrigin: "left center",
      }}
    >
      <span
        style={{
          fontFamily: FONT,
          fontWeight: 900,
          fontSize: hook ? 104 : 88,
          lineHeight: 1.05,
          color: "#111",
          background: accent,
          padding: "10px 22px",
          boxDecorationBreak: "clone",
          WebkitBoxDecorationBreak: "clone",
          textTransform: "uppercase",
        }}
      >
        {text}
      </span>
    </div>
  );
};

const Captions: React.FC<{ words: Word[]; accent: string; hideIn?: Beat[] }> = ({ words, accent, hideIn = [] }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  if (hideIn.some((b) => t >= b.start && t < b.start + b.dur)) return null; // e.g. the map intro
  const i = words.findIndex((w) => t >= w.start && t < w.end);
  if (i < 0) return null;
  // Groups of up to 3 words that never cross the end of a sentence.
  let chunkStart = 0;
  for (let k = 0, n = 0; k <= i; k++, n++) {
    if (n === 3 || (k > 0 && /[.!?:]$/.test(words[k - 1].w))) {
      chunkStart = k;
      n = 0;
    }
  }
  let chunkEnd = chunkStart;
  while (chunkEnd < words.length && chunkEnd - chunkStart < 3) {
    chunkEnd++;
    if (/[.!?:]$/.test(words[chunkEnd - 1].w)) break;
  }
  const chunk = words.slice(chunkStart, chunkEnd);
  return (
    <div
      style={{
        position: "absolute",
        // Subtitle position: bottom of the safe area, just above Instagram's caption/UI.
        bottom: 1920 - SAFE.bottom - 40,
        left: SAFE.left,
        right: SAFE.left,
        textAlign: "center",
        fontFamily: FONT,
        fontWeight: 800,
        fontSize: 62,
        lineHeight: 1.15,
        color: "white",
        textShadow: "0 4px 18px rgba(0,0,0,.85), 0 0 4px rgba(0,0,0,.9)",
      }}
    >
      {chunk.map((w, k) => (
        <span key={k} style={{ color: chunkStart + k === i ? accent : "white", marginRight: 18 }}>
          {w.w}
        </span>
      ))}
    </div>
  );
};

export const Reel: React.FC<{ spec: ReelSpec }> = ({ spec }) => {
  const { fps } = useVideoConfig();
  const accent = spec.accent ?? "#FFD400";
  const words = spec.words?.length ? spec.words : wordsFromBeats(spec.beats);
  return (
    <AbsoluteFill style={{ background: "black" }}>
      {spec.beats.map((b, i) => (
        <Sequence key={i} from={Math.round(b.start * fps)} durationInFrames={Math.max(1, Math.round(b.dur * fps))}>
          <Visual beat={b} index={i} spec={spec} />
          {b.doorsImage ? <Doors image={b.doorsImage} /> : null}
          {b.card && spec.cards !== false ? <Card text={b.card} accent={accent} hook={i === 0} beatFrames={Math.round(b.dur * fps)} /> : null}
        </Sequence>
      ))}
      {spec.captions !== false ? <Captions words={words} accent={accent} hideIn={spec.beats.filter((b) => b.map)} /> : null}
      {spec.audio ? (
        <Sequence from={Math.round((spec.audioOffset ?? 0) * fps)}>
          <Audio src={staticFile(spec.audio)} />
        </Sequence>
      ) : null}
      {spec.music ? <Audio src={staticFile(spec.music)} volume={spec.musicVolume ?? 0.12} /> : null}
    </AbsoluteFill>
  );
};
