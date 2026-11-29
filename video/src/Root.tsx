import { Composition } from "remotion";
import { Reel, reelDuration } from "./Reel";
import type { ReelSpec } from "./types";
import sample from "../sample/reel.json";

export const Root = () => (
  <Composition
    id="Reel"
    component={Reel}
    defaultProps={{ spec: sample as ReelSpec }}
    width={1080}
    height={1920}
    fps={30}
    durationInFrames={reelDuration(sample as ReelSpec, 30)}
    calculateMetadata={({ props }) => {
      const fps = props.spec.fps ?? 30;
      return { fps, durationInFrames: reelDuration(props.spec, fps) };
    }}
  />
);
