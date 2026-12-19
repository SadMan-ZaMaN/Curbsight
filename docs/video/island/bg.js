// Backdrop for the app recordings: the street low in the frame, clear sky for words and the phone
import { street, use, view } from './kit.js';
const R = street(13); R.front.forEach(b => { b.visible = false; });
export default { dur: 1, go: () => { use(R); view([.4, 4.1, 0], 12, 22, 12.6); } };
