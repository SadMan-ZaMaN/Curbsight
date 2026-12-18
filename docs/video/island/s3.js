// Scene 3, the idea (8 s): the paper tag flips and is a phone showing the real app
import { seg, eio, lerp } from '/core/lib.js';
import { DEG, street, use, view, text, widthOf, tex } from './kit.js';
import * as P from './props.js';

const R = street(10), cart = R.carts[3], phone = P.phone(await tex('img/boise.png')), tag = P.tag(), fly = P.group(tag, phone);
R.add(fly); R.front.forEach(b => { b.visible = false; }); phone.rotation.y = Math.PI;
const { x: cx, z: cz } = cart.position, AZ = 18, EL = 17;
function go(t) {
  use(R);
  const z = eio(seg(t, 1.4, 3)), spin = z * 3 * Math.PI, back = Math.cos(spin) < 0, after = seg(t, 3, 3.7);
  view([cx + z * 1.35, lerp(.85, 1.75, z), cz], AZ, EL, lerp(3.3, 5.6, z));
  // everything right of the cart sinks to leave room for the name
  [...R.houses, ...R.trees, ...R.carts].forEach(o => { const k = o.position.x - cx; if (o !== cart && k > .6) { const d = eio(seg(t, 1.5 + k * .05, 2.6 + k * .05)); o.position.y = -3.4 * d; o.visible = d < 1; } });
  tag.visible = !back; phone.visible = back;
  fly.position.set(cx + .05 * z, lerp(.72, 1.85, z) + Math.sin(z * Math.PI) * .5 + (t > 3 ? Math.sin((t - 3) * 1.6) * .035 : 0), cz + lerp(.47, 1.6, z));
  fly.scale.setScalar(lerp(.55, 2.05, z) * (1 + .05 * Math.sin(after * Math.PI * 2) * (1 - after)));
  fly.rotation.set((back ? 1 : -1) * EL * DEG * z, AZ * DEG * z + spin, t < 1.4 ? Math.sin(t * 7) * Math.exp(-t * 1.6) * .3 : 0, 'YXZ');
  text('a', 'Curb', 960, 400, 180, t, 3); text('b', 'Sight', 960 + widthOf('Curb', 180), 400, 180, t, 3.15, 99, { c: P.C.tag });
  text('c', 'The tag writes itself', 968, 505, 62, t, 3.8, 99, { w: 700 }); text('d', 'from one photo.', 968, 582, 62, t, 4.2, 99, { w: 700 });
}
export default { dur: 8, go };
