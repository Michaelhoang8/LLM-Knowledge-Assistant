import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { page } from './build.mjs';
import { castle, kind, KINDS, sentences, standing, worn } from './tide.js';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8').replaceAll('\r\n', '\n'), D = JSON.parse(read('results.json'));

test('every kind of sentence is told apart, and the right part is pointed at', () => {
  const said = (t) => { const k = kind(t); return [k.key, t.slice(k.from, k.to)]; };
  assert.deepEqual(said('The office is closed from December 24 to January 2.'), ['date', 'December 24']);
  assert.deepEqual(said('Ask in #people-help if you get stuck.'), ['channel', '#people-help']);
  assert.deepEqual(said('Parking is $12.50 a day.'), ['money', '$12.50']);
  assert.deepEqual(said('Write to help@example.com for a key.'), ['contact', 'help@example.com']);
  assert.deepEqual(said('Click the green button at the top.'), ['screen', 'Click']);
  assert.equal(kind('See https://example.com for more.').key, 'link');
  assert.equal(kind('Work at most 40 hours.').key, 'number');
  assert.equal(kind('What should you do if you’re sick?').key, 'question');
  assert.equal(kind('Be kind to each other.').key, 'words');
});

test('a sentence with two things in it goes with the first on the list', () => assert.equal(kind('In 2024 it was $5, ask #money.').key, 'date'));

test('writing is cut into sentences', () => assert.deepEqual(sentences('Ask your boss first. Then book it.\n\nOk.\nBring a coat too.'), ['Ask your boss first.', 'Then book it.', 'Bring a coat too.']));

test('the castle keeps exactly the share of sand it should', () => {
  const whole = castle(), sum = (a) => a.reduce((x, y) => x + y, 0);
  for (const share of [1, .87, .5, .2, .02]) assert.ok(Math.abs(sum(worn(whole, share)) / sum(whole) - share) < 1e-9, String(share));
});

test('the shares only ever go down, and the halfway points match them', () => {
  assert.deepEqual(D.kinds.map((k) => k.key), KINDS.map(([k]) => k));
  assert.equal(D.kinds.reduce((n, k) => n + k.n, 0), D.sentences);
  for (const k of D.kinds) {
    assert.equal(k.curve[0], 1);
    k.curve.forEach((s, i) => assert.ok(!i || s <= k.curve[i - 1]));
    if (k.half <= 60) assert.ok(k.curve[k.half] <= .5 && k.curve[k.half - 1] > .5, k.name);
  }
  assert.ok(Math.abs(standing(D.kinds[0].curve, 1.5) - (D.kinds[0].curve[1] + D.kinds[0].curve[2]) / 2) < 1e-12);
});

test('what the page says is what was found', () => {
  const by = Object.fromEntries(D.kinds.map((k) => [k.key, k.half]));
  assert.ok(by.date < by.channel && by.channel < by.words && by.words < by.question);
  const part = D.quiet.map(([n, went]) => went / n);
  assert.ok(part[0] > part[1] && part[0] > part[3] && part[3] === Math.min(...part));
  for (const y of D.years) assert.ok(y.quiet < .5 && y.kind > .5 && y.kind < .6);
});

test('nobody’s address, name tag or phone number is on the page', () => {
  for (const l of D.lines) assert.ok(!/@|\d{3}[-. ]\d{4}/.test(l.text), l.text);
});

test('the committed page is current', () => assert.equal(read('../frontend/public/tide.html'), page()));
