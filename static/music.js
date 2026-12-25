/* Плеер фоновой музыки (сервер — turntables/music.py, расписание — turntables/music_core.py, стили — static/music.css).
   Сервер присылает «голоса» — какой файл звучит, с какого момента и какой секунды, как входит и затухает, —
   и экран сам считает, что играть сейчас: так телевизор, окно Мастера и планшеты звучат вместе.
   Music.update(данные, роль) — из опросов: live.js (gm — пульт Мастера, pl — игроки), tv.js (tv), окно плеера (win).
   Пульт: кнопка с нотой у края экрана (её можно перетащить), из неё выезжает меню; то же меню — в окне плеера. */
(function () {
  'use strict';
  var doc = document;
  var Music = window.Music = window.Music || {};
  var CFG = window.MUSIC || {};
  var XF_LAYER = 2.0;        // слой фона сам с собой: плавный круг за 2 секунды
  var XF_TAKE = 1.5;         // сменили версию звучащего фона: новая входит за полторы секунды, прежняя так же уходит

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function fmt(s) { s = Math.max(0, Math.floor(s || 0)); var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + ':' + ('0' + m).slice(-2) : m) + ':' + ('0' + (s % 60)).slice(-2); }
  function clamp(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
  function ic(name) { return CFG.icons ? '<svg class="ic" aria-hidden="true" focusable="false"><use href="' + CFG.icons + '#' + name + '"></use></svg>' : window.ic ? window.ic(name) : ''; }
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } return null; }
  function csrf() { return CFG.csrf || (window.LIVE && LIVE.csrf) || (window.TV && TV.csrf) || ''; }
  function post(url, data) {
    var fd = new FormData();
    fd.append('csrf_token', csrf());
    Object.keys(data || {}).forEach(function (k) { if (data[k] != null) fd.append(k, data[k]); });
    return fetch(url, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (r) { return r.json().catch(function () { return {ok: false}; }); });
  }

  /* ---------- часы сервера ---------- */
  var offset = null;
  function sync(serverNow) {
    if (typeof serverNow !== 'number') return;
    var o = serverNow - Date.now() / 1000;
    offset = offset == null || Math.abs(o - offset) > 1 ? o : offset * .8 + o * .2;
  }
  function now() { return Date.now() / 1000 + (offset || 0); }

  /* ---------- звук: Web Audio (плавная громкость работает и на iPad), без него — громкость элемента ---------- */
  var ctx = null, out = null, locked = false;
  function audio() {
    if (ctx) return ctx;
    var A = window.AudioContext || window.webkitAudioContext;
    if (!A) return null;
    try { ctx = new A(); out = ctx.createGain(); } catch (e) { ctx = null; return null; }
    try {   // предохранитель: тихие фоны подняты до 554 %, на ползунке 100 их пики и сумма слоёв могли бы хрипеть; ниже −2 дБ звук не трогает
      var lim = ctx.createDynamicsCompressor();
      lim.threshold.value = -2; lim.knee.value = 0; lim.ratio.value = 20; lim.attack.value = .003; lim.release.value = .15;
      out.connect(lim); lim.connect(ctx.destination);
    } catch (e) { out.connect(ctx.destination); }
    return ctx;
  }
  function wake() {
    if (ctx && ctx.state === 'suspended') ctx.resume().catch(function () {});
    Object.keys(voices).forEach(function (k) { var v = voices[k]; if (v.want && v.el.paused) v.el.play().catch(function () {}); });
    Object.keys(layers).forEach(function (k) { layers[k].els.forEach(function (e) { if (e._want && e.paused) e.play().catch(function () {}); }); });
    setLocked(false);
  }
  ['pointerdown', 'keydown', 'touchend'].forEach(function (ev) { doc.addEventListener(ev, function () { if (locked || ctx && ctx.state === 'suspended') wake(); }, {passive: true, capture: true}); });
  function chain(el) {
    var a = audio(), node = {el: el, g: null};
    if (a) {
      try { var src = a.createMediaElementSource(el); node.g = a.createGain(); node.g.gain.value = 0; src.connect(node.g); node.g.connect(out); }
      catch (e) { node.g = null; }
    }
    if (!node.g) el.volume = 0;
    return node;
  }
  function setGain(node, v, fast) {
    v = Math.max(0, v);
    if (node.g) { var t = ctx.currentTime; node.g.gain.cancelScheduledValues(t); node.g.gain.setTargetAtTime(v, t, fast ? .015 : .07); }
    else node.el.volume = Math.min(1, v);
  }
  function play(el, want) {
    el._want = want;
    if (want && el.paused) {
      var p = el.play();
      if (p && p.catch) p.catch(function (e) { if (e && e.name === 'NotAllowedError') setLocked(true); });
    } else if (!want && !el.paused) el.pause();
  }
  function setLocked(on) {
    if (locked === on) return;
    locked = on;
    paintLine();
  }
  function kill(el) { try { el.pause(); el.removeAttribute('src'); el.load(); } catch (e) { /* уже */ } }

  /* ---------- состояние, роль ---------- */
  var PLACE_EASE = .7, places = {}, placeEls = {}, placeT = 0;      // звук мест на поле: за сколько секунд громкость догоняет новую
  var data = null, role = null, voices = {}, layers = {}, sfxDone = {}, spare = {}, reported = {};
  try { sfxDone = JSON.parse(sessionStorage.getItem('music:sfx') || '{}'); } catch (e) { sfxDone = {}; }
  function plays() { return role === 'tv' ? !!CFG.tvOut : role === 'win' || role === 'pl'; }
  function myVol() {             // свой ползунок игрока (и кнопка «без музыки»)
    if (role !== 'pl') return 1;
    if (store('music:mute') === '1') return 0;
    var v = parseFloat(store('music:myvol'));
    return isNaN(v) ? 1 : clamp(v);
  }
  function duckK(d, t) {
    if (!d) return 1;
    var lvl = (d.lvl || 25) / 100, k = d.at ? clamp((t - d.at) / .9) : 1;
    return d.on ? 1 + (lvl - 1) * k : lvl + (1 - lvl) * k;
  }
  function introMute() { return window.Intro && Intro.active && Intro.active() ? 0 : 1; }

  /* ---------- материал Мастера со своим звуком (видео, запись): пока он идёт, музыка отходит на задний план ----------
     На этом устройстве — сразу (следим за самим видео); на остальных — через сервер: экран сообщает о звуке
     (/music/hold), все получают hold в общем состоянии. Звуки комнаты на экране притихают по событию media:hold. */
  var HOLD_LVL = .18, HOLD_BEAT = 3000;
  var holdEls = [], holdHere = {on: false, at: 0}, holdTimer = null;
  function holdK(d, t) {
    if (!d || !d.at) return 1;
    var k = clamp((t - d.at) / (d.on ? .6 : 1.6));
    return d.on ? 1 + (HOLD_LVL - 1) * k : HOLD_LVL + (1 - HOLD_LVL) * k;
  }
  function holdCheck() {
    holdEls = holdEls.filter(function (el) { return el.isConnected && !el.paused && !el.ended && !el.muted && el.volume > 0; });
    var on = holdEls.length > 0;
    if (on === holdHere.on) return;
    holdHere = {on: on, at: now()};
    try { document.dispatchEvent(new CustomEvent('media:hold', {detail: {on: on}})); } catch (e) { /* старые браузеры */ }
    if (role !== 'tv') return;                    // остальным устройствам о звуке сообщает экран
    post('/music/hold', {on: on ? 1 : 0});
    clearInterval(holdTimer);
    holdTimer = on ? setInterval(function () { holdCheck(); if (holdHere.on) post('/music/hold', {on: 1}); }, HOLD_BEAT) : null;
  }
  ['playing', 'pause', 'ended', 'emptied', 'volumechange'].forEach(function (name) {
    document.addEventListener(name, function (e) {            // события звука не всплывают — ловим на погружении
      var el = e.target;
      if (!el || !el.closest || !/^(VIDEO|AUDIO)$/.test(el.tagName) || !el.closest('.ho-overlay')) return;
      if (name === 'playing' && holdEls.indexOf(el) < 0) holdEls.push(el);
      holdCheck();
    }, true);
  });
  setInterval(function () { if (holdHere.on) holdCheck(); }, 500);       // окно с материалом закрыли, не дожидаясь конца
  function hold(d, t) { return Math.min(holdK(d && d.hold, t), holdK(holdHere, t)); }
  function curve(v) { return v * v; }           // ползунок 0–100 → громкость на слух ровнее

  function envelope(v, t) {
    var fi = v.fin > 0 ? clamp((t - v.at) / v.fin) : 1, fo = 1;
    if (v.oat != null) fo = v.fout > 0 ? 1 - clamp((t - v.oat) / v.fout) : (t >= v.oat ? 0 : 1);
    return Math.sin(fi * Math.PI / 2) * Math.sin(fo * Math.PI / 2);      // равная мощность при переходе
  }

  function voiceEl(src) {
    if (spare[src]) { var e = spare[src]; delete spare[src]; return e; }
    var el = new Audio(); el.preload = 'auto'; el.src = src;
    return chain(el);
  }
  function report(v, el) {
    if (v.end != null || reported[v.t] || !(role === 'tv' || role === 'win') || !isFinite(el.duration) || !el.duration) return;
    reported[v.t] = 1;
    post('/music/track/' + v.t + '/meta', {duration: el.duration.toFixed(2)});
  }

  function tick() {
    var d = data, t = now();
    var on = d && d.on && plays();
    var mix = on ? curve((d.vol || 0) / 100) * duckK(d.duck, t) * hold(d, t) * introMute() * myVol() : 0;
    if (on && ctx) {
      if (ctx.state === 'suspended') { ctx.resume().catch(function () {}); if (Object.keys(voices).length) setLocked(true); }
      else if (locked && ctx.state === 'running') setLocked(false);
    }
    var seen = {};
    (on ? d.voices || [] : []).forEach(function (v) {
      var dead = v.end != null && t >= v.end || v.oat != null && t >= v.oat + v.fout;
      if (dead) return;
      seen[v.id] = 1;
      var o = voices[v.id];
      if (!o) {
        o = voices[v.id] = voiceEl(v.src);
        o.el.addEventListener('loadedmetadata', function () { if (voices[v.id]) report(voices[v.id].v, o.el); });
      }
      o.v = v;
      if (o.el.readyState > 0) report(v, o.el);
      var target = v.off + (t - v.at);
      if (t < v.at - .05) {                                  // начнётся чуть позже: держим наготове
        if (o.el.readyState > 0 && Math.abs(o.el.currentTime - v.off) > .3) try { o.el.currentTime = v.off; } catch (e) { /* грузится */ }
        o.want = false; play(o.el, false);
        setGain(o, 0, true);
        return;
      }
      if (o.el.readyState > 0 && (o.el.paused || Math.abs(o.el.currentTime - target) > .45)) {
        if (isFinite(o.el.duration) && target >= o.el.duration) return;
        try { o.el.currentTime = target; } catch (e) { /* ещё грузится */ }
      }
      o.want = true; play(o.el, true);
      setGain(o, envelope(v, t) * (v.g || 1) * mix);
    });
    Object.keys(voices).forEach(function (id) {
      if (seen[id]) return;
      var o = voices[id];
      setGain(o, 0);
      delete voices[id];
      setTimeout(function () { kill(o.el); }, 400);
    });
    // следующий трек — заранее, чтобы переход не запнулся
    if (on && d.next && !spare[d.next] && !Object.keys(voices).some(function (k) { return voices[k].v.src === d.next; })) {
      Object.keys(spare).forEach(function (s) { kill(spare[s].el); delete spare[s]; });
      spare[d.next] = voiceEl(d.next);
    }
    tickLayers(on ? d.layers || [] : [], t, on ? duckK(d.duck, t) * hold(d, t) * introMute() * myVol() : 0, layers);
    tickPlaces(on ? d.places || [] : [], t, on ? duckK(d.duck, t) * hold(d, t) * introMute() * myVol() : 0);
    if (on) tickSfx(d.sfx || [], t);
    paintFab(t);
    paintProgress(t);
  }

  /* звук мест на поле (turntables/vtt_sound.py): громкость приходит с опросом и меняется плавно, круг файла — как у фона */
  function tickPlaces(list, t, mix) {
    var want = {}, dt = Math.min(1, Math.max(0, t - placeT)); placeT = t;
    list.forEach(function (p) { want[p.id] = p; if (!places[p.id]) places[p.id] = {t: 'p' + p.id, on: true, at: 0, v: 0}; });
    var out = Object.keys(places).map(function (id) {
      var o = places[id], p = want[id];
      if (p) { o.src = p.src; o.g = p.g; }
      o.v += ((p ? p.v : 0) - o.v) * Math.min(1, dt / PLACE_EASE);
      if (!p && o.v < 1) { delete places[id]; return null; }
      return o;
    }).filter(Boolean);
    tickLayers(out, t, mix, placeEls);
  }

  function tickLayers(list, t, mix, layers) {
    var seen = {};
    list.forEach(function (l) {
      var k = clamp((t - (l.at || 0)) / XF_LAYER), lv = l.on ? k : 1 - k;
      if (!l.on && lv <= 0) return;
      seen[l.t] = 1;
      var o = layers[l.t], swap = !!(o && o.src !== l.src);
      if (swap) { retire(o); o = null; }                 // другая версия этого фона
      if (!o) {
        o = layers[l.t] = {els: [], cur: 0, src: l.src, born: swap ? t : null};
        for (var i = 0; i < 2; i++) { var el = new Audio(); el.preload = 'auto'; el.src = l.src; o.els.push(chain(el)); }
      }
      var base = curve((l.v || 0) / 100) * (l.g || 1) * lv * mix * (o.born != null ? clamp((t - o.born) / XF_TAKE) : 1);
      var a = o.els[o.cur], b = o.els[1 - o.cur], dur = a.el.duration;
      var xf = isFinite(dur) && dur ? Math.min(XF_LAYER, dur / 4) : XF_LAYER;
      play(a.el, true);
      if (isFinite(dur) && dur && a.el.currentTime >= dur - xf && b.el.paused) {     // круг: второй экземпляр входит, первый уходит
        try { b.el.currentTime = 0; } catch (e) { /* ничего */ }
        play(b.el, true);
        o.cur = 1 - o.cur;
        a = o.els[o.cur]; b = o.els[1 - o.cur];
      }
      [a, b].forEach(function (n) {
        var d2 = n.el.duration, p = n.el.currentTime || 0, g = 1;
        if (isFinite(d2) && d2) {
          var x2 = Math.min(XF_LAYER, d2 / 4);
          g = Math.sin(clamp(n === a && p < x2 && o.looped ? p / x2 : 1) * Math.PI / 2) * Math.sin(clamp((d2 - p) / x2) * Math.PI / 2);
          if (n === b && (n.el.ended || d2 - p < .05)) { play(n.el, false); g = 0; }
        }
        if (n === b && n.el.paused) g = 0;
        setGain(n, base * g);
      });
      if (!b.el.paused) o.looped = true;
    });
    Object.keys(layers).forEach(function (k) {
      if (seen[k]) return;
      layers[k].els.forEach(function (n) { setGain(n, 0); setTimeout(function () { kill(n.el); }, 400); });
      delete layers[k];
    });
  }

  function retire(o) {
    o.els.forEach(function (n) {
      if (n.g) { var c = ctx.currentTime; n.g.gain.cancelScheduledValues(c); n.g.gain.setTargetAtTime(0, c, XF_TAKE / 4); }
      else n.el.volume = 0;
      setTimeout(function () { kill(n.el); }, XF_TAKE * 1000 + 400);
    });
  }

  function tickSfx(list, t) {
    var changed = false;
    list.forEach(function (s) {
      if (sfxDone[s.id]) return;
      sfxDone[s.id] = 1; changed = true;
      if (t - s.at > 4) return;                          // нажали давно — не догоняем
      var el = new Audio(); el.preload = 'auto'; el.src = s.src;
      var n = chain(el), vol = curve(s.v / 100) * curve((data.sfx_vol || 0) / 100) * (s.g || 1) * introMute() * myVol();
      el.addEventListener('canplay', function () { setGain(n, vol, true); }, {once: true});
      el.addEventListener('ended', function () { setTimeout(function () { kill(el); }, 200); });
      play(el, true);
    });
    if (changed) {
      var keep = {}; list.forEach(function (s) { if (sfxDone[s.id]) keep[s.id] = 1; }); sfxDone = keep;
      try { sessionStorage.setItem('music:sfx', JSON.stringify(sfxDone)); } catch (e) { /* ничего */ }
    }
  }

  var timer = null;
  Music.update = function (d, r) {
    if (r === 'gm' && CFG.window) return;         // окно плеера опрашивает само
    role = r || role;
    if (!d) return;
    sync(d.now);
    var first = !data;
    data = d;
    if (first) (d.sfx || []).forEach(function (s) { if (now() - s.at > 1.5) sfxDone[s.id] = 1; });
    if (!timer && (plays() || role === 'gm')) timer = setInterval(tick, 120);
    paintLine();
    if (role === 'gm' || role === 'win') panelUpdate(d);
    tick();
  };
  Music.data = function () { return data; };
  Music.debug = function () {           // для проверок: что звучит на этом устройстве
    function one(n) { return {src: n.el.src, paused: n.el.paused, time: +n.el.currentTime.toFixed(2), gain: n.g ? +n.g.gain.value.toFixed(3) : n.el.volume}; }
    return {ctx: ctx && ctx.state, locked: locked, role: role,
            voices: Object.keys(voices).map(function (k) { return Object.assign({id: +k}, one(voices[k])); }),
            places: Object.keys(placeEls).map(function (k) { return {id: +k.slice(1), v: +((places[k.slice(1)] || {}).v || 0).toFixed(1), els: placeEls[k].els.map(one)}; }),
            layers: Object.keys(layers).map(function (k) { return {t: +k, els: layers[k].els.map(one)}; })};
  };

  /* ---------- строка «Сейчас играет» (игроки, телевизор) ---------- */
  var line = null;
  function paintLine() {
    if (role !== 'pl' && role !== 'tv') return;
    var d = data, l = d && d.line;
    var showLock = locked && d && d.on && plays();
    if (!l && !showLock) { if (line) line.hidden = true; return; }
    if (!line) {
      line = doc.createElement('div');
      line.className = 'mu-line' + (role === 'tv' ? ' mu-line-tv' : '');
      line.setAttribute('aria-live', 'polite');
      doc.body.appendChild(line);
      line.addEventListener('click', function (e) {
        var b = e.target.closest('button'); if (!b) return;
        if (b.dataset.act === 'unlock') wake();
        if (b.dataset.act === 'mute') { store('music:mute', store('music:mute') === '1' ? '0' : '1'); paintLine(); }
      });
    }
    line.hidden = false;
    var mute = store('music:mute') === '1';
    var key = JSON.stringify([l, showLock, mute, d.on]);
    if (line._k === key) return;
    line._k = key;
    line.innerHTML = '<span class="mu-line-eq" aria-hidden="true"><i></i><i></i><i></i></span>' +
      (l ? '<span class="mu-line-t">' + esc(l.title) + (l.artist ? ' <small>— ' + esc(l.artist) + '</small>' : '') + '</span>' : '<span class="mu-line-t">Музыка</span>') +
      (showLock ? '<button type="button" class="mu-line-btn" data-act="unlock">▶ Включить звук</button>' : '') +
      (role === 'pl' && d.on ? '<button type="button" class="mu-line-btn" data-act="mute" aria-pressed="' + mute + '" title="' + (mute ? 'Включить музыку у меня' : 'Выключить музыку только у меня') + '">' + (mute ? '🔇' : '🔊') + '</button>' : '');
  }

  /* ================= пульт Мастера ================= */
  var fab = null, panel = null, lib = null, libRev = null, libLoading = false, open = false, dragging = false;
  function isGM() { return role === 'gm' || role === 'win'; }
  function winAlive() { var t = parseFloat(store('music:win')); return !isNaN(t) && Date.now() - t < 3500; }
  function control(act, extra) {
    return post('/music/control', Object.assign({action: act}, extra || {})).then(function (j) {
      if (j && j.music) Music.update(j.music, role);
      if (j && !j.ok && j.error) flash(j.error);
      return j;
    });
  }
  // Мастер ничего не услышит: «У меня» выключено, а телевизор (если звук идёт туда) не открыт
  function deaf(d) { var o = d && d.out || {}; return !o.gm && !(o.tv && d.tv_live); }
  function hush() {
    if (deaf(data)) flash(data.out && data.out.tv ? 'Звук ушёл на телевизор, но экран телевизора не открыт. Чтобы слышать здесь, включите «У меня» вверху меню.'
                                                   : 'Звук сейчас не идёт на этот компьютер: включите «У меня» вверху меню.');
  }
  function flash(msg) {
    if (!panel) return;
    var n = panel.querySelector('.mu-flash');
    if (!n) return;
    n.textContent = msg; n.hidden = false;
    clearTimeout(n._t); n._t = setTimeout(function () { n.hidden = true; }, 3500);
  }
  function loadLib(force) {
    if (libLoading || (!force && lib && libRev === data.lib)) return;
    libLoading = true;
    fetch('/music/lib', {credentials: 'same-origin'}).then(function (r) { return r.json(); }).then(function (j) {
      lib = j; libRev = data.lib; libLoading = false; panelUpdate(data, true);
    }).catch(function () { libLoading = false; });
  }
  function trackOf(id) { return lib && lib.tracks.filter(function (x) { return x.id === id; })[0]; }

  function openWindow() {
    var w = window.open('/music/window', 'tt-music', 'popup=yes,width=440,height=820');
    if (w) try { w.focus(); } catch (e) { /* ничего */ }
    return w;
  }

  function buildFab() {
    if (fab || CFG.window) return;
    fab = doc.createElement('div');
    fab.className = 'mu-fab';
    fab.innerHTML = '<button type="button" class="mu-fab-btn" aria-label="Музыка" aria-expanded="false" aria-controls="mu-panel">' +
      '<svg viewBox="0 0 24 24" aria-hidden="true" class="mu-note"><path d="M9 17.5a3 3 0 1 1-2-2.83V5.5l11-2.5v11.5a3 3 0 1 1-2-2.83V7.2L9 8.8z"/></svg>' +
      '<span class="mu-fab-eq" aria-hidden="true"><i></i><i></i><i></i><i></i></span><span class="mu-fab-ring" aria-hidden="true"></span></button>' +
      '<span class="mu-fab-label" aria-hidden="true"></span>';
    panel = doc.createElement('div');
    panel.className = 'mu-panel'; panel.id = 'mu-panel'; panel.hidden = true;
    panel.setAttribute('role', 'dialog'); panel.setAttribute('aria-label', 'Музыка');
    doc.body.appendChild(fab); doc.body.appendChild(panel);
    var pos = {}; try { pos = JSON.parse(store('music:fab') || '{}'); } catch (e) { pos = {}; }
    place(pos.side === 'left' ? 'left' : 'right', typeof pos.y === 'number' ? pos.y : .62);
    var btn = fab.querySelector('.mu-fab-btn'), start = null;
    btn.addEventListener('pointerdown', function (e) {
      start = {x: e.clientX, y: e.clientY, moved: false};
      btn.setPointerCapture(e.pointerId);
    });
    btn.addEventListener('pointermove', function (e) {
      if (!start) return;
      if (!start.moved && Math.hypot(e.clientX - start.x, e.clientY - start.y) < 8) return;
      start.moved = true; dragging = true; fab.classList.add('drag');
      fab.style.top = Math.max(8, Math.min(innerHeight - 64, e.clientY - 26)) + 'px';
      fab.style.left = Math.max(4, Math.min(innerWidth - 56, e.clientX - 26)) + 'px'; fab.style.right = 'auto';
    });
    btn.addEventListener('pointerup', function (e) {
      if (!start) return;
      var moved = start.moved; start = null; dragging = false; fab.classList.remove('drag');
      if (moved) {                        // прилипает к ближнему краю, место запоминается
        var side = e.clientX < innerWidth / 2 ? 'left' : 'right', y = clamp((e.clientY - 26) / Math.max(1, innerHeight - 60));
        store('music:fab', JSON.stringify({side: side, y: y}));
        place(side, y);
        return;
      }
      toggle();
    });
    btn.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
    doc.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && open) { toggle(false); btn.focus(); }
    });
    doc.addEventListener('pointerdown', function (e) {
      if (open && !panel.contains(e.target) && !fab.contains(e.target)) toggle(false);
    });
    addEventListener('resize', function () { var p = {}; try { p = JSON.parse(store('music:fab') || '{}'); } catch (e2) { p = {}; } place(p.side || 'right', typeof p.y === 'number' ? p.y : .62); });
  }
  function place(side, y) {
    fab.dataset.side = side; panel.dataset.side = side;
    fab.style.left = side === 'left' ? '0px' : 'auto';
    fab.style.right = side === 'right' ? '0px' : 'auto';
    fab.style.top = Math.round(8 + y * Math.max(1, innerHeight - 76)) + 'px';
  }
  function toggle(on) {
    open = on == null ? !open : on;
    panel.hidden = !open;
    fab.classList.toggle('open', open);
    fab.querySelector('.mu-fab-btn').setAttribute('aria-expanded', open);
    if (open) { loadLib(); panelUpdate(data, true); placePanel(); }
  }
  function placePanel() {
    if (!panel || CFG.window || !open) return;
    var r = fab.getBoundingClientRect(), h = panel.offsetHeight;
    panel.style.top = Math.round(Math.max(8, Math.min(innerHeight - h - 8, r.top + r.height / 2 - h / 2))) + 'px';
  }

  function paintFab(t) {
    if (!fab || !data) return;
    var tr = data.track, playing = !!(tr && tr.playing);
    fab.classList.toggle('on', playing);
    fab.classList.toggle('ducked', !!(data.duck && data.duck.on));
    var lab = fab.querySelector('.mu-fab-label'), text = playing ? tr.title : '';
    if (lab.textContent !== text) lab.textContent = text;
    var warn = data.out && data.out.gm && !winAlive();
    fab.classList.toggle('warn', !!warn);
  }

  /* ---------- меню ---------- */
  var sections = {};
  function sec(name, key, html) {
    var el = panel.querySelector('[data-sec="' + name + '"]');
    if (!el) return;
    if (sections[name] === key) return;
    if (panel._busy && el.contains(panel._busy)) return;          // ползунок держат пальцем — не перерисовывать под ним
    sections[name] = key;
    el.innerHTML = html;
  }
  function skeleton() {
    panel.innerHTML =
      '<div class="mu-p-head"><b class="mu-p-title">' + ic('u-bell') + ' Музыка</b><span class="mu-sp"></span>' +
      '<button type="button" class="mu-ib" data-act="find" title="Поиск: фон, звук, трек, плейлист" aria-label="Поиск" aria-expanded="false" aria-controls="mu-find">' + ic('u-search') + '</button>' +
      '<a class="mu-ib" href="/music" title="Медиатека: загрузить треки, плейлисты, метки" aria-label="Медиатека">' + ic('u-gear') + '</a>' +
      (CFG.window ? '' : '<button type="button" class="mu-ib" data-act="window" title="Плеер в отдельном окне: не закрывается при переходе на другие страницы" aria-label="Открыть в окне">⧉</button>' +
       '<button type="button" class="mu-ib" data-act="close" aria-label="Закрыть">✕</button>') + '</div>' +
      '<div class="mu-flash" hidden role="status"></div>' +
      '<div class="mu-find" id="mu-find" hidden><label class="mu-find-f">' + ic('u-search') +
        '<input type="search" class="mu-find-in" placeholder="Найти: поле, гром, таверна…" aria-label="Найти фон, звук, трек или плейлист" autocomplete="off"></label>' +
        '<p class="mu-find-n" role="status"></p><div class="mu-find-tr"></div></div>' +
      '<div data-sec="where"></div><div data-sec="suggest"></div><div data-sec="now"></div>' +
      '<div class="mu-progress"><span class="mu-t0">0:00</span><input type="range" class="mu-seek" min="0" max="1000" value="0" aria-label="Перемотка"><span class="mu-t1">0:00</span></div>' +
      '<div data-sec="ctl"></div><div data-sec="mix"></div>' +
      '<details class="mu-box" open data-box="pl"><summary>Плейлисты</summary><div data-sec="pls"></div></details>' +
      '<details class="mu-box" data-box="tracks"><summary>Треки</summary><div data-sec="tracks"></div></details>' +
      '<details class="mu-box" open data-box="amb"><summary>Фон</summary><div data-sec="amb"></div></details>' +
      '<details class="mu-box" open data-box="sfx"><summary>Разовые звуки</summary><div data-sec="sfx"></div></details>' +
      '<details class="mu-box" data-box="set"><summary>Настройки</summary><div data-sec="set"></div></details>';
    sections = {};
    panel.querySelectorAll('details[data-box]').forEach(function (d) {
      var k = 'music:box:' + d.dataset.box, v = store(k);
      if (v === '1') d.open = true; else if (v === '0') d.open = false;
      d.addEventListener('toggle', function () { if (!find.on) store(k, d.open ? '1' : '0'); });   // поиск раскрывает разделы сам — не запоминаем
    });
    var seek = panel.querySelector('.mu-seek');
    seek.addEventListener('input', function () { seek._drag = true; paintProgress(now()); });
    seek.addEventListener('change', function () {
      var tr = data && data.track; seek._drag = false;
      if (tr && tr.end) control('seek', {pos: (tr.tin + seek.value / 1000 * (tr.end - tr.tin)).toFixed(2)});
    });
    panel.addEventListener('pointerdown', function (e) { if (e.target.type === 'range') panel._busy = e.target; });
    doc.addEventListener('pointerup', function () { setTimeout(function () { panel._busy = null; }, 400); });
    panel.addEventListener('click', onClick);
    panel.addEventListener('input', onInput);
    var fin = panel.querySelector('.mu-find-in');
    fin.addEventListener('input', function () { find.q = fin.value; applyFind(); });
    fin.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); findBar(false); } });
    if (find.q) { fin.value = find.q; panel.querySelector('.mu-find').hidden = false; }
    panel.addEventListener('change', onChange);
  }

  function chip(key, label, on, title) {
    return '<button type="button" class="mu-chip' + (on ? ' on' : '') + '" data-act="out" data-key="' + key + '" aria-pressed="' + !!on + '" title="' + esc(title) + '">' + label + '</button>';
  }
  function plTile(id, name, icon, count, on) {
    return '<button type="button" class="mu-tile' + (on ? ' on' : '') + '" data-act="play" data-pl="' + id + '"' + (count ? '' : ' data-empty="1"') + ' data-find="' + esc(norm(name)) + '">' +
      ic(icon) + '<span class="mu-tile-n">' + esc(name) + '</span><small>' + (count ? count : 'пусто') + '</small></button>';
  }

  function panelUpdate(d, force) {
    if (!d || !isGM()) return;
    if (!panel) {
      if (CFG.window) { panel = doc.getElementById('mu-panel'); panel.hidden = false; open = true; }
      else buildFab();
    }
    if (!panel.firstChild) skeleton();
    if (force) sections = {};
    if (lib && libRev !== d.lib) loadLib(true);
    if (!open) { paintFab(now()); return; }
    if (!lib) loadLib();
    var tr = d.track || null, o = d.out || {};
    var winNote = '';
    if (o.gm && !CFG.window && !winAlive()) winNote = '<p class="mu-note-warn">Звук у вас идёт из окна плеера, а оно закрыто. <button type="button" class="mu-link" data-act="window">Открыть окно</button></p>';
    else if (deaf(d)) winNote = '<p class="mu-note-warn">На этом компьютере звука нет: ' + (o.tv ? 'он идёт на телевизор, а экран телевизора сейчас не открыт' : '«У меня» выключено') +
      '. <button type="button" class="mu-link" data-act="out" data-key="gm" aria-pressed="false">Слушать у себя</button></p>';
    sec('where', JSON.stringify([o, winNote]),
      '<div class="mu-where"><span class="mu-lbl">Где звучит</span>' +
      chip('tv', ic('u-grid') + ' Телевизор', o.tv, 'Колонки телевизора') +
      chip('gm', ic('u-user') + ' У меня', o.gm, 'Колонки ноутбука Мастера: звук идёт из окна плеера') +
      chip('pl', ic('u-users') + ' У игроков', o.pl, 'Планшеты и телефоны игроков') + '</div>' + winNote);
    var sg = d.suggest, dismissed = sg && store('music:sug:' + sg.map + ':' + sg.pl) === '1';
    sec('suggest', JSON.stringify(dismissed ? null : sg), sg && !dismissed ? '<div class="mu-suggest">' + ic(sg.icon) +
      '<span>На телевизоре карта «' + esc(sg.map_title) + '». Включить «' + esc(sg.name) + '»?</span>' +
      '<button type="button" class="btn btn-small" data-act="play" data-pl="' + sg.pl + '">Включить</button>' +
      '<button type="button" class="mu-ib" data-act="sug-no" data-k="' + sg.map + ':' + sg.pl + '" aria-label="Не надо">✕</button></div>' : '');
    sec('now', JSON.stringify([tr && [tr.t, tr.title, tr.artist, tr.pl_name, tr.pl_icon, tr.playing], d.battle && d.battle.active]), tr
      ? '<div class="mu-now' + (tr.playing ? ' on' : '') + '"><div class="mu-cover" aria-hidden="true">' + ic(tr.pl_icon || 'u-bell') + '<span class="mu-cover-eq"><i></i><i></i><i></i><i></i><i></i></span></div>' +
        '<div class="mu-now-txt"><div class="mu-now-pl">' + esc(tr.pl_name) + (d.battle && d.battle.active ? ' (<b class="mu-battle">бой</b>)' : '') + '</div>' +
        '<div class="mu-now-t" title="' + esc(tr.title) + '">' + esc(tr.title) + '</div>' + (tr.artist ? '<div class="mu-now-a">' + esc(tr.artist) + '</div>' : '') + '</div></div>'
      : '<div class="mu-now mu-empty"><div class="mu-cover" aria-hidden="true">' + ic('u-bell') + '</div><div class="mu-now-txt"><div class="mu-now-t">Тишина</div>' +
        '<div class="mu-now-a">Выберите плейлист ниже' + (lib && !lib.all.length ? ', но сначала <a href="/music">загрузите музыку</a>' : '') + '.</div></div></div>');
    var rep = tr ? tr.repeat : 'all', REP = {all: ['↻', 'Повтор плейлиста'], one: ['↻¹', 'Повтор трека'], none: ['→', 'Без повтора']};
    sec('ctl', JSON.stringify([!!tr, tr && tr.playing, rep, tr && tr.shuffle, d.duck && d.duck.on]),
      '<div class="mu-ctl">' +
      '<button type="button" class="mu-cb" data-act="shuffle" aria-pressed="' + !!(tr && tr.shuffle) + '" title="Перемешать"' + (tr ? '' : ' disabled') + '>⇄</button>' +
      '<button type="button" class="mu-cb" data-act="prev" title="Назад" aria-label="Назад"' + (tr ? '' : ' disabled') + '>⏮</button>' +
      '<button type="button" class="mu-play' + (tr && tr.playing ? ' on' : '') + '" data-act="toggle" aria-label="' + (tr && tr.playing ? 'Пауза' : 'Играть') + '">' +
        '<svg viewBox="0 0 24 24" aria-hidden="true">' + (tr && tr.playing ? '<path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/>' : '<path d="M8 5l11 7-11 7z"/>') + '</svg></button>' +
      '<button type="button" class="mu-cb" data-act="next" title="Следующий" aria-label="Следующий"' + (tr ? '' : ' disabled') + '>⏭</button>' +
      '<button type="button" class="mu-cb" data-act="repeat" data-mode="' + rep + '" aria-pressed="' + (rep !== 'none') + '" title="' + REP[rep][1] + ' (нажмите, чтобы сменить)"' + (tr ? '' : ' disabled') + '>' + REP[rep][0] + '</button>' +
      '</div>');
    var duckOn = !!(d.duck && d.duck.on);
    sec('mix', JSON.stringify([d.vol, duckOn, d.duck && d.duck.lvl]),
      '<div class="mu-mix"><label class="mu-vol" title="Громкость музыки">' + volIcon(d.vol) + '<input type="range" min="0" max="100" value="' + d.vol + '" data-act="vol" aria-label="Громкость музыки"><output>' + d.vol + '</output></label>' +
      '<button type="button" class="mu-duck' + (duckOn ? ' on' : '') + '" data-act="duck" aria-pressed="' + duckOn + '" title="Тише на время рассказа (клавиша M)">' +
      (duckOn ? 'Вернуть громкость' : 'Тише') + ' <kbd>M</kbd></button></div>');
    if (lib) {
      var cur = tr ? tr.pl : undefined;
      sec('pls', JSON.stringify([libRev, cur, tr && tr.playing]),
        '<div class="mu-tiles">' + lib.playlists.map(function (p) { return plTile(p.id, p.name, p.icon, p.ids.length, tr && cur === p.id); }).join('') +
        plTile('', 'Вся музыка', 'u-bell', lib.all.length, tr && cur == null) + '</div>');
      sec('tracks', JSON.stringify([libRev, tr && tr.order, tr && tr.idx]), tr && tr.order.length
        ? '<ol class="mu-tracks">' + tr.order.map(function (id, i) {
            var x = trackOf(id) || {name: '…', dur: null};
            return '<li><button type="button" class="mu-tr' + (i === tr.idx ? ' on' : '') + '" data-act="jump" data-idx="' + i + '"><span>' + esc(x.name) + '</span><small>' + (x.dur ? fmt(x.dur) : '') + '</small></button></li>';
          }).join('') + '</ol>'
        : '<p class="mu-hint">Включите плейлист, и здесь появятся его треки.</p>');
      var amb = lib.tracks.filter(function (x) { return x.kind === 'ambient'; }), onL = {};
      (d.layers || []).forEach(function (l) { onL[l.t] = l; });
      var nOn = (d.layers || []).filter(function (l) { return l.on; }).length;
      var live = amb.filter(function (x) { return onL[x.id] && onL[x.id].on; });
      // звучащий фон — строками сверху (громкость и версии), ниже все фоны кнопками: нажали — включился или выключился
      sec('amb', JSON.stringify([libRev, d.layers && d.layers.map(function (l) { return [l.t, l.on, l.v]; })]), amb.length
        ? (live.length ? '<div class="mu-layers">' + live.map(function (x) {
            var l = onL[x.id];
            return '<div class="mu-layer on"><button type="button" class="mu-lt" data-act="layer" data-t="' + x.id + '" aria-pressed="true" title="Выключить">' +
              '<span class="mu-dot" aria-hidden="true"></span>' + esc(x.name) + '</button>' + vers(x) +
              '<label class="mu-vol mu-vol-l" title="Громкость этого фона">' + volIcon(l.v) +
              '<input type="range" min="0" max="100" value="' + l.v + '" data-act="layer-v" data-t="' + x.id + '" aria-label="Громкость: ' + esc(x.name) + '"><output>' + l.v + '</output></label></div>';
          }).join('') + '</div><button type="button" class="mu-link" data-act="layers-off">Выключить весь фон</button>' : '') +
          '<div class="mu-amb">' + amb.map(function (x) {
            var on = !!(onL[x.id] && onL[x.id].on);
            return '<button type="button" class="mu-ac' + (on ? ' on' : '') + '" data-act="layer" data-t="' + x.id + '" aria-pressed="' + on + '" data-find="' + findOf(x) + '"' +
              (!on && nOn >= 4 ? ' disabled title="Одновременно можно включить до четырёх слоёв"' : '') + '>' + esc(x.name) + '</button>';
          }).join('') + '</div>' +
          (!live.length && amb.some(function (x) { return x.vers > 1; }) ? '<p class="mu-hint">Включите фон — сверху появятся его громкость и версии 1, 2, 3.</p>' : '')
        : '<p class="mu-hint"><a href="/music?kind=ambient">Загрузите фон</a> (дождь, костёр, ветер, толпа): он звучит поверх музыки и сам идёт по кругу.</p>');
      var fx = lib.tracks.filter(function (x) { return x.kind === 'sfx'; });
      sec('sfx', JSON.stringify([libRev, d.sfx_vol]), fx.length
        ? '<div class="mu-sfx' + (fx.some(function (x) { return x.vers > 1; }) ? ' mu-sfx-v' : '') + '">' + fx.map(function (x) {
            var b = '<button type="button" class="mu-sb" data-act="sfx" data-t="' + x.id + '"' + (x.vers > 1 ? '' : ' data-find="' + findOf(x) + '"') + '>' + esc(x.name) + '</button>';
            return x.vers > 1 ? '<span class="mu-sfi" data-find="' + findOf(x) + '">' + b + vers(x) + '</span>' : b;
          }).join('') + '</div>' +
          (fx.some(function (x) { return x.vers > 1; }) ? '<p class="mu-hint">Цифра — версия звука: нажмите, чтобы выбрать и послушать у себя. Кнопка с названием играет выбранную там, где включён звук («Где звучит» вверху).</p>' : '') +
          '<label class="mu-vol mu-vol-s" title="Громкость разовых звуков">' + volIcon(d.sfx_vol) + '<input type="range" min="0" max="100" value="' + d.sfx_vol + '" data-act="sfx_vol" aria-label="Громкость разовых звуков"><output>' + d.sfx_vol + '</output></label>'
        : '<p class="mu-hint"><a href="/music?kind=sfx">Загрузите звуки</a> (гром, скрип двери, рык) и играйте их одним нажатием.</p>');
      var b = d.battle || {};
      sec('set', JSON.stringify([libRev, d.nowline, b.pl, b.auto, d.fade]),
        '<label class="switch sw-line"><input type="checkbox" data-act="nowline"' + (d.nowline ? ' checked' : '') + '><span class="slider"></span> Название трека у игроков и на телевизоре</label>' +
        '<label class="switch sw-line"><input type="checkbox" data-act="battle-auto"' + (b.auto ? ' checked' : '') + '><span class="slider"></span> «Начать бой» включает плейлист боя, после боя возвращается прежняя музыка</label>' +
        '<label class="mu-field">Плейлист боя <select data-act="battle-pl"><option value="">— нет —</option>' +
        lib.playlists.map(function (p) { return '<option value="' + p.id + '"' + (b.pl === p.id ? ' selected' : '') + '>' + esc(p.name) + '</option>'; }).join('') + '</select></label>' +
        '<label class="mu-field">Смена плейлиста <input type="range" min="0" max="10" step="0.5" value="' + d.fade + '" data-act="fade" aria-label="Длина перехода при смене плейлиста"><output>' + d.fade + ' с</output></label>');
    }
    applyFind();
    paintProgress(now());
    placePanel();
  }
  /* ---------- поиск по меню: плейлисты, фон, разовые звуки, треки ---------- */
  var find = {on: false, q: '', last: '', prev: null};
  function norm(s) { return String(s || '').toLowerCase().replace(/ё/g, 'е'); }
  function findOf(x) { return esc(norm(x.name + ' ' + (x.tags || []).join(' '))); }
  function findBar(on) {
    var bar = panel.querySelector('.mu-find'), btn = panel.querySelector('[data-act="find"]'), fin = bar.querySelector('.mu-find-in');
    bar.hidden = !on; btn.setAttribute('aria-expanded', String(on));
    if (on) { fin.focus(); fin.select(); return; }
    fin.value = find.q = ''; applyFind(); btn.focus();
  }
  function applyFind() {
    if (!panel || !panel.firstChild) return;
    var words = norm(find.q).split(/\s+/).filter(Boolean), on = !!words.length, n = 0;
    var hit = function (s) { return words.every(function (w) { return s.indexOf(w) >= 0; }); };
    panel.classList.toggle('mu-finding', on);
    if (on && !find.on) {                       // начали искать: запомнить, какие разделы были раскрыты
      find.prev = {};
      panel.querySelectorAll('details[data-box]').forEach(function (d) { find.prev[d.dataset.box] = d.open; });
    }
    find.on = on;
    var fresh = find.q !== find.last;            // разделы раскрываем, только когда меняется запрос: закрытый вручную не открывается сам
    find.last = find.q;
    panel.querySelectorAll('[data-find]').forEach(function (el) {
      var ok = !on || hit(el.dataset.find);
      el.classList.toggle('mu-off', !ok);
      if (on && ok) n++;
    });
    var tracks = on && lib ? lib.tracks.filter(function (x) { return x.kind === 'music' && hit(norm(x.name + ' ' + x.artist + ' ' + (x.tags || []).join(' '))); }) : [];
    var box = panel.querySelector('.mu-find-tr');
    box.innerHTML = tracks.length ? '<ol class="mu-tracks">' + tracks.slice(0, 12).map(function (x) {
      return '<li><button type="button" class="mu-tr" data-act="find-play" data-t="' + x.id + '" title="Включить: «Вся музыка» с этого трека"><span>' + esc(x.name) +
        (x.artist ? ', ' + esc(x.artist) : '') + '</span><small>' + (x.dur ? fmt(x.dur) : '') + '</small></button></li>';
    }).join('') + '</ol>' : '';
    n += tracks.length;
    panel.querySelectorAll('details[data-box]').forEach(function (d) {
      if (on) { if (fresh && !d.open && d.querySelector('[data-find]:not(.mu-off)')) d.open = true; }
      else if (find.prev && d.dataset.box in find.prev) d.open = find.prev[d.dataset.box];
    });
    if (!on) find.prev = null;
    var msg = panel.querySelector('.mu-find-n');
    msg.textContent = on ? (n ? 'Найдено: ' + n : 'Ничего не нашлось. Ищите по названию или метке: «дождь», «таверна», «дверь».') : '';
  }

  function vers(x) {               // версии встроенного звука: 1, 2, 3…
    if (!(x.vers > 1)) return '';
    var h = '';
    for (var i = 0; i < x.vers; i++) {
      h += '<button type="button" class="mu-v' + (i === x.take ? ' on' : '') + '" data-act="take" data-t="' + x.id + '" data-i="' + i + '" aria-pressed="' + (i === x.take) + '" aria-label="Версия ' + (i + 1) + '">' + (i + 1) + '</button>';
    }
    return '<span class="mu-vers" role="group" aria-label="Версии: ' + esc(x.name) + '">' + h + '</span>';
  }
  var hear = null;
  function listen(x) {             // версия разового звука — послушать у себя, не на телевизоре
    if (hear) kill(hear);
    hear = new Audio(x.src);
    hear.volume = Math.min(1, curve((data.sfx_vol || 0) / 100) * (x.gain || 100) / 100);
    hear.play().catch(function () {});
  }
  function setTake(b) {
    var x = trackOf(+b.dataset.t), i = +b.dataset.i;
    if (!x) return;
    (i === x.take ? Promise.resolve(null) : post('/music/track/' + x.id + '/take', {i: i})).then(function (j) {
      if (j && !j.ok) { flash(j.error || 'Не получилось сменить версию.'); return; }
      if (j) { lib = j.lib; libRev = j.music.lib; Music.update(j.music, role); panelUpdate(data, true); }
      var y = trackOf(x.id);
      if (y && y.kind === 'sfx') listen(y);
    });
  }
  function volCh(v) { return v <= 0 ? '🔇' : v < 40 ? '🔈' : v < 75 ? '🔉' : '🔊'; }
  function volIcon(v) { return '<span class="mu-vi" aria-hidden="true">' + volCh(v) + '</span>'; }

  function paintProgress(t) {
    if (!panel || !open || !data) return;
    var tr = data.track, seek = panel.querySelector('.mu-seek');
    if (!seek) return;
    var t0 = panel.querySelector('.mu-t0'), t1 = panel.querySelector('.mu-t1');
    if (!tr || !tr.end) { seek.disabled = !tr; seek.value = 0; seek.style.setProperty('--p', '0%'); t0.textContent = tr ? fmt((tr.pos || 0) - (tr.tin || 0)) : '0:00'; t1.textContent = tr && tr.dur ? fmt(tr.dur) : '—:—'; return; }
    seek.disabled = false;
    var len = tr.end - tr.tin, pos = tr.playing && tr.at != null ? tr.off + Math.max(0, t - tr.at) : tr.pos;
    pos = Math.max(0, Math.min(len, pos - tr.tin));
    if (seek._drag) pos = seek.value / 1000 * len;
    else seek.value = Math.round(pos / len * 1000);
    seek.style.setProperty('--p', (pos / len * 100) + '%');
    t0.textContent = fmt(pos); t1.textContent = '−' + fmt(len - pos);
  }

  var throttle = {};
  function later(key, fn) { clearTimeout(throttle[key]); throttle[key] = setTimeout(fn, 180); }
  function onClick(e) {
    var b = e.target.closest('[data-act]');
    if (!b || b.tagName === 'INPUT' || b.tagName === 'SELECT') return;
    var act = b.dataset.act;
    if (act === 'close') return toggle(false);
    if (act === 'window') return openWindow();
    if (act === 'sug-no') { store('music:sug:' + b.dataset.k, '1'); sections.suggest = null; return panelUpdate(data); }
    if (act === 'out') {
      var on = b.getAttribute('aria-pressed') !== 'true';
      if (b.dataset.key === 'gm' && on && !CFG.window && !winAlive()) {
        // звук у Мастера идёт из окна плеера: в первый раз за сессию предупреждаем, дальше окно открывается сразу
        var seen = false; try { seen = sessionStorage.getItem('music:gm-note') === '1'; } catch (er) { /* ничего */ }
        if (!seen) {
          if (!window.confirm('Звук «У меня» идёт из отдельного окна плеера, сейчас оно откроется. Пока окно открыто (его можно свернуть), музыка звучит из колонок этого компьютера.')) return;
          try { sessionStorage.setItem('music:gm-note', '1'); } catch (er) { /* ничего */ }
        }
        openWindow();
      }
      return control('out', {key: b.dataset.key, on: on ? 1 : 0});
    }
    if (act === 'play') {
      if (b.dataset.empty) { flash('В этом плейлисте пока нет треков: в медиатеке добавьте их или поставьте трекам метку «' + (b.querySelector('.mu-tile-n') || b).textContent.toLowerCase() + '».'); return; }
      return control('play', {pl: b.dataset.pl});
    }
    if (act === 'repeat') return control('repeat', {mode: {all: 'one', one: 'none', none: 'all'}[b.dataset.mode]});
    if (act === 'shuffle') return control('shuffle', {on: b.getAttribute('aria-pressed') === 'true' ? 0 : 1});
    if (act === 'duck') return control('duck', {on: data.duck && data.duck.on ? 0 : 1});
    if (act === 'jump') return control('jump', {idx: b.dataset.idx});
    if (act === 'layer') return control('layer', {t: b.dataset.t, on: b.getAttribute('aria-pressed') === 'true' ? 0 : 1});
    if (act === 'layers-off') return control('layers_off');
    if (act === 'take') return setTake(b);
    if (act === 'find') return findBar(panel.querySelector('.mu-find').hidden);
    if (act === 'find-play') return control('play', {pl: '', t: b.dataset.t});
    if (act === 'sfx' || act === 'play' || act === 'layer' && b.getAttribute('aria-pressed') !== 'true') hush();
    if (act === 'sfx') { b.classList.remove('hit'); void b.offsetWidth; b.classList.add('hit'); return control('sfx', {t: b.dataset.t}); }
    if (act === 'toggle' || act === 'next' || act === 'prev') return control(act);
  }
  function onInput(e) {
    var el = e.target, act = el.dataset && el.dataset.act;
    if (!act || el.type !== 'range') return;
    var o = el.parentNode.querySelector('output');
    if (o) o.textContent = el.value + (act === 'fade' ? ' с' : '');
    var vi = el.parentNode.querySelector('.mu-vi');
    if (vi) vi.textContent = volCh(+el.value);
    if (act === 'vol' || act === 'sfx_vol') { data[act] = +el.value; later(act, function () { control(act, {v: el.value}); }); }
    if (act === 'layer-v') later('l' + el.dataset.t, function () { control('layer', {t: el.dataset.t, v: el.value}); });
  }
  function onChange(e) {
    var el = e.target, act = el.dataset && el.dataset.act;
    if (!act) return;
    if (act === 'nowline') control('nowline', {on: el.checked ? 1 : 0});
    if (act === 'battle-auto') control('battle', {auto: el.checked ? 1 : 0});
    if (act === 'battle-pl') control('battle', {pl: el.value});
    if (act === 'fade') control('fade', {v: el.value});
  }

  // «Тише» — клавиша M (если не печатают)
  doc.addEventListener('keydown', function (e) {
    if (!isGM() || e.code !== 'KeyM' || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
    var a = doc.activeElement;
    if (a && (a.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== 'range' && a.type !== 'checkbox')) return;
    e.preventDefault();
    control('duck', {on: data && data.duck && data.duck.on ? 0 : 1});
  });

  /* ---------- окно плеера: свой опрос, звук «У меня» ---------- */
  if (CFG.window) {
    role = 'win';
    var beat = function () { store('music:win', String(Date.now())); };
    beat(); setInterval(beat, 1000);
    addEventListener('pagehide', function () { store('music:win', '0'); });
    var poll = function () {
      fetch('/music/state', {credentials: 'same-origin'}).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) { if (j) { role = 'win'; Music.update(j, 'win'); } })
        .catch(function () { /* сеть — попробуем снова */ }).then(function () { setTimeout(poll, 1500); });
    };
    poll();
  }
  // пока окно не настроено, роль 'gm' приходит из live.js; кнопка появляется сразу
  if (CFG.gm && !CFG.window) {
    role = 'gm';
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', buildFab); else buildFab();
  }
})();
