// Scene 4 (1:29-1:40): the city switch, from the real app's screens (11 s)
import React from "react";
import { AbsoluteFill, staticFile, useCurrentFrame } from "remotion";
import { Bg, C, Phone, Stamp, Rise, ramp, useSpring } from "./kit";

const Side: React.FC<{ at: number; src: string; city: string; verdict: string; good: boolean; file: string }> = ({ at, src, city, verdict, good, file }) => {
  const s = useSpring(at, 14, 0.9); const f = useCurrentFrame();
  const stamp = useSpring(at + 40, 8, 0.6);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", opacity: s, transform: `translateY(${(1 - s) * 300}px)` }}>
      <div style={{ fontSize: 46, fontWeight: 800, marginBottom: 18 }}>{city}</div>
      <div style={{ position: "relative" }}>
        <Phone src={src} width={335} shift={ramp(f, at + 10, at + 40, 0, 60)} />
        <div style={{ position: "absolute", left: "50%", top: 340, transform: `translateX(-50%) rotate(-7deg) scale(${3 - stamp * 2})`, opacity: stamp,
          background: good ? "#fff" : C.tag, color: C.ink, fontSize: 52, fontWeight: 900, padding: "14px 30px", whiteSpace: "nowrap",
          border: `6px solid ${C.ink}`, boxShadow: "0 16px 40px rgba(0,0,0,.45)" }}>{verdict}</div>
      </div>
      <Rise at={at + 60} style={{ marginTop: 22, fontFamily: "Consolas, monospace", fontSize: 30, background: "rgba(0,0,0,.3)", padding: "8px 18px", borderRadius: 8 }}>{file}</Rise>
    </div>
  );
};

export const S4: React.FC = () => (
  <Bg>
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 34 }}>
      <div style={{ fontSize: 76, fontWeight: 900 }}><Stamp at={2}>Same photo.</Stamp>{" "}<Stamp at={14} style={{ color: C.tag }}>Two cities.</Stamp>{" "}<Stamp at={26}>Two answers.</Stamp></div>
    </AbsoluteFill>
    <AbsoluteFill style={{ flexDirection: "row", justifyContent: "center", alignItems: "flex-end", gap: 260, paddingBottom: 40 }}>
      <Side at={30} src={staticFile("result-boise.jpg")} city="Boise, ID" verdict="2 wrong items" good={false} file="rules/boise.yaml" />
      <Side at={120} src={staticFile("result-san-francisco.jpg")} city="San Francisco" verdict="Nothing wrong found" good={true} file="rules/san_francisco.yaml" />
    </AbsoluteFill>
    <div style={{ position: "absolute", right: 40, bottom: 20, fontSize: 22, opacity: 0.7 }}>Photo: TACO dataset (Proença &amp; Simões), CC BY 4.0</div>
  </Bg>
);
