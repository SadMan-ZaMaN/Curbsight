// Scene 4, the city switch (11 s): the app's real screens, one photo, two sets of rules
import { eio, lerp } from '/core/lib.js';
import { W, DEG, set, use, view, at, pop, dropIn, text, plate, tex } from './kit.js';
import * as P from './props.js';

const land = P.oval(3.6, 2.9);
const height = (x, z) => x > 0 ? Math.max(0, Math.round((2.6 - Math.hypot(x - 6.6, z + 1.4)) * 2) * .32) : 0;
const A = set(P.ground((x, z) => land(x + 4.4, z) || land(x - 4.4, z), 9, 4, .5, height));
const phones = [await tex('img/boise.png'), await tex('img/sf.png')].map(x => { const p = P.phone(x, 1.72); A.add(p); return p; });
[[-7.1, -1], [-6.7, .5], [-2.1, -1.4], [-5.9, -2]].forEach(([x, z], i) => { const r = P.tree(i * 2 + 1); r.position.set(x, 0, z); A.add(r); });
const homes = [[-1.95, .3, 1, .7], [6.5, -1.6, 3, .62], [7.3, .1, 1, .62], [1.95, -.4, 4, .62]];
homes.forEach(([x, z, i, k]) => { const h = P.house(i); h.scale.set(k, k * 1.25, k); h.position.set(x, height(x, z), z); A.add(h); });
const carts = [-6.5, 6.6].map(x => { const c = P.cart(); c.position.set(x, 0, 1.5); A.add(c); return c; });
const EL = 20, PH = 2.75;
function go(t) {
  const az = lerp(-3, 3, t / 11); use(A); view([0, 2.05, 0], az, EL, lerp(8.5, 8.1, eio(t / 11)));
  phones.forEach((p, i) => { dropIn(p, t - .4 - i * .3, 2.45, 7); p.scale.multiplyScalar(PH); p.position.x = i ? 4.4 : -4.4; p.position.z = .2; p.rotation.set(-EL * DEG, az * DEG, 0, 'YXZ'); });
  carts[0].tag.visible = t > 5; carts[0].tag.scale.setScalar(.5 * pop(t - 5));
  text('a', 'Same photo.', 235, 125, 92, t, 1); text('b', 'Two cities.', 800, 125, 92, t, 1.6, 99, { c: P.C.tag }); text('c', 'Two answers.', 1285, 125, 92, t, 2.2);
  ['Boise', 'San Francisco'].forEach((n, i) => {
    const x = at(i ? 4.4 : -4.4, 0, 1.6)[0];
    text('n' + i, n, x, 980, 60, t, 1.2 + i * .3, 99, { al: 'c' });
    plate('v' + i, i ? 'Nothing wrong found' : '2 wrong items', x, 720, 62, t, i ? 6.6 : 4.6, i ? '#fffdf7' : P.C.tag, -4);
    text('f' + i, i ? 'rules/san_francisco.yaml' : 'rules/boise.yaml', x, 1030, 34, t, 7.4 + i * .2, 99, { al: 'c', w: 600, ls: 0 });
  });
  if (t > .7) text('cr', 'Photo: TACO dataset (Proença & Simões), CC BY 4.0', W / 2, 1066, 24, t, .7, 99, { al: 'c', w: 600, flat: 1, bg: 'rgba(15,44,82,.82)', step: 0, pass: 1, ls: 0 });
}
export default { dur: 11, go };
