// Scene 3, 0:38-0:46: the idea. The paper tag turns into a phone showing the real app (8 s)
import React from "react";
import { AbsoluteFill, staticFile, useCurrentFrame } from "remotion";
import { Bg, C, Phone, Stamp, Rise, ramp, useSpring } from "./kit";

export const S3: React.FC = () => {
  const f = useCurrentFrame();
  const turn = ramp(f, 40, 75);            // tag -> phone
  const slide = useSpring(95, 16, 0.9);    // phone moves left, title comes in
  return (
    <Bg tone={C.deep}>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", transform: `translateX(${-slide * 470}px)` }}>
        <div style={{ position: "absolute", opacity: 1 - turn, transform: `rotate(${-8 + turn * 98}deg) scale(${1 - turn * 0.3})`,
          width: 380, height: 580, background: C.tag, borderRadius: 16, color: C.ink, padding: "100px 40px", boxShadow: "0 30px 60px rgba(0,0,0,.4)" }}>
          <div style={{ position: "absolute", top: 36, left: 167, width: 46, height: 46, borderRadius: 23, background: C.deep }} />
          <div style={{ fontSize: 56, fontWeight: 900 }}>Oops!</div>
          {[1, 2, 3, 4].map((k) => <div key={k} style={{ height: 18, background: "rgba(0,0,0,.2)", marginTop: 26, width: k === 4 ? "55%" : "100%" }} />)}
        </div>
        <div style={{ opacity: turn, transform: `rotate(${(1 - turn) * -90}deg) scale(${0.7 + turn * 0.3})` }}>
          <Phone src={staticFile("boise-full.png")} width={400} shift={ramp(f, 120, 220, 0, 60)} />
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ left: 900, justifyContent: "center", opacity: slide }}>
        <div style={{ fontSize: 190, fontWeight: 900, letterSpacing: -5, lineHeight: 1 }}>
          <Stamp at={105}>Curb</Stamp><Stamp at={113} style={{ color: C.tag }}>Sight</Stamp>
        </div>
        <Rise at={130} style={{ fontSize: 54, fontWeight: 700, marginTop: 30, lineHeight: 1.2 }}>The tag writes itself<br />from one photo.</Rise>
      </AbsoluteFill>
    </Bg>
  );
};
