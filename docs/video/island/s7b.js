// Scene 7, the notice (5 s): the lid closes, the real notice goes on the cart
import * as THREE from 'three';
import { seg, eio, eo, lerp } from '/core/lib.js';
import { W, street, use, view, pop, walk, text, tex } from './kit.js';
import * as P from './props.js';
const { box, mesh, group } = P;

const R = street(10), cart = R.carts[3], man = P.inspector(), { x: cx, z: cz } = cart.position; R.front.forEach(b => { b.visible = false; }); R.add(man);
['bag', 'bottle', 'can'].forEach((n, i) => { const o = P.ITEM[n](); o.position.set([0, -.2, .2][i], .86, [0, .12, .1][i]); o.scale.setScalar(.75); cart.add(o); o.name = 'in'; });
const t0 = await tex('img/notice.png'), NW = .6, NH = NW * t0.image.height / t0.image.width;
const face = mesh(new THREE.PlaneGeometry(NW, NH), new THREE.MeshBasicMaterial({ map: t0, color: '#ececec' }), [0, 0, .008]); face.castShadow = face.receiveShadow = false;
const notice = group(box(NW, NH, .012, '#f6f4ee'), face), tapes = [-1, 1].map(s => { const b = box(.16, .06, .012, P.C.tag, [s * NW * .46, NH * .47, .016]); b.rotation.z = -s * .7; notice.add(b); return b; });
notice.rotation.order = 'YXZ'; R.add(notice);
function go(t) {
  use(R);
  const shut = seg(t, .35, .85), bounce = t > .85 ? Math.abs(Math.sin((t - .85) * 13)) * Math.exp(-(t - .85) * 8) * .22 : 0; cart.lid.rotation.x = lerp(-1.75, 0, shut * shut) - bounce;
  cart.children.forEach(o => { if (o.name === 'in') o.visible = t < .84; });
  const k = eio(seg(t, 1.25, 1.95)), hit = t > 1.95 ? Math.exp(-(t - 1.95) * 10) * Math.sin((t - 1.95) * 30) * .03 : 0;
  notice.visible = t > 1.2; notice.position.set(lerp(cx + .75, cx, k), lerp(1.0, .6, k) + Math.sin(k * Math.PI) * .16, cz + lerp(.75, .395, k)); notice.rotation.set(lerp(-.3, .085, k), lerp(.5, 0, k), lerp(-.35, -.02, k) + hit); notice.scale.setScalar(lerp(.8, 1, k));
  tapes.forEach((b, i) => { const a = t - 2.15 - i * .22; b.visible = a > 0; b.scale.setScalar(pop(a)); });
  const away = eio(seg(t, 2.75, 3.6)); man.position.set(cx + .95 + away * 1.1, Math.abs(Math.sin(away * Math.PI * 3)) * .08, cz + .35); man.rotation.y = lerp(-1.1, 1.4, seg(t, 2.65, 2.85)); walk(man, t, away > 0 && away < 1 ? 1 : 0);
  if (away === 0) man.arms[0].rotation.x = man.arms[1].rotation.x = t < 1 ? -1.9 * (1 - seg(t, .85, 1.1)) : -1.5 * Math.min(1, seg(t, 1.15, 1.35));
  const z = eio(seg(t, 2.5, 4)); view([cx + lerp(.28, 0, z), lerp(1.0, .63, z), cz], lerp(16, 5, z), lerp(20, 12, z), lerp(2.9, 1.3, z));
  text('cr', 'Photo on the notice: TACO dataset (Proença & Simões), CC BY 4.0', W / 2, 1064, 22, t, .02, 99, { al: 'c', w: 600, step: 0, pass: 1, ls: 0, flat: 1, bg: 'rgba(15,44,82,.82)' });
}
export default { dur: 5, go };
