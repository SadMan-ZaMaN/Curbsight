// Scene 6, the honest part (25 s): three scores on one scale, a person confirms, $0
import * as THREE from 'three';
import { seg, eio, eo, lerp, hash } from '/core/lib.js';
import { W, DEG, set, use, view, at, pop, dropIn, walk, text, plate, tex } from './kit.js';
import * as P from './props.js';
const { C, group, box, cyl } = P, K = 4.6;   // K: height of a perfect 1.0

const A = set(P.ground(P.oval(8.2, 3.3), 9, 5));
const scores = [[-4.6, .02, 3.1, 'First model', '#f6f4ee'], [0, .63, 8.9, '+ real bin footage', '#a9cdef'], [4.6, .78, 10.6, '+ larger model', C.tag]].map(([x, v, t0, name, c]) => {
  const n = Math.max(1, Math.ceil(v / .06)), h = v / n * K, dark = '#' + new THREE.Color(c).multiplyScalar(.88).getHexString(), discs = [];
  for (let i = 0; i < n; i++) { const d = cyl(1.15, 1.15, h * .93, 6, i % 2 ? dark : c); d.position.x = x; d.userData = { y: h * (i + .5), t: t0 + i * .08 }; A.add(d); discs.push(d); }
  return { x, v, t0, name, discs, end: t0 + n * .08 + .25 };
});
[[-6.4, .9], [-3.1, 1.5], [-6.2, -.9]].forEach(([x, z], i) => { const b = P.ITEM.bag(); b.position.set(x, 0, z); b.rotation.y = i * 2; b.scale.setScalar(1.1 - i * .1); A.add(b); });
[1.75, 6.5].forEach(x => { const c = P.cart(), b = P.ITEM.bag(); c.position.set(x, 0, .9); c.lid.rotation.x = -1.8; b.position.y = .98; c.add(b); A.add(c); });

const B = set(P.ground(P.oval(6, 3), 7, 4)), phone = P.phone(await tex('img/boise.png'), 1.72), man = P.inspector(), disc = cyl(1.15, 1.15, .28, 6, C.tag), tick = group(disc);
disc.geometry.rotateX(Math.PI / 2); man.scale.setScalar(1.9);
[[.62, -.32, -.14, .78], [1.16, .2, .06, -.66]].forEach(([h, x, y, r]) => { const b = box(.24, h, .14, C.ink, [x, y, .2]); b.rotation.z = r; tick.add(b); });
B.add(phone, man, tick); [[-4.8, -1], [4.9, -.8], [4.3, -1.7]].forEach(([x, z], i) => { const r = P.tree(i); r.position.set(x, 0, z); B.add(r); });

const Z = set(P.ground(P.oval(6.2, 2.9), 7, 4)), bits = [];
['..#..|.####|#.#..|.###.|..#.#|####.|..#..', '.###.|#...#|#...#|#...#|#...#|#...#|.###.'].forEach((glyph, k) => glyph.split('|').forEach((row, y) => [...row].forEach((ch, x) => {
  if (ch !== '#') return; const b = box(.53, .53, .6, (x + y) % 2 ? '#ffd400' : '#ffe04a');
  b.position.x = (x - 2) * .55 + (k ? 1.85 : -1.85); b.userData = { y: (6 - y) * .55 + .28, t: (6 - y) * .075 + hash(x * 7 + y * 3 + k) * .06 + k * .12 }; Z.add(b); bits.push(b);
})));

function go(t) {
  if (t < 14) {
    use(A); view([lerp(-.5, .2, eio(t / 14)), 2.45, 0], lerp(-7, 8, t / 14), 17, lerp(8.5, 9.6, eio(seg(t, 2, 12))));
    scores.forEach((o, j) => {
      o.discs.forEach(d => dropIn(d, t - d.userData.t, d.userData.y, 5));
      const [x, y] = at(o.x, o.v * K, 0), [lx, ly] = at(o.x, 0, 1.2);
      text('v' + j, o.v.toFixed(2), x, y - 62, 112, t, o.end, 14, { al: 'c', hold: 1, c: j === 2 ? C.tag : '#fffdf7' });
      text('l' + j, o.name, lx, ly + 118, 46, t, o.t0, 14, { al: 'c', hold: 1 });
    });
    text('h', 'Finding plastic bags in real bin footage', 90, 125, 70, t, .3, 14, { hold: 1 });
    text('h2', 'that the model never trained on · mAP50, 1.0 is perfect', 92, 182, 38, t, .9, 14, { w: 600, hold: 1 });
    text('gr', 'It knew bags on grass, not in bins', 92, 262, 50, t, 4.3, 8.7, { c: C.tag });
  } else if (t < 20.4) {
    const u = t - 14, az = lerp(14, 5, u / 6.4), a = seg(u, 2.4, 3.5); use(B); view([.15, 2.3, 0], az, 18, lerp(8.1, 7.6, eio(u / 6.4)));
    dropIn(phone, u - .1, 2, 6); phone.scale.multiplyScalar(2.2); phone.position.x = -2.3; phone.rotation.set(-18 * DEG, az * DEG, 0, 'YXZ');
    man.visible = u > 2.4; man.position.set(lerp(5.2, .25, eio(a)), Math.abs(Math.sin(a * Math.PI * 4)) * .2, .9); man.rotation.y = lerp(-1.5, .1, seg(u, 3.3, 3.7)); walk(man, u, a < 1 ? 1 : 0);
    if (a >= 1) man.arms[1].rotation.x = -2.4 * pop(u - 3.6);
    tick.visible = u > 3.9; tick.position.set(2.85, 2.1, .4); tick.scale.setScalar(pop(u - 3.9)); tick.rotation.set(-18 * DEG, az * DEG + (1 - eo(seg(u, 3.9, 4.5))) * 4, 0, 'YXZ');
    text('w', 'Still weak on phone photos.', W / 2, 150, 92, t, 14.02, 17.1, { al: 'c' }); text('p', 'A person confirms every notice.', W / 2, 150, 92, t, 17.08, 20.4, { al: 'c', c: C.tag, hold: 1 });
  } else {
    const u = t - 20.4; use(Z); view([0, 1.75, 0], lerp(20, 6, eio(u / 4.6)), 20, 7.4); bits.forEach(b => dropIn(b, u - .05 - b.userData.t, b.userData.y, 6));
    ['Open-source models', 'A free GPU', 'Free hosting'].forEach((s, i) => plate('z' + i, s, [480, 985, 1430][i], 985, 50, t, 21.3 + i * .25, '#fffdf7'));
  }
}
export default { dur: 25, go };
