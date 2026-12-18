// ?s=s2|s3|s4|s6|s7 picks the scene
import { Q, run } from './kit.js';
await document.fonts.load('800 80px PS', 'Curb'); await document.fonts.ready;
run((await import(`./${Q.get('s') || 's2'}.js`)).default);
