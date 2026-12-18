// Scene 2, 0:15-0:38: why it matters (23 s)
import React from "react";
import { AbsoluteFill, Sequence, useCurrentFrame } from "remotion";
import { Bg, C, Tape, Stamp, Rise, Count, ramp, useSpring } from "./kit";

const Item: React.FC<{ kind: string; at: number; bad?: boolean }> = ({ kind, at, bad }) => {
  const s = useSpring(at, 10, 0.7); const f = useCurrentFrame();
  const glow = bad ? ramp(f, at + 40, at + 55) : 0;
  const shapes: Record<string, React.ReactNode> = {
    can: <><rect x="35" y="20" width="90" height="140" rx="14" fill="#cfd6dc" /><rect x="35" y="55" width="90" height="50" fill="#e0362b" /></>,
    bottle: <><rect x="58" y="10" width="44" height="30" rx="6" fill="#9fd3ff" /><rect x="40" y="38" width="80" height="122" rx="22" fill="#bfe3ff" /></>,
    box: <><rect x="20" y="45" width="120" height="110" fill="#c99a5b" /><path d="M20 45 L80 15 L140 45Z" fill="#b5844a" /></>,
    paper: <><rect x="35" y="15" width="90" height="140" fill="#fff" /><rect x="50" y="40" width="60" height="8" fill="#bbb" /><rect x="50" y="60" width="60" height="8" fill="#bbb" /><rect x="50" y="80" width="40" height="8" fill="#bbb" /></>,
    bag: <path d="M50 30 q-40 60 -10 120 q50 30 100 0 q30-70 -20-120 q-15 25 -35 0 q-15 20 -35 0z" fill="#f4f4f4" />,
  };
  return (
    <div style={{ width: 230, height: 270, borderRadius: 28, display: "grid", placeItems: "center",
      background: bad ? `rgba(255,212,0,${0.15 + glow * 0.85})` : "rgba(255,255,255,.08)",
      transform: `translateY(${(1 - s) * 200}px) scale(${0.6 + s * 0.4 + glow * 0.08})`, opacity: s,
      boxShadow: bad ? `0 0 ${glow * 80}px rgba(255,212,0,.7)` : "none" }}>
      <svg viewBox="0 0 160 170" width="150">{shapes[kind]}</svg>
    </div>
  );
};

export const S2: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Bg>
      {/* 0-4.5 s: 1 in 5 */}
      <Sequence durationInFrames={140}>
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
          <div style={{ fontSize: 120, fontWeight: 900, letterSpacing: -2 }}>
            <Stamp at={2}>About</Stamp>{" "}<Stamp at={8} style={{ color: C.tag, fontSize: 170 }}>1 in 5</Stamp>
          </div>
          <Rise at={20} style={{ fontSize: 56, fontWeight: 700, marginTop: 10 }}>things in a recycling cart doesn't belong</Rise>
          <div style={{ display: "flex", gap: 40, marginTop: 90 }}>
            {["can", "bottle", "bag", "box", "paper"].map((k, i) => <Item key={k} kind={k} at={28 + i * 5} bad={k === "bag"} />)}
          </div>
        </AbsoluteFill>
      </Sequence>
      <Tape at={128} />
      {/* 4.5-7.5 s: what it costs */}
      <Sequence from={138} durationInFrames={92}>
        <AbsoluteFill style={{ flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 120 }}>
          {[["Plastic bags", "jam the sorting machines", "#fff", 4], ["Batteries", "start fires in trucks", C.hazard, 16]].map(([a, b, col, at]) => (
            <Rise key={a as string} at={at as number} style={{ width: 720, padding: "56px 60px", background: "rgba(0,0,0,.25)", borderRadius: 24, borderLeft: `14px solid ${col}` }}>
              <div style={{ fontSize: 88, fontWeight: 900, color: col === "#fff" ? C.tag : col as string }}>{a}</div>
              <div style={{ fontSize: 52, fontWeight: 600, marginTop: 10 }}>{b}</div>
            </Rise>
          ))}
        </AbsoluteFill>
      </Sequence>
      <Tape at={222} />
      {/* 7.5-15 s: tags work */}
      <Sequence from={232} durationInFrames={225}>
        <AbsoluteFill style={{ padding: "110px 150px" }}>
          <Rise at={2} style={{ fontSize: 84, fontWeight: 900 }}>Tags that name the item <span style={{ color: C.tag }}>work</span></Rise>
          {[["Routes with tags", 12.9, C.tag, 20], ["Routes without tags", 3.4, "rgba(255,255,255,.4)", 75]].map(([label, v, col, at]) => {
            const w = ramp(f - 232, at as number, (at as number) + 45, 0, (v as number) / 12.9 * 1000);
            return (
              <div key={label as string} style={{ marginTop: 80 }}>
                <div style={{ fontSize: 44, fontWeight: 700, marginBottom: 16, opacity: ramp(f - 232, at as number, (at as number) + 10) }}>{label}</div>
                <div style={{ display: "flex", alignItems: "center", gap: 30 }}>
                  <div style={{ height: 130, width: w, background: col as string, borderRadius: 10 }} />
                  <div style={{ fontSize: 96, fontWeight: 900, whiteSpace: "nowrap", opacity: ramp(f - 232, at as number, (at as number) + 10) }}>
                    <Count from={0} to={-(v as number)} at={at as number} dur={45} /> <span style={{ fontSize: 44 }}>points</span>
                  </div>
                </div>
              </div>
            );
          })}
          <Rise at={130} style={{ fontSize: 30, opacity: 0.75, marginTop: 50 }}>Fall in contamination · Spokane County cart tagging study, 2020</Rise>
        </AbsoluteFill>
      </Sequence>
      <Tape at={449} />
      {/* 15-23 s: the law, and paper */}
      <Sequence from={459}>
        <AbsoluteFill style={{ padding: "100px 150px" }}>
          <Rise at={0} style={{ background: "#fff", color: C.ink, borderRadius: 20, padding: "50px 64px", width: 1080 }}>
            <div style={{ fontSize: 76, fontWeight: 900 }}>California SB 1383</div>
            {["Inspect every route, every year", "Notify the household", "Keep the records"].map((t, i) => {
              const s = useSpring(25 + i * 30 + 459, 9, 0.6);
              return (
                <div key={t} style={{ display: "flex", alignItems: "center", gap: 28, marginTop: 30, fontSize: 52, fontWeight: 700, opacity: ramp(f - 459, 20 + i * 30, 30 + i * 30) }}>
                  <div style={{ width: 70, height: 70, background: C.tag, borderRadius: 10, display: "grid", placeItems: "center", fontSize: 54, fontWeight: 900, transform: `scale(${s})` }}>✓</div>{t}
                </div>
              );
            })}
          </Rise>
          {[0, 1, 2, 3, 4].map((i) => {
            const s = useSpring(459 + 125 + i * 7, 11, 0.7);
            return (
              <div key={i} style={{ position: "absolute", right: 170 + i * 14, top: 160 + i * 10, width: 340, height: 520, background: C.tag, borderRadius: 14,
                transform: `translateY(${(1 - s) * -900}px) rotate(${(i - 2) * 5}deg)`, boxShadow: "0 20px 40px rgba(0,0,0,.35)", color: C.ink, padding: "90px 36px" }}>
                <div style={{ position: "absolute", top: 34, left: 147, width: 46, height: 46, borderRadius: 23, background: C.blue }} />
                <div style={{ fontSize: 50, fontWeight: 900 }}>Oops!</div>
                {[1, 2, 3].map((k) => <div key={k} style={{ height: 16, background: "rgba(0,0,0,.2)", marginTop: 24, width: k === 3 ? "60%" : "100%" }} />)}
              </div>
            );
          })}
          <div style={{ position: "absolute", left: 150, bottom: 90, fontSize: 64, fontWeight: 900 }}>
            <Stamp at={170}>By eye.</Stamp>{" "}<Stamp at={180}>On paper.</Stamp>{" "}<Stamp at={190} style={{ color: C.tag }}>One cart at a time.</Stamp>
          </div>
        </AbsoluteFill>
      </Sequence>
    </Bg>
  );
};
