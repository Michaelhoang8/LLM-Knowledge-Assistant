
const D = JSON.parse(document.getElementById('data').textContent), $ = (id) => document.getElementById(id);
const byKey = Object.fromEntries(D.kinds.map((k) => [k.key, k])), SHAPE = castle(), still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, text) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; return e; };
const ago = (m) => m === 0 ? 'New' : m < 12 ? `${m} month${m > 1 ? 's' : ''}` : m % 12 ? `${Math.floor(m / 12)} yr ${m % 12} mo` : `${m / 12} year${m > 12 ? 's' : ''}`;
const half = (k) => k.half === null ? 'Most are still there after ten years' : k.half > 36 ? `Half are gone after ${Math.round(k.half / 6) / 2} years` : `Half are gone after ${k.half} months`;

function drawCastle(c, x, base, w, h, share, flag) {
  const now = worn(SHAPE, share), step = w / now.length;
  const outline = (grow) => { c.beginPath(); c.moveTo(x, base); now.forEach((v, i) => { c.lineTo(x + i * step, base - v * h * grow); c.lineTo(x + (i + 1) * step, base - v * h * grow); }); c.lineTo(x + w, base); c.closePath(); };
  outline(1); c.fillStyle = '#d9a04c'; c.fill();
  c.save(); outline(1); c.clip();
  c.fillStyle = '#c0843a'; c.fillRect(x + w * .52, base - h, w * .5, h);
  c.fillStyle = 'rgba(255,240,190,.5)'; for (let i = 0; i < 60; i++) c.fillRect(x + (i * 37 % 100) / 100 * w, base - (i * 61 % 100) / 100 * h, 2, 2);
  if (share > .72) { c.fillStyle = '#8a5a26'; c.beginPath(); c.arc(x + w / 2, base - h * .17, w * .055, Math.PI, 0); c.rect(x + w * .445, base - h * .17, w * .11, h * .17); c.fill(); for (const p of [.195, .805]) c.fillRect(x + w * p - w * .018, base - h * .48, w * .036, h * .1); }
  c.restore();
  if (flag) {
    const top = base - now[60] * h, lean = share > .55 ? 0 : (.55 - share) * 2.2; c.save(); c.translate(x + w / 2, top + 4); c.rotate(lean);
    c.strokeStyle = '#0a3f52'; c.lineWidth = 2.5; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -h * .3); c.stroke();
    c.fillStyle = '#ef3e36'; c.beginPath(); c.moveTo(1, -h * .3); c.lineTo(w * .2, -h * .23); c.lineTo(1, -h * .15); c.fill(); c.restore();
  }
}

const beach = $('beach'), order = [...D.kinds].sort((a, b) => (a.half ?? 999) - (b.half ?? 999));
let months = 0, shown = 0, clock = 0;
function lines(c, text, width) { const out = ['']; for (const w of text.split(' ')) { const t = out.at(-1) ? `${out.at(-1)} ${w}` : w; if (c.measureText(t).width > width && out.at(-1)) out.push(w); else out[out.length - 1] = t; } return out; }
function draw() {
  const W = beach.clientWidth, many = W < 520 ? 3 : W < 900 ? 5 : 9, row = many === 9 ? 330 : 250, rows = Math.ceil(order.length / many), H = row * rows, r = Math.min(devicePixelRatio || 1, 2);
  if (beach.width !== W * r || beach.height !== H * r) { beach.width = W * r; beach.height = H * r; beach.style.height = `${H}px`; }
  const c = beach.getContext('2d'); c.setTransform(r, 0, 0, r, 0, 0); c.clearRect(0, 0, W, H);
  const pad = Math.max(12, (W - 1240) / 2), cell = (W - pad * 2) / many, tide = Math.min(1, shown / 60);
  for (let y = 0; y < rows; y++) {
    const top = y * row, base = top + row - 112, set = order.slice(y * many, y * many + many), off = (many - set.length) * cell / 2;
    const reach = base + 58 - tide * 40;
    c.fillStyle = '#e2b562'; c.fillRect(0, reach - 26, W, top + row - reach + 26);
    set.forEach((k, i) => {
      const w = Math.min(cell * .8, 128), x = pad + off + i * cell + (cell - w) / 2, share = standing(k.curve, shown);
      drawCastle(c, x, base, w, many === 9 ? 128 : 92, share, true);
    });
    c.beginPath(); c.moveTo(0, H); c.lineTo(0, reach);
    for (let x = 0; x <= W + 8; x += 8) c.lineTo(x, reach + Math.sin(x / 46 + clock * 1.1 + y) * 5 + Math.sin(x / 19 - clock * .7) * 2.5);
    c.lineTo(W, top + row); c.lineTo(0, top + row); c.closePath();
    c.fillStyle = '#19b3b5'; c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 7; c.stroke();
    c.fillStyle = '#0a7f92'; c.fillRect(0, top + row - 60, W, 60);
    c.textAlign = 'center';
    set.forEach((k, i) => {
      const x = pad + off + (i + .5) * cell, name = k.name;
      c.fillStyle = '#0a3f52'; c.font = '900 30px Londrina'; const s = `${Math.round(standing(k.curve, shown) * 100)}%`;
      c.lineWidth = 7; c.strokeStyle = '#fff'; c.lineJoin = 'round'; c.strokeText(s, x, base + 30); c.fillText(s, x, base + 30);
      c.fillStyle = '#fff'; c.font = '700 14px Viet'; lines(c, name, cell - 8).slice(0, 2).forEach((t, j) => c.fillText(t, x, top + row - 38 + j * 18));
    });
  }
}
function frame(t) {
  clock = t / 1000; const gap = months - shown; shown = Math.abs(gap) < .05 ? months : shown + gap * .14; draw();
  if (!still || shown !== months) requestAnimationFrame(frame);
}
function pull(m) {
  months = m; $('when').textContent = ago(m); if (still) { shown = m; draw(); }
  $('read').textContent = `After ${m} months: ${order.map((k) => `${k.name} ${Math.round(standing(k.curve, m) * 100)}%`).join(', ')}.`;
}
$('months').addEventListener('input', (e) => { auto = false; pull(+e.target.value); });
let auto = !still;
pull(0); addEventListener('resize', () => still && draw());
document.fonts.ready.then(() => { still ? draw() : requestAnimationFrame(frame); });
if (auto) setTimeout(function go() { if (!auto) return; const m = Math.min(24, months + 1); $('months').value = m; pull(m); if (m < 24) setTimeout(go, 90); }, 1400);

$('mine').value = 'Holiday requests go through your manager.\nAsk in #people-help if you get stuck.\nThe office is closed from December 24 to January 2.\nClick the green button at the top to book a desk.\nParking is $12 a day.\nWhat should you do if you’re sick?';
const TIP = { date: 'Could the date live in one place that everything else points to?', channel: 'Name the team as well, so people can still find them.', money: 'Say where today’s price is.', contact: 'Use a shared address, not one person’s.', link: 'Say what the page is called, so it can be found if it moves.', screen: 'Say what you’re trying to do, since the button will move.', number: '', question: '', words: '' };
function check() {
  const list = $('rows'); list.replaceChildren();
  for (const s of sentences($('mine').value).slice(0, 30)) {
    const k = kind(s), what = byKey[k.key], li = el('li'), c = el('canvas'), box = el('div'), said = el('span');
    if (k.key === 'words' || k.key === 'question') said.textContent = s; else said.append(s.slice(0, k.from), Object.assign(el('mark'), { textContent: s.slice(k.from, k.to) }), s.slice(k.to));
    box.append(said, el('b', half(what))); if (TIP[k.key]) box.append(el('span', TIP[k.key]));
    c.width = 184; c.height = 120; const g = c.getContext('2d'); g.scale(2, 2); drawCastle(g, 4, 60, 84, 46, standing(what.curve, 24), true);
    c.setAttribute('role', 'img'); c.setAttribute('aria-label', `${Math.round(standing(what.curve, 24) * 100)}% are still there after two years`);
    li.append(c, box); list.append(li);
  }
  if (!list.children.length) list.append(el('li', 'Write a sentence and it’ll turn up here.'));
}
$('mine').addEventListener('input', check); check();

const kindsShown = D.kinds.filter((k) => D.lines.some((l) => l.kind === k.key));
function show(key) {
  for (const b of $('tabs').children) b.setAttribute('aria-pressed', b.dataset.key === key);
  $('lines').replaceChildren(...D.lines.filter((l) => l.kind === key).map((l) => {
    const li = el('li'), box = el('div'); box.append(l.text, el('small', l.page.replace(/\.md$/, '').split('/').at(-1).replaceAll('-', ' ')));
    li.append(el('strong', `Since ${l.since.slice(0, 4)}`), box); return li;
  }));
}
for (const k of kindsShown) { const b = el('button', k.name); b.type = 'button'; b.dataset.key = k.key; b.onclick = () => show(k.key); $('tabs').append(b); }
show('date');

['Touched in the last 3 months', '3 months to a year', '1 to 2 years', 'More than 2 years'].forEach((name, i) => {
  const [n, went] = D.quiet[i], part = went / n, d = el('div'), bar = el('i'); bar.style.height = `${part * 520}px`;
  d.append(el('b', `${Math.round(part * 100)}%`), bar, el('span', name)); $('bars').append(d);
});
