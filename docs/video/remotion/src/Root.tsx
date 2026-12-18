import React from "react";
import { Composition } from "remotion";
import { S2 } from "./S2"; import { S3 } from "./S3"; import { S4 } from "./S4"; import { S6 } from "./S6"; import { S7 } from "./S7";

const FPS = 30, W = 1920, H = 1080;
export const Root: React.FC = () => (
  <>
    <Composition id="S2-WhyItMatters" component={S2} durationInFrames={23 * FPS} fps={FPS} width={W} height={H} />
    <Composition id="S3-TheIdea" component={S3} durationInFrames={8 * FPS} fps={FPS} width={W} height={H} />
    <Composition id="S4-CitySwitch" component={S4} durationInFrames={11 * FPS} fps={FPS} width={W} height={H} />
    <Composition id="S6-HonestPart" component={S6} durationInFrames={25 * FPS} fps={FPS} width={W} height={H} />
    <Composition id="S7-EndCard" component={S7} durationInFrames={7 * FPS} fps={FPS} width={W} height={H} />
  </>
);
