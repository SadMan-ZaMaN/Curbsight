// Scene 6, 2:03-2:28: the honest part (25 s)
import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { Bg, C, Tape, Stamp, Rise, Count, ramp, useSpring } from "./kit";

const BARS: [number, string, string, number][] = [
  [0.02, "First model", "trained on litter photos", 45],
  [0.63, "+ real bin footage", "same small model", 190],
  [0.78, "+ larger model", "YOLO11s", 300],
];

export const S6: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Bg tone={C.deep}>
      <Sequence durationInFrames={400}>
        <AbsoluteFill style={{ padding: "90px 140px" }}>
          <Rise at={0} style={{ fontSize: 66, fontWeight: 900, width: 1300, lineHeight: 1.1 }}>Finding plastic bags in real bin footage it never trained on</Rise>
          <Rise at={12} style={{ fontSize: 30, opacity: 0.7, marginTop: 14 }}>mAP50 · 1.0 is perfect</Rise>
          <div style={{ position: "absolute", left: 140, bottom: 110, display: "flex", gap: 90, alignItems: "flex-end" }}>
            {BARS.map(([v, a, b, at], i) => {
              const h = ramp(f, at, at + 50, 0, Math.max(8, v * 620));
              const on = ramp(f, at, at + 12);
              return (
                <div key={a} style={{ width: 300, textAlign: "center", opacity: on }}>
                  <div style={{ fontSize: 90, fontWeight: 900, color: i === 2 ? C.tag : "#fff" }}><Count from={0} to={v} at={at} dur={50} digits={2} /></div>
                  <div style={{ height: h, background: i === 2 ? C.tag : "rgba(255,255,255,.5)", borderRadius: "12px 12px 0 0", marginTop: 12 }} />
                  <div style={{ fontSize: 34, fontWeight: 800, marginTop: 18 }}>{a}</div>
                  <div style={{ fontSize: 26, opacity: 0.7 }}>{b}</div>
                </div>
              );
            })}
          </div>
          <Rise at={360 - 20} style={{ position: "absolute", right: 140, top: 330, width: 520, fontSize: 44, fontWeight: 800, color: C.tag }}>Data mattered more than model size.</Rise>
        </AbsoluteFill>
      </Sequence>
      <Tape at={392} />
      <Sequence from={402} durationInFrames={170}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", textAlign: "center" }}>
          <Rise at={0} style={{ fontSize: 60, fontWeight: 700, opacity: 0.85 }}>Still weak on phone photos.</Rise>
          <div style={{ display: "flex", alignItems: "center", gap: 40, marginTop: 50 }}>
            <Tick at={30} />
            <div style={{ fontSize: 100, fontWeight: 900, textAlign: "left", lineHeight: 1.05 }}><Stamp at={34}>A person confirms</Stamp><br /><Stamp at={46} style={{ color: C.tag }}>every notice.</Stamp></div>
          </div>
        </AbsoluteFill>
      </Sequence>
      <Tape at={564} />
      <Sequence from={574}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <div style={{ fontSize: 330, fontWeight: 900, color: C.tag, lineHeight: 1 }}><Stamp at={2}>$0</Stamp></div>
          <div style={{ display: "flex", gap: 30, marginTop: 40 }}>
            {["open-source models", "a free GPU", "free hosting"].map((t, i) => (
              <Rise key={t} at={20 + i * 10} style={{ fontSize: 46, fontWeight: 800, border: "4px solid #fff", borderRadius: 60, padding: "16px 40px" }}>{t}</Rise>
            ))}
          </div>
        </AbsoluteFill>
      </Sequence>
    </Bg>
  );
};

const Tick: React.FC<{ at: number }> = ({ at }) => {
  const s = useSpring(at, 9, 0.6); const f = useCurrentFrame();
  const draw = ramp(f, at + 8, at + 24);
  return (
    <div style={{ width: 190, height: 190, border: `12px solid ${C.tag}`, borderRadius: 24, transform: `scale(${s})`, display: "grid", placeItems: "center" }}>
      <svg viewBox="0 0 100 100" width="140"><path d="M18 52 L42 76 L84 26" fill="none" stroke={C.tag} strokeWidth="14" strokeLinecap="round" strokeLinejoin="round" strokeDasharray="110" strokeDashoffset={110 - draw * 110} /></svg>
    </div>
  );
};
