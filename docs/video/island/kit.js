// Renderer, light, camera, arrival curves and the type on top
import * as THREE from 'three';
import { clamp, seg, eo, ei, lerp } from '/core/lib.js';
import { makePost } from './post.js';
import * as P from './props.js';

export const W = 1920, H = 1080, DEG = Math.PI / 180, Q = new URLSearchParams(location.search);
const renderer = new THREE.WebGLRenderer({ preserveDrawingBuffer: true });
renderer.setSize(W, H); renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
document.getElementById('stage').append(renderer.domElement);
const scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 900);
const post = makePost(renderer, scene, cam, W, H, { ssaa: +(Q.get('ssaa') || 1.5), aoRadius: .5, aoScale: 1.4 });
post.bloom.strength = .22; post.bloom.threshold = .98; post.grade.vig.value = .12;
const hemi = new THREE.HemisphereLight('#eaf5ff', '#c9b99c', 1.15), sun = new THREE.DirectionalLight('#fff1dc', 2.5);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -.0006; sun.shadow.normalBias = .02; sun.shadow.radius = 3;
Object.assign(sun.shadow.camera, { left: -15, right: 15, top: 13, bottom: -13, near: 1, far: 90 });
scene.add(hemi, sun, sun.target);

export function view([x, y, z], az, el, fh) {
  const D = 200, c = Math.cos(el * DEG);
  cam.position.set(x + D * c * Math.sin(az * DEG), y + D * Math.sin(el * DEG), z + D * c * Math.cos(az * DEG)); cam.lookAt(x, y, z);
  const w = fh * W / H; Object.assign(cam, { left: -w / 2, right: w / 2, top: fh / 2, bottom: -fh / 2, near: 1, far: 500 });
  cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  post.comp.camDist.value = D; post.comp.hz0.value = 120; post.comp.hz1.value = 200; post.tilt.band.value = .36;
  sun.target.position.set(x, 0, z); sun.position.set(x - 14, 26, z + 17);
}
export function sky(night = 0) {
  const m = (a, b) => new THREE.Color(a).lerp(new THREE.Color(b), night);
  post.comp.zen.value = m('#2d74c4', '#142a55'); post.comp.hor.value = m('#b5dcf2', '#d98f7c');
  hemi.intensity = lerp(1.75, .95, night); hemi.color = m('#eaf5ff', '#8ea4dc');
  sun.intensity = lerp(2.9, .95, night); sun.color = m('#fff1dc', '#ffab7a'); post.comp.stars.value = night * .7;
}
const V = new THREE.Vector3();
export const at = (x, y, z) => { V.set(x, y, z).project(cam); return [(V.x + 1) * W / 2, (1 - V.y) * H / 2]; };   // world -> screen

// arrivals
export const pop = t => t <= 0 ? .0001 : 1 - Math.exp(-7 * t) * Math.cos(13 * t);
export const fall = (t, h = 5) => t < 0 ? h : t < .32 ? h * (1 - (t / .32) ** 2) : Math.abs(Math.sin((t - .32) * 11)) * Math.exp(-(t - .32) * 7) * .55;
export const squash = (o, t) => { const k = t < .32 ? 0 : Math.exp(-(t - .32) * 9) * Math.cos((t - .32) * 22) * .2; o.scale.set(1 + k / 2, 1 - k, 1 + k / 2); };
export const dropIn = (o, t, y = 0, h = 5) => { o.visible = t > 0; o.position.y = y + fall(t, h); squash(o, t); };
export const rise = (t, d = 3) => t <= 0 ? -d : t < .35 ? -d * (1 - eo(t / .35)) : Math.sin((t - .35) * 14) * Math.exp(-(t - .35) * 6) * .16;
export function walk(m, t, going) {
  m.legs.forEach((l, i) => { l.rotation.x = going * Math.sin(t * 15 + i * Math.PI) * .75; });
  m.arms.forEach((a, i) => { a.rotation.x = -going * Math.sin(t * 15 + i * Math.PI) * .6; });
}

// type: letters rise from a waterline, overshoot and settle
const g = document.getElementById('ov').getContext('2d');
let TX = [];
const font = (w, s, ls) => { g.font = `${w} ${s}px PS`; g.letterSpacing = ls + 'px'; };
export const widthOf = (s, size, w = 800) => { font(w, size, -size * .018); const x = g.measureText(s).width; g.letterSpacing = '0px'; return x; };
export function text(id, s, x, y, size, t, t0, t1 = 99, o = {}) {
  const u = t - t0; if (u < 0 || t > t1) return;
  const step = o.step ?? Math.min(.03, .5 / s.length), out = o.hold ? 0 : ei(seg(t, t1 - .22, t1));
  g.save(); font(o.w || 800, size, o.ls ?? -size * .018);
  const tot = g.measureText(s).width, x0 = o.al === 'c' ? x - tot / 2 : o.al === 'r' ? x - tot : x;
  if (o.bg) { g.fillStyle = o.bg; g.fillRect(x0 - size * .6, y - size * 1.05, tot + size * 1.2, size * 1.45); }
  g.beginPath(); g.rect(0, y - size * 1.25, W, size * 1.56); g.clip();
  g.fillStyle = o.c || '#fffdf7'; g.globalAlpha = 1 - out;
  if (!o.flat) { g.shadowColor = 'rgba(12,38,78,.55)'; g.shadowBlur = size * .2; g.shadowOffsetY = size * .04; }
  [...s].forEach((ch, i) => {
    const v = u - i * step; if (v < 0) return;
    const off = v < .26 ? size * 1.5 * (1 - v / .26) ** 2 : -Math.sin((v - .26) * 15) * Math.exp(-(v - .26) * 9) * size * .13;
    g.fillText(ch, x0 + g.measureText(s.slice(0, i)).width, y + off + out * size);
  });
  g.restore();
  TX.push({ id, text: s, x0, y0: y - size, x1: x0 + tot, y1: y + size * .25, pass: !!o.pass });
}
export function plate(id, s, x, y, size, t, t0, bg, rot = 0) {   // a flat sign that pops in
  if (t < t0) return; const k = pop(t - t0);
  g.save(); g.translate(x, y); g.rotate(rot * DEG); g.scale(k, k); font(800, size, 0);
  const w = g.measureText(s).width + size * 1.1, h = size * 1.6;
  g.shadowColor = 'rgba(12,38,78,.4)'; g.shadowBlur = 24; g.shadowOffsetY = 8; g.fillStyle = bg;
  g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, size * .22); g.fill(); g.shadowColor = 'transparent';
  g.fillStyle = P.C.ink; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, 0, size * .06); g.restore();
  TX.push({ id, text: s, x0: x - w / 2, y0: y - h / 2, x1: x + w / 2, y1: y + h / 2 });
}

// sets: each shot has its own piece of the street; only one is visible at a time
const sets = [];
export const set = (...k) => { const s = P.group(...k); s.visible = false; scene.add(s); sets.push(s); return s; };
export const use = s => sets.forEach(x => { x.visible = x === s; });
export function street(L, gap = 2.9) {
  const s = set(P.ground(P.streetKind(L), L + 1.5, 5)), n = Math.floor(L / gap); s.houses = []; s.carts = []; s.trees = []; s.front = [];
  for (let i = -n; i <= n; i++) {
    const h = P.house(i + 20), c = P.cart(), t = P.tree(i + 20);
    h.position.set(i * gap, 0, -2.9); c.position.set(i * gap + .95, 0, .35); t.position.set(i * gap - gap / 2 + .15, 0, -1.8);
    s.add(h, c, t); s.houses.push(h); s.carts.push(c); s.trees.push(t);
    if (i % 2 === 0) { const b = P.tree(i + 31); b.position.set(i * gap + .6, 0, 4); b.scale.multiplyScalar(.75); s.add(b); s.front.push(b); }
  }
  return s;
}
export const tex = async f => { const x = await new THREE.TextureLoader().loadAsync(f); x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 8; return x; };

export function run({ dur, go }) {
  window.DUR = dur;
  window.render = t => { t = Math.min(t, dur - 1e-4); g.clearRect(0, 0, W, H); TX = []; sky(0); post.comp.time.value = t; go(t); post.composer.render(); };
  window.TEXTS = t => { g.clearRect(0, 0, W, H); TX = []; go(Math.min(t, dur - 1e-4)); return TX; };
  if (Q.get('textonly')) window.render = t => window.TEXTS(t);   // for readcheck: skip the drawing
  window.render(0); window.READY = true;
}
