import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import type { MapSpec } from "./types";

const BLUE = "#1A73E8";
const FONT = "'Inter', 'Helvetica Neue', Arial, sans-serif";

const cumulative = (pts: [number, number][]) => {
  const d = [0];
  for (let i = 1; i < pts.length; i++) {
    d.push(d[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  }
  return d;
};

const pointAt = (pts: [number, number][], cum: number[], dist: number): [number, number] => {
  let i = cum.findIndex((c) => c >= dist);
  if (i <= 0) return i === 0 ? pts[0] : pts[pts.length - 1];
  const t = (dist - cum[i - 1]) / Math.max(1e-6, cum[i] - cum[i - 1]);
  return [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t];
};

const Label: React.FC<{ x: number; y: number; text: string; color: string; below?: boolean }> = ({ x, y, text, color, below }) => (
  <div
    style={{
      position: "absolute",
      left: x,
      top: below ? y + 34 : y - 150,
      transform: "translateX(-50%)",
      background: "white",
      color: "#202124",
      fontFamily: FONT,
      fontWeight: 800,
      fontSize: 54,
      padding: "12px 30px",
      borderRadius: 40,
      boxShadow: "0 6px 24px rgba(0,0,0,.25)",
      borderLeft: `10px solid ${color}`,
      whiteSpace: "nowrap",
    }}
  >
    {text}
  </div>
);

export const MapIntro: React.FC<{ map: MapSpec; durationInFrames: number }> = ({ map, durationInFrames }) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const pts = map.path;
  const cum = cumulative(pts);
  const total = cum[cum.length - 1];

  const L = durationInFrames;
  const draw = interpolate(frame, [0.06 * L, 0.62 * L], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });
  const zoom = interpolate(frame, [0.66 * L, 0.94 * L], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

  // Camera: fit the whole route, then fly in to the destination.
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  // Keep the whole route between the top card (y~480) and the bottom UI (y~1450).
  const fit = Math.min((width * 0.6) / (maxX - minX), 680 / (maxY - minY));
  const startC: [number, number] = [(minX + maxX) / 2, (minY + maxY) / 2 - (1110 - height / 2) / fit];
  const end = pts[pts.length - 1];
  const s0 = fit * (1 + 0.12 * draw);
  const endS = fit * 4; // fly in close to the destination
  const s = s0 * Math.pow(endS / s0, zoom);
  const cx = startC[0] + (end[0] - startC[0]) * zoom;
  const cy = startC[1] + (end[1] - startC[1]) * zoom;
  const toScreen = (p: [number, number]): [number, number] => [(p[0] - cx) * s + width / 2, (p[1] - cy) * s + height / 2];

  const drawn = draw * total;
  const visible: [number, number][] = [];
  for (let i = 0; i < pts.length && cum[i] <= drawn; i++) visible.push(pts[i]);
  const car = pointAt(pts, cum, drawn);
  visible.push(car);
  const poly = visible.map((p) => toScreen(p).join(",")).join(" ");
  const fullPoly = pts.map((p) => toScreen(p).join(",")).join(" ");
  const [sx, sy] = toScreen(pts[0]);
  const [ex, ey] = toScreen(end);
  const [carX, carY] = toScreen(car);

  const arrived = interpolate(frame, [0.6 * L, 0.7 * L], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pinDrop = interpolate(arrived, [0, 1], [-120, 0], { easing: Easing.out(Easing.back(2)) });
  const fadeIn = interpolate(frame, [0, 6], [0, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ background: "#eef0ea", opacity: fadeIn, overflow: "hidden" }}>
      {map.image ? (
        <Img
          src={staticFile(map.image)}
          style={{
            position: "absolute",
            left: 0,
            top: 0,
            width: map.width,
            height: map.height,
            transformOrigin: "0 0",
            transform: `translate(${width / 2 - cx * s}px, ${height / 2 - cy * s}px) scale(${s})`,
          }}
        />
      ) : null}
      <svg width={width} height={height} style={{ position: "absolute", inset: 0 }}>
        {/* towns as soft grey areas, no names */}
        <defs>
          <radialGradient id="town">
            <stop offset="0%" stopColor="#dcdfe3" />
            <stop offset="70%" stopColor="#e3e6e4" />
            <stop offset="100%" stopColor="#eef0ea" stopOpacity={0} />
          </radialGradient>
        </defs>
        {(map.areas ?? []).map(([x, y, r], k) => {
          const [ax, ay] = toScreen([x, y]);
          return <circle key={`a${k}`} cx={ax} cy={ay} r={r * s * 2.2} fill="url(#town)" />;
        })}
        {(map.roads ?? []).map((r, k) => (
          <polyline key={`c${k}`} points={r.map((p) => toScreen(p).join(",")).join(" ")} fill="none"
            stroke="#e3b341" strokeWidth={Math.max(7, 30 * s)} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        {(map.roads ?? []).map((r, k) => (
          <polyline key={`r${k}`} points={r.map((p) => toScreen(p).join(",")).join(" ")} fill="none"
            stroke="#fde293" strokeWidth={Math.max(4, 20 * s)} strokeLinejoin="round" strokeLinecap="round" />
        ))}
        <polyline points={fullPoly} fill="none" stroke="rgba(26,115,232,.18)" strokeWidth={14} strokeLinejoin="round" strokeLinecap="round" />
        <polyline points={poly} fill="none" stroke="white" strokeWidth={26} strokeLinejoin="round" strokeLinecap="round" />
        <polyline points={poly} fill="none" stroke={BLUE} strokeWidth={16} strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={sx} cy={sy} r={22} fill={BLUE} stroke="white" strokeWidth={8} />
        {draw < 1 ? (
          <g>
            <circle cx={carX} cy={carY} r={46} fill="rgba(26,115,232,.22)" />
            <circle cx={carX} cy={carY} r={24} fill={BLUE} stroke="white" strokeWidth={8} />
          </g>
        ) : null}
        {arrived > 0 ? (
          <g transform={`translate(${ex}, ${ey + pinDrop})`} opacity={arrived}>
            <ellipse cx={0} cy={4} rx={22} ry={8} fill="rgba(0,0,0,.25)" />
            <path d="M0 0 C -14 -26 -44 -46 -44 -78 A 44 44 0 1 1 44 -78 C 44 -46 14 -26 0 0 Z" fill="#EA4335" stroke="#B31412" strokeWidth={3} />
            <circle cx={0} cy={-78} r={16} fill="#B31412" />
          </g>
        ) : null}
      </svg>
      {zoom < 0.6 ? <Label x={sx} y={sy} text={map.from.label} color={BLUE} below /> : null}
      {arrived > 0.3 ? <Label x={ex} y={ey + pinDrop - 40} text={map.to.label} color="#EA4335" /> : null}
      {map.credit ? (
        <div style={{ position: "absolute", right: 250, bottom: 470, fontFamily: FONT, fontSize: 18, color: "rgba(0,0,0,.45)" }}>
          {map.credit}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
