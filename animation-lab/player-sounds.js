/* Вкладка «Звуки плеера»: варианты из ElevenLabs (player-sounds-data.js), прослушивание и выбор лучшего.
   Выбор живёт на этом устройстве (localStorage) и копируется списком. */
(() => {
const DATA = window.PLAYER_SOUNDS || [], KEY = 'lab:player-picks', DIR = 'player-sounds/';
const root = document.querySelector('#sounds'), status = document.querySelector('#status');
let ctx = null, now = null;                 // now: {src, gain, btn, card, take}
const vol = document.querySelector('#vol'), volOut = document.querySelector('#vol-out');   // общая громкость, дБ — как регулятор в плеере
try { const v = localStorage.getItem('lab:player-vol'); if (v !== null && v !== '') vol.value = v; } catch (e) { /* без памяти — 0 дБ */ }
const buffers = {};
let picks = {};
try { picks = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { picks = {}; }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(picks)); return true; } catch (e) { return false; } };
const all = DATA.flatMap(g => g.sounds);
const count = () => all.filter(s => picks[s.id]).length;
const say = t => { status.textContent = t; };

const load = f => buffers[f] || (buffers[f] = fetch(DIR + f).then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(b => ctx.decodeAudioData(b)));

function stop(quiet) {
  if (!now) return;
  const n = now; now = null;
  n.btn.setAttribute('aria-pressed', 'false'); n.card.classList.remove('playing');
  const t = ctx.currentTime; n.gain.gain.cancelScheduledValues(t); n.gain.gain.setValueAtTime(n.gain.gain.value, t); n.gain.gain.linearRampToValueAtTime(0, t + .25);
  try { n.src.stop(t + .3); } catch (e) { /* уже остановлен */ }
  if (!quiet) say('Остановлено');
}

async function play(s, take, btn, card, loop) {
  const again = now && now.btn === btn; stop(true);
  if (again) { say('Остановлено'); return; }               // повторное нажатие на играющий вариант — стоп
  const A = window.AudioContext || window.webkitAudioContext;
  if (!A) { say('Браузер не поддерживает звук'); return; }
  if (!ctx) ctx = new A();
  await ctx.resume();
  say('Загрузка…');
  let buf;
  try { buf = await load(take.f); } catch (e) { say('Не удалось загрузить ' + take.f); return; }
  if (now) stop(true);
  const src = ctx.createBufferSource(), gain = ctx.createGain(); src.buffer = buf; src.loop = loop;
  // фоны лежат файлами ElevenLabs как есть: громкость к общей ставится здесь — take.gain (дБ, из finish.py) и регулятор
  const k = level(take), t = ctx.currentTime; gain.gain.setValueAtTime(0, t); gain.gain.linearRampToValueAtTime(k, t + (loop ? .4 : .005));
  src.connect(gain).connect(ctx.destination); src.start();
  const me = now = {src, gain, btn, card, take};
  btn.setAttribute('aria-pressed', 'true'); card.classList.add('playing');
  say('Играет: ' + s.name + ', вариант ' + num(take) + (loop ? ' — по кругу' : ''));
  src.onended = () => { if (now === me) { now = null; btn.setAttribute('aria-pressed', 'false'); card.classList.remove('playing'); say(''); } };
}
const num = take => take.f.match(/-(\d+)\.mp3$/)[1];
const dB = () => +vol.value;
const level = take => Math.pow(10, ((take.gain || 0) + dB()) / 20);
const showVol = () => { volOut.textContent = (dB() > 0 ? '+' : dB() < 0 ? '−' : '') + Math.abs(dB()) + ' дБ'; };
showVol();
vol.oninput = () => {                       // двигают во время игры — громкость меняется плавно, звук не прерывается
  showVol();
  try { localStorage.setItem('lab:player-vol', vol.value); } catch (e) { /* не запомнится — не страшно */ }
  if (now) { const t = ctx.currentTime; now.gain.gain.cancelScheduledValues(t); now.gain.gain.setValueAtTime(now.gain.gain.value, t); now.gain.gain.linearRampToValueAtTime(level(now.take), t + .3); }
};

function card(s, loop) {
  const c = document.createElement('div'); c.className = 'sound-card psn-card';
  const head = document.createElement('div'); head.className = 'psn-head';
  const h = document.createElement('b'); h.className = 'psn-name'; h.textContent = s.name; head.append(h);
  if (s.use) { const u = document.createElement('span'); u.className = 'psn-use'; u.textContent = s.use; head.append(u); }
  if (s.verdict) { const v = document.createElement('span'); v.className = 'psn-verdict' + (s.redo ? ' redo' : s.new ? ' new' : ''); v.textContent = s.verdict; head.append(v); }
  c.append(head);
  const row = document.createElement('div'); row.className = 'psn-takes'; row.setAttribute('role', 'group'); row.setAttribute('aria-label', 'Варианты: ' + s.name);
  s.takes.forEach(take => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'psn-take'; b.setAttribute('aria-pressed', 'false');
    b.innerHTML = '<span class="sound-ico" aria-hidden="true">▶</span><span></span>';
    b.children[1].textContent = num(take); b.title = take.dur.toLocaleString('ru-RU') + ' с' + (take.note ? ', ' + take.note : '');
    b.setAttribute('aria-label', 'Послушать вариант ' + num(take) + ': ' + s.name);
    b.onclick = () => play(s, take, b, c, loop);
    row.append(b);
  });
  c.append(row);
  const seg = document.createElement('div'); seg.className = 'seg psn-pick'; seg.setAttribute('role', 'group'); seg.setAttribute('aria-label', 'Какой вариант берём: ' + s.name);
  const lab = document.createElement('span'); lab.className = 'psn-pick-t'; lab.textContent = 'Беру:'; seg.append(lab);
  const opts = s.takes.map(num).concat('redo');
  const bs = opts.map(v => {
    const b = document.createElement('button'); b.type = 'button'; b.dataset.v = v; b.textContent = v === 'redo' ? 'Ни один' : v;
    if (v === 'redo') b.title = 'Ни один не подходит — сделать заново';
    b.onclick = () => {
      if (picks[s.id] === v) delete picks[s.id]; else picks[s.id] = v;
      if (!save()) { say('Не удалось сохранить выбор'); return; }
      mark(); tally();
    };
    seg.append(b); return b;
  });
  const mark = () => { bs.forEach(b => b.setAttribute('aria-pressed', picks[s.id] === b.dataset.v ? 'true' : 'false')); c.classList.toggle('picked', !!picks[s.id]); };
  mark(); c.append(seg);
  return c;
}

const tallies = [];
function tally() { tallies.forEach(f => f()); }

DATA.forEach((g, i) => {
  const det = document.createElement('details'); det.className = 'sound-group'; det.open = true;
  const sum = document.createElement('summary'); sum.innerHTML = '<span></span><small class="muted"></small>';
  sum.firstChild.textContent = g.title;
  tallies.push(() => { sum.lastChild.textContent = g.sounds.filter(s => picks[s.id]).length + ' из ' + g.sounds.length; });
  const grid = document.createElement('div'); grid.className = 'sound-grid psn-grid';
  g.sounds.forEach(s => grid.append(card(s, g.kind === 'ambient')));
  det.append(sum, grid); root.append(det);
});
tally();

document.querySelector('#stop').onclick = () => stop();
document.querySelector('#copy').onclick = () => {
  const lines = all.filter(s => picks[s.id]).map(s => s.name + ' — ' + (picks[s.id] === 'redo' ? 'переделать' : picks[s.id]));
  const left = all.filter(s => !picks[s.id]).map(s => s.name);
  const text = 'Звуки плеера, выбор:\n' + (lines.length ? lines.join('\n') : 'ничего не выбрано') + (left.length ? '\nне выбраны: ' + left.join(', ') : '');
  (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).then(() => say('Скопировано: выбрано ' + count() + ' из ' + all.length),
    () => window.prompt('Скопируйте выбор', text));
};
window.addEventListener('pagehide', () => stop(true));
})();
