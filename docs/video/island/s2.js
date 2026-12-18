// Scene 2, why it matters (23 s)
import * as THREE from 'three';
import { clamp, seg, eio, lerp, hash, TAU } from '/core/lib.js';
import { W, set, use, street, view, at, pop, fall, squash, dropIn, rise, walk, text, plate } from './kit.js';
import * as P from './props.js';
const { C, group, box, cyl, mesh } = P;

// A: five items, one doesn't belong
const A = set(P.ground(P.streetKind(7.4), 9, 5));
[-5.4, -1.8, 1.8, 5.4].forEach((x, i) => { const h = P.house(i); h.position.set(x, 0, -3); A.add(h); });
[-3.6, 0, 3.6].forEach((x, i) => { const r = P.tree(i); r.position.set(x, 0, -2.4); A.add(r); });
[-6, 6].forEach(x => { const c = P.cart(); c.position.set(x, 0, .2); A.add(c); });
const items = ['can', 'bottle', 'bag', 'carton', 'paper'].map((n, i) => {
  const tile = cyl(.78, .78, .5, 6, new THREE.MeshStandardMaterial({ color: '#f2efe6', flatShading: true, roughness: .88 })), it = group(P.ITEM[n]());
  it.children[0].scale.setScalar(1.35); tile.position.set((i - 2) * 1.85, 0, 1.2); it.position.copy(tile.position); A.add(tile, it);
  return { tile, it, bag: n === 'bag' };
});

// B: the sorting belt
const B = set(P.ground(P.oval(6, 3.6), 7, 5)), belt = [];
B.add(box(7.4, .5, 1.5, '#56606d', [-.6, .65, 0])); [-3.6, -1, 1.8].forEach(x => B.add(box(.3, .6, 1.2, '#3b4048', [x, .2, 0])));
for (let i = 0; i < 15; i++) { const s = box(.4, .08, 1.36, i % 2 ? '#2f343b' : '#3d434c'); belt.push(s); B.add(s); }
const rolls = [2.2, 3.5].map(x => {
  const r = new THREE.Group(), c = cyl(.6, .6, 1.5, 8, '#e9a13b'); c.geometry.rotateX(Math.PI / 2); r.add(c);
  for (let k = 0; k < 6; k++) { const a = k * TAU / 6, d = box(.22, .2, 1.52, '#b9741c', [Math.cos(a) * .64, Math.sin(a) * .64, 0]); d.rotation.z = a; r.add(d); }
  r.position.set(x, 1.65, 0); B.add(r); return r;
});
const trash = ['can', 'bottle', 'bag', 'carton'].map(n => { const o = P.ITEM[n](); B.add(o); return o; });
const wraps = [0, 1, 2, 3].map(i => { const w = mesh(new THREE.TorusGeometry(.76 + i * .03, .1, 4, 9), '#ffffff', [2.2 + (i % 2) * 1.3, 1.65, -.5 + i * .33]); w.rotation.z = i; B.add(w); return w; });

// C and F: the street
const R = street(13), truck = P.truck(), man = P.inspector(); truck.position.z = 2.2; R.add(truck, man);
const flames = [0, 1, 2, 3, 4].map(i => { const f = P.flame(i); f.position.set(-1.45 + i * .42, 1.75, (i % 2) * .5 - .25); truck.add(f); return f; });
const smoke = [0, 1, 2, 3, 4, 5, 6].map(() => { const m = mesh(new THREE.IcosahedronGeometry(.3, 0), '#5b6270'); R.add(m); return m; });

// D: two equal towers sink, 0.2 units for each percentage point
const D = set(P.ground(P.oval(7.2, 3.4), 8, 5));
const towers = [[-2.7, 12.9, C.tag], [2.7, 3.4, '#f6f4ee']].map(([x, v, c]) => {
  const body = cyl(1.05, 1.05, 1, 6, '#5f9ad6'), cap = cyl(1.1, 1.1, .14, 6, '#e8f2fb'), gone = mesh(new THREE.CylinderGeometry(1.05, 1.05, 1, 6), new THREE.MeshStandardMaterial({ color: c, transparent: true, opacity: .7, flatShading: true }));
  gone.castShadow = false; [body, cap, gone].forEach(o => { o.position.x = x; D.add(o); });
  const k = P.cart(); k.position.set(x + (x < 0 ? -1.8 : 1.8), 0, 1); k.tag.visible = x < 0; k.tag.scale.setScalar(.55); D.add(k);
  return { x, v, body, cap, gone };
});

// E: the law's three duties
const E = set(P.ground(P.streetKind(7), 8.5, 5)), truck2 = P.truck(); truck2.position.z = 2.2; E.add(truck2);
const duties = [-4.1, 0, 4.1].map((x, i) => {
  const top = new THREE.Group(), p = group(cyl(1.45, 1.45, .5, 6, '#f2efe6', [0, .25, 0]), top); p.position.set(x, 0, -1.2); E.add(p);
  if (i === 0) { const c = P.cart(); c.lid.rotation.x = -1.9; c.scale.setScalar(1.15); top.add(c); }
  if (i === 1) { const h = P.house(1), k = P.tag(); h.scale.setScalar(.92); k.scale.setScalar(.55); k.position.set(.45, .5, 1); top.add(h, k); }
  if (i === 2) for (let j = 0; j < 7; j++) { const s = box(1.25, .13, 1.5, j % 2 ? C.blue : '#f6f4ee', [0, .07 + j * .15, 0]); s.rotation.y = hash(j) * .3 - .15; top.add(s); }
  return { p, top };
});

const white = new THREE.Color('#f2efe6'), yellow = new THREE.Color(C.tag);
function go(t) {
  if (t < 4.5) {
    use(A); view([lerp(-.25, .25, t / 4.5), 2.45, .3], lerp(-6, 5, t / 4.5), 27, lerp(8.9, 8.2, eio(t / 4.5)));
    items.forEach(({ tile, it, bag }, i) => {
      const a = t - .15 - i * .13, b = t - .5 - i * .17, hot = bag ? t - 2.2 : -1, up = hot > 0 ? pop(hot) * .75 : 0;
      tile.position.y = rise(a, 2) + up + .1; tile.visible = a > 0; it.visible = b > 0; it.position.y = .36 + up + fall(b, 6); squash(it, b);
      if (bag) { tile.material.color.lerpColors(white, yellow, seg(hot, 0, .15)); it.rotation.y = hot > 0 ? hot * .9 : 0; }
    });
    text('a1', 'About 1 in 5', W / 2, 168, 150, t, .2, 4.5, { al: 'c', hold: 1 });
    text('a2', "things in a recycling cart doesn't belong", W / 2, 252, 58, t, .3, 4.5, { al: 'c', w: 700, hold: 1 });
  } else if (t < 6.6) {
    const u = t - 4.5, jam = 1, go1 = Math.min(u, jam), j = u > jam ? Math.sin(u * 60) * Math.exp(-(u - jam) * 3) * .07 : 0;
    use(B); view([.6 + j, 1.6, 0], lerp(24, 30, u / 2), 24, lerp(6.7, 5.9, eio(u / 2)));
    belt.forEach((s, i) => s.position.set(-4.1 + ((i * .5 + go1 * 2.6) % 7.4), .93, 0));
    trash.forEach((o, i) => { o.position.set([-3.7, -2.5, -.75, -1.65][i] + go1 * 2.2, .97, i % 2 ? .25 : -.2); if (i === 2) { o.visible = u < jam; o.scale.setScalar(1.35); } });
    rolls.forEach((r, i) => { r.rotation.z = (i ? 1 : -1) * go1 * 4 + j * 2; });
    wraps.forEach((w, i) => { const a = u - jam + .12 - i * .06; w.visible = a > 0; w.scale.setScalar(pop(a)); });
    text('b', 'Bags jam.', W / 2, 190, 130, t, 4.55, 6.6, { al: 'c', step: .01, hold: 1 });
  } else if (t < 8.7) {
    const u = t - 6.6, x = -2.6 + u * 2.3; use(R); man.visible = false; truck.visible = true;
    truck.position.x = x; truck.position.y = Math.abs(Math.sin(u * 17)) * .035; truck.wheels.forEach(w => { w.rotation.z = -u * 7; });
    view([x + .2, 2.5, .8], lerp(20, 15, u / 1.9), 25, lerp(8.6, 7.8, u / 1.9)); R.front.forEach(b => { b.visible = false; });
    flames.forEach((f, i) => { const b = u - .3 - i * .08, k = pop(b); f.visible = b > 0; f.scale.set(k, k * (1 + .3 * Math.sin(u * 19 + i * 2)), k); });
    smoke.forEach((m, i) => { const a = (u * .9 + i / 7) % 1; m.visible = u - a / .9 > .35; m.position.set(x - .8 - a * 1.9, 2.5 + a * 1.7, 2.2 + Math.sin(i) * .3); m.scale.setScalar((.3 + a) * (1 - a * a) * 1.5); });
    text('c', 'Batteries burn.', W / 2, 190, 130, t, 6.65, 8.7, { al: 'c', step: .01, hold: 1 });
  } else if (t < 15.6) {
    const u = t - 8.7; use(D); view([0, 2.15, 0], lerp(-6, 8, u / 6.9), 17, lerp(9.2, 8.6, eio(u / 6.9)));
    towers.forEach((o, i) => {
      const h0 = 3.35, t0 = 1.9 + i * 1.5, k = eio(seg(u, t0, t0 + 1.2)), d = o.v * .2 * k, h = h0 - d + rise(u - .1 - i * .15, 4);
      o.body.visible = o.cap.visible = h > .05; o.body.scale.y = Math.max(.01, h); o.body.position.y = h / 2; o.cap.position.y = h + .07;
      o.gone.visible = d > .16; o.gone.scale.y = Math.max(.001, d - .14); o.gone.position.y = h + .14 + (d - .14) / 2;
      const y = i ? at(o.x, h0 + .5, 0)[1] - 20 : at(o.x, h0 - o.v * .1 + .07, 0)[1] + 34, x = at(o.x, 1, 0)[0], [lx, ly] = at(o.x, 0, 1.7);
      if (k > 0) text('n' + i, '−' + (o.v * k).toFixed(1), x, y, i ? 110 : 88, t, 8.7 + t0, 15.6, { al: 'c', step: 0, c: i ? '#fffdf7' : C.ink, flat: !i, hold: 1 });
      text('l' + i, i ? 'No tags' : 'With tags', lx, ly + 92, 54, t, 9.3 + i * .15, 15.6, { al: 'c', hold: 1 });
    });
    text('d', 'Tags that name the item work', W / 2, 150, 92, t, 8.85, 15.6, { al: 'c', hold: 1 });
    text('ds', 'Fall in contamination, percentage points · Spokane, 2020', W / 2, 1045, 32, t, 9.7, 15.6, { al: 'c', w: 600, flat: 1, bg: 'rgba(15,44,82,.82)', hold: 1, step: 0 });
  } else if (t < 20) {
    const u = t - 15.6; use(E); view([0, 1.65, .2], lerp(6, -5, u / 4.4), 27, 9.9);
    truck2.position.x = lerp(-9, 9, u / 4.4); truck2.wheels.forEach(w => { w.rotation.z = -u * 10; });
    duties.forEach(({ p, top }, i) => {
      const a = u - .45 - i * .55; p.position.y = rise(a, 3); p.visible = a > 0; dropIn(top, a - .2, .5, 4);
      const [x, y] = at(p.position.x, 2.9, -1.2); plate('e' + i, ['Inspect every route', 'Tell the household', 'Keep the records'][i], x, y - 88, 38, t, 15.6 + .7 + i * .55, '#fffdf7');
    });
    text('e', 'California SB 1383: it’s the law', W / 2, 150, 92, t, 15.65, 20, { al: 'c', hold: 1 });
  } else {
    const u = t - 20, step = .62, k = Math.floor(u / step), f = u / step - k, m = eio(seg(f, .25, 1)), x0 = R.carts[2].position.x;
    use(R); truck.visible = false; smoke.forEach(s => { s.visible = false; }); man.visible = true;
    man.position.set(x0 + (k + m) * 2.9, Math.abs(Math.sin(m * Math.PI * 2)) * .16, 1.15); man.rotation.y = lerp(Math.PI, Math.PI / 2, Math.sin(m * Math.PI)); walk(man, u, f > .25 ? 1 : 0);
    R.front.forEach(b => { b.visible = true; }); R.carts.forEach((c, i) => { const s = u - (i - 2) * step; c.lid.rotation.x = -1.5 * Math.sin(clamp((s + .05) / .5) * Math.PI); c.tag.visible = i >= 2 && s > .18; });
    view([lerp(x0 + 1.6, .4, eio(u / 3)), lerp(2, 3, eio(u / 3)), 0], 33, 29, lerp(7.8, 12.5, eio(u / 3)));
    text('f1', 'By eye.', 330, 160, 92, t, 20.05, 23, { hold: 1 }); text('f2', 'On paper.', 680, 160, 92, t, 20.2, 23, { hold: 1 }); text('f3', 'One cart at a time.', 1140, 160, 82, t, 20.4, 23, { hold: 1, c: C.tag });
  }
}
export default { dur: 23, go };
