export type Beat = {
  start: number; // seconds
  dur: number; // seconds
  text: string; // spoken line
  card?: string; // on-screen text (6 words or fewer)
  visual?: string | null; // file in the reel folder: .mp4/.mov/.webm or .png/.jpg/.webp
  prompt?: string; // the OpenArt prompt used (or to be used) for this beat's visual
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
  beats: Beat[];
  words?: Word[];
};
