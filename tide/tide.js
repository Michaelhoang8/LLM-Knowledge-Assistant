// The same list as lives.py, in the same order: a sentence goes with the first thing on it that it has.
const MONTHS = 'January|February|March|April|June|July|August|September|October|November|December';
export const KINDS = [
  ['date', new RegExp(`\\b20[12]\\d\\b|\\bFY ?\\d\\d|\\b(?:${MONTHS}) \\d`)],
  ['channel', /(?:^|[\s(])#[a-z][\w-]+/],
  ['money', /\$ ?\d/],
  ['contact', /\S+@\S+\.\w+|(?:^|[\s(])@[a-z][\w-]+/],
  ['link', /https?:\/\/\S+|\bwww\.\S+/],
  ['screen', /\b(?:[Cc]lick|[Ss]elect|[Dd]ropdown|[Bb]utton|[Mm]enu|[Cc]heckbox|[Ll]og in|[Ss]ign in)\b/],
  ['number', /\d/],
  ['question', /\?$/],
  ['words', /(?:)/],
];

// What a sentence has in it, and which part of the sentence that is.
export function kind(text) {
  for (const [key, look] of KINDS) {
    const m = look.exec(text);
    if (!m) continue;
    const from = m.index + /^[\s(]*/.exec(m[0])[0].length, end = m.index + m[0].length;
    return { key, from, to: m[0] ? end + /^[\w.,%]*\w|^/.exec(text.slice(end))[0].length : end };
  }
}

export const sentences = (text) => text.split(/\n+|(?<=[.!?])\s+(?=[A-Z“"])/).map((s) => s.trim()).filter((s) => s.split(/\s+/).length >= 3);

// The share still standing after so many months, for any point between two of them.
export function standing(curve, months) {
  const m = Math.max(0, Math.min(curve.length - 1, months)), a = Math.floor(m), b = Math.min(a + 1, curve.length - 1);
  return curve[a] + (curve[b] - curve[a]) * (m - a);
}

// A sandcastle seen from the side: a wall with teeth, two towers and a keep. Heights from 0 to 1, w points wide.
export function castle(w = 120) {
  return Array.from({ length: w }, (_, i) => {
    const x = (i + .5) / w, teeth = (from, to, n) => Math.floor((x - from) / (to - from) * (2 * n - 1)) % 2 === 0 ? .07 : 0;
    if (x > .4 && x < .6) return .88 + teeth(.4, .6, 3);
    if (x > .1 && x < .29) return .62 + teeth(.1, .29, 3);
    if (x > .71 && x < .9) return .62 + teeth(.71, .9, 3);
    if (x > .17 && x < .83) return .36 + teeth(.17, .83, 8);
    return 0;
  });
}

// What the water leaves: the same castle, smoother and lower, with exactly that share of its sand.
export function worn(shape, share) {
  if (share >= 1) return shape;
  const w = shape.length, spread = (1 - share) * w * .16, reach = Math.ceil(spread * 3), out = [];
  const pull = Array.from({ length: 2 * reach + 1 }, (_, i) => Math.exp(-((i - reach) ** 2) / (2 * spread * spread || 1)));
  for (let i = 0; i < w; i++) { let s = 0; for (let k = -reach; k <= reach; k++) s += (shape[i + k] ?? 0) * pull[k + reach]; out.push(s); }
  const sum = (a) => a.reduce((x, y) => x + y, 0), scale = sum(shape) * share / (sum(out) || 1);
  return out.map((h) => h * scale);
}
