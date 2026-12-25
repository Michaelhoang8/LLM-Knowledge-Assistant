// Packs the page, the numbers and the lettering into one file: node tide/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const here = (p) => new URL(p, import.meta.url);
const text = (p) => readFileSync(here(p), 'utf8').replaceAll('\r\n', '\n');
const font = (n) => readFileSync(here(`../frontend/src/fonts/${n}.woff2`)).toString('base64');

export function page() {
  const d = JSON.parse(text('results.json')), half = (k) => d.kinds.find((x) => x.key === k).half;
  const part = ([n, went]) => Math.round(100 * went / n), n = (x) => x.toLocaleString('en-CA');
  const put = {
    BLACK: font('Londrina900'), TEXT: font('Text400'), BOLD: font('Text700'), DATA: JSON.stringify(d),
    CODE: (text('tide.js') + text('page/page.js')).replaceAll('export ', ''),
    ALL: n(d.sentences), LEFT: n(d.standing), DATE: half('date'), WORDS: Math.round(half('words') / 12 * 2) / 2, CHECK: n(d.check),
    BUSY: part(d.quiet[0]), QUIET: part(d.quiet[3]), KINDLOW: Math.min(...d.years.map((y) => y.kind)).toFixed(2), KINDHIGH: Math.max(...d.years.map((y) => y.kind)).toFixed(2),
  };
  return text('page/source.html').replace(/@@([A-Z]+)@@/g, (_, k) => { if (!(k in put)) throw new Error(k); return put[k]; });
}

if (process.argv[1]?.endsWith('build.mjs')) writeFileSync(here('../frontend/public/tide.html'), page());
