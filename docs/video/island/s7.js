// Scene 7, end card (7 s): the same street at dusk, a tag on every cart
import { seg, ss, eio, clamp, lerp } from '/core/lib.js';
import { W, street, use, sky, view, pop, walk, text, widthOf } from './kit.js';
import * as P from './props.js';

const R = street(13), truck = P.truck(), man = P.inspector(); truck.position.z = 2.3; R.add(truck, man);
function go(t) {
  use(R); sky(lerp(.35, 1, ss(seg(t, 0, 2.6)))); view([lerp(.4, 0, t / 7), 2.6, 0], lerp(33, 27, t / 7), 25, lerp(9.2, 10.4, eio(t / 7)));
  truck.position.x = lerp(-4, 14, t / 7); truck.wheels.forEach(w => { w.rotation.z = -t * 8; });
  man.position.set(lerp(-1.2, 1, t / 7), Math.abs(Math.sin(t * 7)) * .07, 1); man.rotation.y = Math.PI / 2; walk(man, t * .5, 1);
  R.houses.forEach((h, i) => { h.win.emissiveIntensity = 2.1 * clamp(pop(t - .5 - ((i * 4) % 9) * .22)); });
  R.carts.forEach((c, i) => { const k = t - .3 - i * .2; c.tag.visible = k > 0; c.tag.scale.setScalar(.5 * pop(k)); });
  text('a', 'Curb', 110, 215, 190, t, .3); text('b', 'Sight', 110 + widthOf('Curb', 190), 215, 190, t, .45, 99, { c: P.C.tag });
  text('c', 'Tags that name the item work.', 1060, 130, 50, t, .9, 99, { w: 700 }); text('d', 'Now they take one photo.', 1060, 200, 50, t, 1.3, 99, { w: 700, c: P.C.tag });
  text('e', 'curbsight.onrender.com', 110, 1025, 46, t, 1.9, 99, { w: 700, ls: 0 }); text('f', 'github.com/SadMan-ZaMaN/Curbsight', W - 110, 1025, 46, t, 2.2, 99, { w: 700, al: 'r', ls: 0 });
}
export default { dur: 7, go };
