import React from "react";
import { Composition, registerRoot } from "remotion";
import { Main, MainProps } from "./Main";

const defaults: MainProps = { lang: "ar", fps: 30, durationInFrames: 300, plate: "", xray: "", xrayFrames: 90, flashFrames: [], brandAr: "كابتن جنتلمان · TREND CUT", brandEn: "Captain Gentleman · TREND CUT", disclaimer: "", sections: [] };

const Root: React.FC = () => (
  <Composition id="Main" component={Main as any} width={1920} height={1080} fps={30} durationInFrames={300}
    defaultProps={defaults}
    calculateMetadata={({ props }: any) => ({ durationInFrames: props.durationInFrames, fps: props.fps })} />
);
registerRoot(Root);
