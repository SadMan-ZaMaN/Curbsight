// Shared look: the cart lid's blue, hi-vis yellow, Public Sans; springy motion and a "safety tape" wipe.
import React from "react";
import { AbsoluteFill, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { loadFont } from "@remotion/fonts";

loadFont({ family: "Public Sans", url: staticFile("public-sans-latin-wght.woff2"), weight: "100 900" });

export const C = { blue: "#1f5fae", deep: "#0f2c52", night: "#0a1f3a", tag: "#ffd400", hazard: "#e0362b", ink: "#141414", paper: "#ffffff" };
export const FONT = "'Public Sans', system-ui, sans-serif";

// a spring that starts at frame `at`
export const useSpring = (at: number, damping = 14, mass = 0.8) => {
  const f = useCurrentFrame(); const { fps } = useVideoConfig();
  return spring({ frame: f - at, fps, config: { damping, mass } });
};
export const ramp = (f: number, a: number, b: number, from = 0, to = 1) =>
  interpolate(f, [a, b], [from, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.bezier(0.2, 0.7, 0.2, 1) });

// background: deep blue with slow diagonal light bands, so nothing is ever completely still
export const Bg: React.FC<{ children?: React.ReactNode; tone?: string }> = ({ children, tone = C.blue }) => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: tone, fontFamily: FONT, color: "#fff", overflow: "hidden" }}>
      <AbsoluteFill style={{ opacity: 0.07, transform: `translateX(${(f * 1.2) % 240 - 240}px)`,
        background: "repeating-linear-gradient(115deg, #fff 0 60px, transparent 60px 240px)", width: 2400 }} />
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 120%, rgba(0,0,0,.35), transparent 60%)" }} />
      {children}
    </AbsoluteFill>
  );
};

// hi-vis safety tape sweeping across the frame: a scene change
export const Tape: React.FC<{ at: number; dur?: number }> = ({ at, dur = 16 }) => {
  const f = useCurrentFrame();
  const x = ramp(f, at, at + dur, -2600, 2600);
  if (f < at || f > at + dur) return null;
  return (
    <div style={{ position: "absolute", top: -400, left: 0, width: 1400, height: 1900, transform: `translateX(${x}px) rotate(18deg)`,
      background: `repeating-linear-gradient(135deg, ${C.tag} 0 70px, ${C.ink} 70px 140px)`, boxShadow: "0 0 80px rgba(0,0,0,.5)" }} />
  );
};

// a word that lands with a spring (scale from big, fade in)
export const Stamp: React.FC<{ at: number; children: React.ReactNode; style?: React.CSSProperties }> = ({ at, children, style }) => {
  const s = useSpring(at, 12, 0.6);
  return <span style={{ display: "inline-block", opacity: s, transform: `scale(${2 - s}) translateY(${(1 - s) * 30}px)`, ...style }}>{children}</span>;
};

export const Rise: React.FC<{ at: number; children: React.ReactNode; style?: React.CSSProperties; dist?: number }> = ({ at, children, style, dist = 60 }) => {
  const s = useSpring(at, 16, 0.8);
  return <div style={{ opacity: s, transform: `translateY(${(1 - s) * dist}px)`, ...style }}>{children}</div>;
};

// a number counting up
export const Count: React.FC<{ from: number; to: number; at: number; dur: number; digits?: number; prefix?: string }> = ({ from, to, at, dur, digits = 1, prefix = "" }) => {
  const f = useCurrentFrame();
  return <>{prefix}{ramp(f, at, at + dur, from, to).toFixed(digits)}</>;
};

export const Phone: React.FC<{ src: string; width: number; shift?: number; children?: React.ReactNode }> = ({ src, width, shift = 0, children }) => (
  <div style={{ width, height: width * 2.05, borderRadius: width * 0.14, background: "#0b0b0b", padding: width * 0.045,
    boxShadow: "0 40px 90px rgba(0,0,0,.45), inset 0 0 0 3px #333", position: "relative" }}>
    <div style={{ width: "100%", height: "100%", borderRadius: width * 0.1, overflow: "hidden", background: "#fff", position: "relative" }}>
      <img src={src} style={{ width: "100%", transform: `translateY(${-shift}px)` }} />
      {children}
    </div>
  </div>
);
