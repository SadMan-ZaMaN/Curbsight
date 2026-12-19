// Scene 1, the paper tag (5 s): a hand ticks three boxes on the real paper tag
import * as THREE from 'three';
import { seg, eio, lerp } from '/core/lib.js';
import { DEG, street, use, view, tex } from './kit.js';
import * as P from './props.js';
const { group, box, cyl, mesh } = P;

const R = street(13); R.front.forEach(b => { b.visible = false; });
const page = (await tex('img/paper-tag.png')).image, PW = 2.8, PH = PW * page.height / page.width;
const cv = document.createElement('canvas'); cv.width = page.width; cv.height = page.height;
const c2 = cv.getContext('2d'), sheet = new THREE.CanvasTexture(cv); sheet.colorSpace = THREE.SRGBColorSpace; sheet.anisotropy = 8;
const paper = mesh(new THREE.PlaneGeometry(PW, PH), new THREE.MeshBasicMaterial({ map: sheet, color: '#e6e6e6' }), [0, 0, .07]); paper.receiveShadow = false;
const board = group(box(PW + .28, PH + .3, .1, '#a9713f'), paper, box(.9, .2, .16, '#b9c0c9', [0, PH / 2 + .05, .08]), box(.4, .12, .2, '#8d96a1', [0, PH / 2 + .18, .08]));
// the hand: pen tip at the origin
const tip = cyl(.045, 0, .14, 6, '#141414', [0, .07, 0]), pen = cyl(.055, .055, 1.15, 6, '#d3271c', [0, .7, 0]);
const fist = mesh(new THREE.IcosahedronGeometry(.27, 1), '#c99372', [.05, .52, -.02]), thumb = mesh(new THREE.IcosahedronGeometry(.13, 0), '#c99372', [-.1, .38, .12]), sleeve = cyl(.2, .25, 1.5, 6, P.C.tag, [.75, .12, .42]), band = cyl(.235, .24, .14, 6, '#f3f6f8', [.62, .2, .36]);
fist.scale.set(1.1, .9, .9); sleeve.rotation.z = band.rotation.z = 1.05; sleeve.rotation.y = band.rotation.y = -.35; const hand = group(tip, pen, fist, thumb, sleeve, band); hand.rotation.set(.5, 0, -.5); board.add(hand); R.add(board);
// the tick boxes, as shares of the page (measured on the printed tag)
const marks = [[.0628, .2318, .55], [.0628, .508, 1.95], [.0628, .711, 3.3]], T = .42;
const pts = [[-.013, .001], [-.002, .0105], [.020, -.0125]];
const along = k => k < .35 ? [lerp(pts[0][0], pts[1][0], k / .35), lerp(pts[0][1], pts[1][1], k / .35)] : [lerp(pts[1][0], pts[2][0], (k - .35) / .65), lerp(pts[1][1], pts[2][1], (k - .35) / .65)];
const AZ = 10, EL = 18;
function go(t) {
  use(R); c2.drawImage(page, 0, 0); c2.strokeStyle = '#1f3fb0'; c2.lineWidth = cv.width * .0075; c2.lineCap = c2.lineJoin = 'round';
  let at = [.3, .33], lift = .5;
  marks.forEach(([x, y, t0], i) => {
    const k = seg(t, t0, t0 + T); if (k > 0) { c2.beginPath(); for (let j = 0; j <= 20; j++) { const [dx, dy] = along(k * j / 20); c2.lineTo((x + dx) * cv.width, (y + dy) * cv.height); } c2.stroke(); }
    const from = i ? [marks[i - 1][0] + .02, marks[i - 1][1] - .0125] : [.3, .33], m = eio(seg(t, t0 - .55, t0)), p0 = [x + pts[0][0], y + pts[0][1]];
    if (t >= t0 - .55) { if (k < 1) { const a = k > 0 ? along(k) : null; at = a ? [x + a[0], y + a[1]] : [lerp(from[0], p0[0], m), lerp(from[1], p0[1], m)]; lift = k > 0 ? 0 : Math.sin(m * Math.PI) * .16 + (i ? 0 : .5 * (1 - m)); } else { at = [x + .02, y - .0125]; lift = .05; } }
  });
  const end = eio(seg(t, 3.95, 4.6)); at = [at[0] + end * .75, at[1] + end * .1]; lift += end * .5; sheet.needsUpdate = true;
  hand.position.set((at[0] - .5) * PW, (.5 - at[1]) * PH, .08 + lift);
  const f = eio(seg(t, 0, 1)) , y = lerp(1.15, -.55, eio(seg(t, 1.0, 3.5))), out = eio(seg(t, 3.9, 5));
  board.position.set(.2, 3.1, 2.6); board.rotation.set(-EL * DEG, AZ * DEG, .02, 'YXZ');
  view([.2 + lerp(.1, 0, f) - .35 * (1 - out), 3.1 + lerp(y, 0, out), 2.6], AZ, EL, lerp(lerp(3.2, 2.75, f), 5.1, out));
}
export default { dur: 5, go };
