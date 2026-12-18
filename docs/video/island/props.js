// Every object on the street, made from flat-shaded primitives
import * as THREE from 'three';
import { hash, TAU } from '/core/lib.js';

export const C = { blue: '#2468bd', lid: '#174a8c', tag: '#ffd400', red: '#d3271c', ink: '#141414', white: '#f6f4ee', road: '#7d8794', pave: '#d6d3ca', grass: '#8cc56b', grass2: '#79b65c', earth: '#b98f66' };
const cache = new Map();
export const mat = (c, o = {}) => {
  const k = c + JSON.stringify(o);
  if (!cache.has(k)) cache.set(k, new THREE.MeshStandardMaterial({ color: c, flatShading: true, roughness: .88, ...o }));
  return cache.get(k);
};
export const mesh = (g, m, p = [0, 0, 0]) => { const x = new THREE.Mesh(g, typeof m === 'string' ? mat(m) : m); x.castShadow = x.receiveShadow = true; x.position.set(...p); return x; };
export const box = (w, h, d, m, p) => mesh(new THREE.BoxGeometry(w, h, d), m, p);
export const cyl = (a, b, h, n, m, p) => mesh(new THREE.CylinderGeometry(a, b, h, n), m, p);
export const group = (...kids) => { const g = new THREE.Group(); kids.forEach(k => g.add(k)); return g; };

// ground: hex tiles; kind(x,z) gives the colour, or null for no tile. Earth hangs below, like a floating island
export function ground(kind, X, Z, r = .5, height = () => 0) {
  const pts = [], w = Math.sqrt(3) * r;
  for (let j = -Math.ceil(Z / (1.5 * r)); j <= Z / (1.5 * r); j++) for (let i = -Math.ceil(X / w); i <= X / w; i++) {
    const x = (i + (j & 1) * .5) * w, z = j * 1.5 * r, c = kind(x, z);
    if (c) pts.push([x, z, c, hash(i * 13.7 + j * 7.3)]);
  }
  const cap = new THREE.InstancedMesh(new THREE.CylinderGeometry(r * .965, r * .965, .16, 6), new THREE.MeshStandardMaterial({ flatShading: true, roughness: .9 }), pts.length);
  const side = new THREE.InstancedMesh(new THREE.CylinderGeometry(r * .95, r * .8, 1, 6), new THREE.MeshStandardMaterial({ color: C.earth, flatShading: true, roughness: .9 }), pts.length);
  const m = new THREE.Matrix4(), col = new THREE.Color();
  pts.forEach(([x, z, c, h], i) => {
    const y = height(x, z), len = .9 + h * .9 + y;
    cap.setMatrixAt(i, m.makeTranslation(x, y - .08, z));
    side.setMatrixAt(i, m.makeScale(1, len, 1).setPosition(x, y - .17 - len / 2, z));
    col.set(c); col.multiplyScalar(.95 + h * .1); cap.setColorAt(i, col);
  });
  cap.castShadow = cap.receiveShadow = side.receiveShadow = true;
  cap.frustumCulled = side.frustumCulled = false;
  return group(cap, side);
}
const lawn = (x, z) => hash(Math.round(x * 5 + z * 31)) > .5 ? C.grass : C.grass2;
export const streetKind = L => (x, z) => Math.abs(x) > L + hash(Math.round(z * 3)) * .8 || z < -4.6 || z > 4.4 ? null
  : z > 1.1 && z < 3.5 ? C.road : z > -.7 && z <= 1.1 ? C.pave : lawn(x, z);
export const oval = (a, b) => (x, z) => (x / a) ** 2 + (z / b) ** 2 < 1 + hash(x * 9 + z * 4) * .12 ? lawn(x, z) : null;

export function house(i) {
  const wall = ['#fbf1e2', '#f3bfa9', '#b7dccc', '#f5dc92', '#dcc7ea'][i % 5], roof = ['#cf5f46', '#4a6f9e', '#7a5f95', '#3f8a80', '#c47a42'][i % 5];
  const g = group(box(1.7, 1.5, 1.4, wall, [0, .75, 0]), box(.36, .74, .06, '#7d5436', [-.4, .37, .72]));
  g.win = new THREE.MeshStandardMaterial({ color: '#51627c', emissive: '#ffb34d', emissiveIntensity: 0, flatShading: true });
  [[.36, .72], [.36, 1.22], [-.4, 1.12]].forEach(([x, y]) => g.add(box(.36, .3, .05, g.win, [x, y, .72])));
  const r = cyl(0, 1.42, .85, 4, roof, [0, 1.92, 0]); r.geometry.rotateY(Math.PI / 4); r.scale.set(1, 1, .84);
  g.add(r, box(.2, .55, .2, '#a9705f', [.45, 2.1, -.1]));
  return g;
}
export function tree(i) {
  const g = group(cyl(.07, .1, .5, 5, '#8a5a3c', [0, .25, 0]));
  if (i % 2) [0, 1, 2].forEach(j => g.add(cyl(0, .5 - j * .11, .6, 6, '#4b9460', [0, .7 + j * .34, 0])));
  else g.add(mesh(new THREE.IcosahedronGeometry(.5, 0), '#74b85e', [0, .88, 0]));
  g.scale.setScalar(.8 + hash(i * 3.1) * .5);
  return g;
}

export function cart() {
  const g = new THREE.Group(), b = cyl(.53, .41, .95, 4, C.blue, [0, .6, 0]); b.geometry.rotateY(Math.PI / 4);
  g.add(b, box(.78, .07, .78, C.lid, [0, 1.07, 0]), box(.36, .2, .02, '#eaf2fb', [0, .68, .345]));
  for (const s of [-1, 1]) { const w = cyl(.13, .13, .08, 8, '#26282c', [s * .3, .13, -.28]); w.rotation.z = Math.PI / 2; g.add(w); }
  g.lid = group(box(.86, .07, .86, C.lid, [0, 0, .4]), box(.5, .06, .1, C.lid, [0, .02, .85])); g.lid.position.set(0, 1.13, -.4); g.add(g.lid);
  g.tag = tag(); g.tag.scale.setScalar(.42); g.tag.position.set(.02, .68, .43); g.tag.rotation.x = -.06; g.tag.visible = false; g.add(g.tag);
  return g;
}
export function tag() {   // paper door-hanger: hole, heading bar, lines
  const s = new THREE.Shape(); s.moveTo(-.5, -.8); s.lineTo(.5, -.8); s.lineTo(.5, .62); s.lineTo(.32, .8); s.lineTo(-.32, .8); s.lineTo(-.5, .62); s.closePath();
  const h = new THREE.Path(); h.absarc(0, .6, .1, 0, TAU, true); s.holes.push(h);
  const geo = new THREE.ExtrudeGeometry(s, { depth: .05, bevelEnabled: false, curveSegments: 8 }); geo.translate(0, 0, -.025);
  const g = group(mesh(geo, C.tag), box(.62, .12, .02, C.ink, [0, .3, .035]));
  [.06, -.12, -.3].forEach((y, i) => g.add(box(i === 2 ? .4 : .62, .05, .02, '#8a7400', [i === 2 ? -.11 : 0, y, .035])));
  return g;
}
function rounded(w, h, r) {
  const s = new THREE.Shape(), q = Math.PI / 2; s.moveTo(-w / 2 + r, -h / 2);
  s.absarc(w / 2 - r, -h / 2 + r, r, -q, 0); s.absarc(w / 2 - r, h / 2 - r, r, 0, q); s.absarc(-w / 2 + r, h / 2 - r, r, q, 2 * q); s.absarc(-w / 2 + r, -h / 2 + r, r, 2 * q, 3 * q);
  return s;
}
export function phone(tex, H = 1.9) {   // 1 unit wide; the screen is a real screenshot (1170x2532), cut at the bottom
  const b = new THREE.ExtrudeGeometry(rounded(1, H, .13), { depth: .09, bevelEnabled: false, curveSegments: 6 }); b.translate(0, 0, -.045);
  const sw = .92, sh = H - .08, sg = new THREE.ShapeGeometry(rounded(sw, sh, .1), 8), p = sg.attributes.position, uv = sg.attributes.uv, cut = (sh / sw) / (2532 / 1170);
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / sw + .5, 1 - cut * (.5 - p.getY(i) / sh));
  const scr = new THREE.Mesh(sg, new THREE.MeshBasicMaterial({ map: tex, color: '#e4e4e4' })); scr.position.z = .05;
  return group(mesh(b, '#1b1d22'), scr);
}

export const ITEM = {
  can: () => group(cyl(.2, .2, .56, 10, '#dde2e7', [0, .28, 0]), cyl(.207, .207, .3, 10, '#4aa39a', [0, .28, 0])),
  bottle: () => group(cyl(.19, .19, .48, 8, '#8fc7ea', [0, .24, 0]), cyl(.07, .19, .18, 8, '#8fc7ea', [0, .57, 0]), cyl(.08, .08, .09, 8, '#f6f4ee', [0, .7, 0])),
  bag: () => {
    const b = mesh(new THREE.IcosahedronGeometry(.36, 0), '#ffffff', [0, .31, 0]); b.scale.set(1, .86, .9);
    const a = cyl(.17, .05, .26, 5, '#ffffff', [-.07, .7, 0]), c = cyl(.15, .05, .24, 5, '#ffffff', [.1, .69, 0]); a.rotation.z = .35; c.rotation.z = -.4;
    return group(b, a, c);
  },
  carton: () => { const g = group(box(.58, .46, .46, '#c99a66', [0, .23, 0]), box(.1, .47, .47, '#e3c08d', [0, .232, 0])); g.rotation.y = .4; return g; },
  paper: () => { const g = new THREE.Group(); for (let i = 0; i < 5; i++) { const s = box(.5, .07, .64, i % 2 ? '#f6f4ee' : '#cfd6dc', [0, .04 + i * .08, 0]); s.rotation.y = hash(i) * .4 - .2; g.add(s); } return g; },
};
export function truck() {
  const g = group(box(2.5, 1.35, 1.2, '#eef2f5', [-.45, 1.12, 0]), box(2.52, .22, 1.22, C.blue, [-.45, .75, 0]), box(.95, 1.05, 1.16, C.blue, [1.4, .92, 0]),
    box(.05, .42, .95, '#33475f', [1.88, 1.12, 0]), box(.5, .4, 1.18, '#33475f', [1.5, 1.12, 0]), box(3.7, .16, 1, '#3b4048', [.05, .38, 0]));
  g.wheels = [];
  for (const x of [-1.2, -.5, 1.35]) for (const z of [-.5, .5]) { const w = cyl(.31, .31, .22, 8, '#26282c', [x, .31, z]); w.geometry.rotateX(Math.PI / 2); g.add(w); g.wheels.push(w); }
  return g;
}
export function inspector() {
  const g = new THREE.Group();
  g.legs = [-1, 1].map(s => { const l = group(box(.15, .42, .17, '#27364c', [0, -.21, 0])); l.position.set(s * .1, .42, 0); g.add(l); return l; });
  g.add(cyl(.2, .25, .52, 6, C.tag, [0, .67, 0]), cyl(.232, .24, .07, 6, '#f3f6f8', [0, .58, 0]), mesh(new THREE.IcosahedronGeometry(.19, 1), '#c99372', [0, 1.1, 0]), cyl(.12, .2, .13, 6, C.blue, [0, 1.25, 0]), box(.22, .035, .2, C.blue, [0, 1.2, .18]));
  g.arms = [-1, 1].map(s => { const a = group(box(.1, .38, .11, '#e8bf00', [0, -.17, 0])); a.position.set(s * .27, .86, 0); g.add(a); return a; });
  return g;
}
export function flame(i) {
  const e = (c, k) => new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: k, flatShading: true });
  const g = group(cyl(0, .26, .8, 5, e('#d3271c', .7), [0, .4, 0]), cyl(0, .16, .5, 5, e('#ff8a1f', .8), [.05, .28, .12])); g.rotation.y = i;
  return g;
}
