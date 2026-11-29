export type Beat = {
  start: number; // seconds
  dur: number; // seconds
  text: string; // spoken line
  card?: string; // on-screen text (6 words or fewer)
  visual?: string | null; // file in the reel folder: .mp4/.mov/.webm or .png/.jpg/.webp
  prompt?: string; // the OpenArt prompt used (or to be used) for this beat's visual
  map?: string; // "route": play the animated map intro on this beat
  doorsImage?: string; // a still (e.g. a closed gate) that swings open like two doors at the start of the beat
};

export type MapSpec = {
  image?: string; // optional raster background; otherwise the map is drawn from `roads`
  roads?: [number, number][][]; // highways around the route, in map pixels
  areas?: [number, number, number][]; // unlabeled town areas: x, y, radius (map pixels)
  width: number;
  height: number;
  path: [number, number][]; // route in map-image pixels
  from: { label: string };
  to: { label: string };
  credit?: string;
};

export type Word = { w: string; start: number; end: number };

export type ReelSpec = {
  fps?: number;
  audio?: string | null; // voiceover file in the reel folder
  music?: string | null;
  musicVolume?: number;
  accent?: string;
  background?: [string, string];
  captions?: boolean;
  cards?: boolean; // false = no on-screen title cards, subtitles only
  clipVolume?: number; // natural sound from your own clips, under the voice (0 = muted)
  map?: MapSpec;
  audioOffset?: number; // seconds of silence before the voiceover (gives the intro room)
  beats: Beat[];
  words?: Word[];
};
