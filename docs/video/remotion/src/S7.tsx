// Scene 7, 2:38-2:45: end card (7 s)
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Bg, C, Stamp, Rise, ramp } from "./kit";

export const S7: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Bg>
      <AbsoluteFill style={{ padding: "150px 160px" }}>
        <div style={{ fontSize: 210, fontWeight: 900, letterSpacing: -6, lineHeight: 1 }}><Stamp at={4}>Curb</Stamp><Stamp at={12} style={{ color: C.tag }}>Sight</Stamp></div>
        <Rise at={30} style={{ fontSize: 62, fontWeight: 800, marginTop: 40, lineHeight: 1.15 }}>Tags that name the item work.<br />Now they take <span style={{ color: C.tag }}>one photo.</span></Rise>
        <Rise at={60} style={{ position: "absolute", left: 160, bottom: 150, fontSize: 44, fontWeight: 700, lineHeight: 1.5 }}>curbsight.onrender.com<br />github.com/SadMan-ZaMaN/Curbsight</Rise>
      </AbsoluteFill>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 60, transform: `translateX(${ramp(f, 0, 40, -1920, 0)}px)`,
        background: `repeating-linear-gradient(135deg, ${C.tag} 0 50px, ${C.ink} 50px 100px)` }} />
    </Bg>
  );
};
