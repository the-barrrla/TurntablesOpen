/* Вступление перед сессией: заставка, хайлайт (катсцена из кадров) и песня на весь экран.
   Сервер присылает таймлайн и момент старта (turntables/session_prep.py), экран сам считает, где он сейчас:
   так телевизор и планшеты идут синхронно, а переподключившийся экран продолжает с того же места.
   Intro.update(данные, роль) — из опроса (live.js: gm, pl; tv.js: tv).  Intro.play(данные) — предпросмотр и пересмотр
   на этом устройстве.  Оформление — static/intro.css. */
(function () {
  'use strict';
  var doc = document;
  var Intro = window.Intro = window.Intro || {};
  var live = null, local = null, watch = false;     // live — из опроса, local — предпросмотр; watch — Мастер смотрит у себя
  var root = null, bar = null, built = '', audios = {}, played = {}, unlockBtn = null, timer = null, lastHl = -1;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function fmt(s) { s = Math.max(0, Math.floor(s || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
  function reduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches || doc.documentElement.classList.contains('fx-reduced'); }
  function nowSec() { return Date.now() / 1000; }
  function cur() { return local || live; }
  function elapsed(r) { return r.paused != null ? r.paused : Math.max(0, nowSec() + r.offset - r.t); }
  function role(r) { return r === local ? 'preview' : (r.role === 'gm' && watch ? 'preview' : r.role); }
  function fits(where, who) {
    if (who === 'preview') return true;
    if (who === 'tv') return where === 'tv' || where === 'all';
    if (who === 'pl') return where === 'players' || where === 'all';
    return false;                                   // Мастер — только пульт, пока не нажал «Смотреть»
  }
  function soundOn() {
    if (window.TV) return true;
    try { return localStorage.getItem('sig:sound') !== '0'; } catch (e) { return true; }
  }
  function baseVol() { return soundOn() ? (window.FX && FX.volume ? FX.volume() : 70) / 100 : 0; }

  /* ---------- звук: <audio> на каждый звучащий файл, сверка с таймлайном ---------- */
  function sound(key, src, target, vol, loop, running) {
    var a = audios[key];
    if (!a) {
      a = audios[key] = new Audio(src);
      a.preload = 'auto'; a.loop = !!loop; a._k = key;
    }
    a._used = true;
    a.volume = Math.max(0, Math.min(1, vol));
    var dur = a.duration;
    if (!loop && dur && isFinite(dur) && target >= dur) { if (!a.paused) a.pause(); return; }
    if (loop && dur && isFinite(dur)) target = target % dur;
    if (Math.abs((a.currentTime || 0) - target) > .6 && a.readyState > 0) { try { a.currentTime = target; } catch (e) { /* ещё грузится */ } }
    if (running && a.paused) {
      if (a.readyState === 0) { try { a.currentTime = target; } catch (e) { /* позже */ } }
      var p = a.play();
      if (p && p.catch) p.catch(function () { askUnlock(); });
    } else if (!running && !a.paused) a.pause();
  }
  function sweepAudio() {
    Object.keys(audios).forEach(function (k) {
      var a = audios[k];
      if (!a._used) { a.pause(); a.removeAttribute('src'); a.load(); delete audios[k]; }
      else a._used = false;
    });
  }
  function askUnlock() {
    if (unlockBtn || window.TV && !doc.getElementById('tv-start').hidden) return;
    unlockBtn = doc.createElement('button');
    unlockBtn.type = 'button'; unlockBtn.className = 'intro-unlock';
    unlockBtn.innerHTML = '<span aria-hidden="true">🔊</span> Нажмите, чтобы включить звук';
    unlockBtn.addEventListener('click', function () {
      Object.keys(audios).forEach(function (k) { audios[k].play().catch(function () {}); });
      document.querySelectorAll('.intro video').forEach(function (v) { v.play().catch(function () {}); });
      unlockBtn.remove(); unlockBtn = null;
    });
    doc.body.appendChild(unlockBtn);
  }

  /* ---------- песня ---------- */
  function fakePeaks(seed, n) {
    var out = [], h = 0;
    for (var i = 0; i < seed.length; i++) h = (h * 31 + seed.charCodeAt(i)) | 0;
    for (var j = 0; j < n; j++) {
      h = (h * 1103515245 + 12345) | 0;
      out.push(.25 + .55 * Math.abs(Math.sin(j * .31 + (h % 7))) * (.7 + .3 * ((h >>> 8) % 100) / 100));
    }
    return out;
  }
  function wavePeaks(st) {
    var p = st.peaks && st.peaks.length > 10 ? st.peaks : fakePeaks(st.title + st.artist, 160);
    var n = window.innerWidth < 700 ? 80 : 160, out = [];
    // только отрезок песни, который звучит (с «начать с секунды»)
    var dur = st.length + st.start, from = dur ? st.start / dur : 0;
    for (var i = 0; i < n; i++) {
      var a = Math.floor((from + (1 - from) * i / n) * p.length), b = Math.max(a + 1, Math.floor((from + (1 - from) * (i + 1) / n) * p.length)), m = 0;
      for (var k = a; k < b && k < p.length; k++) m = Math.max(m, p[k]);
      out.push(Math.max(.06, m));
    }
    return out;
  }
  function songHTML(st, r) {
    var peaks = wavePeaks(st), bars = peaks.map(function (h) { return '<i style="--h:' + (h * 100).toFixed(1) + '%"></i>'; }).join('');
    var lv = ''; for (var i = 0; i < 28; i++) lv += '<i></i>';
    var cover = st.cover_src ? '<img src="' + esc(st.cover_src) + '" alt="">' :
      '<div class="is-nocover" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg></div>';
    var ses = r.session || {};
    return '<div class="intro-song">' +
      (st.cover_src ? '<div class="is-bg" style="background-image:url(\'' + esc(st.cover_src) + '\')"></div>' : '<div class="is-bg none"></div>') +
      '<div class="is-main"><div class="is-left"><div class="is-cover">' + cover + '</div><div class="is-live" aria-hidden="true">' + lv + '</div></div>' +
      '<div class="is-info"><div class="is-kicker">' + (ses.number != null ? 'Песня сессии ' + esc(ses.number) : 'Песня сессии') + '</div>' +
      '<div class="is-title">' + esc(st.title) + '</div>' + (st.artist ? '<div class="is-artist">' + esc(st.artist) + '</div>' : '') + '</div></div>' +
      '<div class="is-track"><div class="is-wave" aria-hidden="true"><div class="is-bars">' + bars + '</div><div class="is-bars on">' + bars + '</div></div>' +
      '<div class="is-times"><span class="is-pos">0:00</span><span>' + fmt(st.length) + '</span></div></div></div>';
  }
  function paintSong(st, e) {
    var pos = Math.max(0, Math.min(st.length, e - st.t0)), frac = st.length ? pos / st.length : 0;
    var on = root.querySelector('.is-bars.on'); if (on) on.style.clipPath = 'inset(0 ' + ((1 - frac) * 100).toFixed(2) + '% 0 0)';
    var p = root.querySelector('.is-pos'); if (p) p.textContent = fmt(pos);
    var bars = root.querySelectorAll('.is-live i');
    if (bars.length) {
      var peaks = st._lp || (st._lp = st.peaks && st.peaks.length > 10 ? st.peaks : fakePeaks(st.title, 200));
      var idx = Math.floor((st.start + pos) / (st.length + st.start) * peaks.length), t = e * 6;
      bars.forEach(function (b, i) {
        var pk = peaks[Math.min(peaks.length - 1, Math.max(0, idx + i - 14))] || .3;
        var h = (cur().paused != null || reduced()) ? pk * .5 : pk * (.45 + .55 * Math.abs(Math.sin(t + i * .9) * Math.cos(t * .37 + i)));
        b.style.height = Math.max(6, h * 100).toFixed(1) + '%';
      });
    }
  }
  function songVol(st, e) {
    var v = 1, into = e - st.t0, left = st.aend - e;
    if (st.fade_in > 0) v = Math.min(v, into / st.fade_in);
    if (st.fade_out > 0) v = Math.min(v, left / st.fade_out);
    return Math.max(0, Math.min(1, v));
  }

  /* ---------- хайлайт ---------- */
  function hlHTML(st) {
    return '<div class="intro-hl' + (st.bars ? ' bars' : '') + '">' + st.frames.map(function (fr, i) {
      var media = '';
      if (fr.src && fr.kind === 'video') media = '<video class="ih-media" src="' + esc(fr.src) + '" playsinline preload="auto" muted></video>';
      else if (fr.src) media = '<img class="ih-media kb' + (i % 2) + '" src="' + esc(fr.src) + '" alt="">';
      var lines = (fr.text || '').split('\n').filter(function (x) { return x.trim(); });
      return '<div class="ih-frame' + (media ? '' : ' textonly') + '" data-i="' + i + '" style="--dur:' + fr.dur + 's">' + media +
        (lines.length ? '<div class="ih-text">' + lines.map(function (l, k) { return '<span style="--k:' + k + '">' + esc(l) + '</span>'; }).join('') + '</div>' : '') + '</div>';
    }).join('') + '</div>';
  }
  function paintHl(st, e, hears, running) {
    var he = e - st.t0, idx = -1;
    st.frames.forEach(function (fr, i) { if (he >= fr.t0 && he < fr.t0 + fr.dur) idx = i; });
    if (idx < 0) idx = st.frames.length - 1;
    root.querySelectorAll('.ih-frame').forEach(function (el) {
      var i = +el.dataset.i, fr = st.frames[i], on = i === idx, into = he - fr.t0;
      if (on && !el.classList.contains('on')) {
        el.style.setProperty('--late', (-Math.max(0, into)).toFixed(2) + 's');
        el.classList.add('on');
      } else if (!on && el.classList.contains('on')) el.classList.remove('on');
      var v = el.querySelector('video');
      if (v) {
        if (on) {
          v.muted = !hears; v.volume = baseVol();
          if (v.readyState > 0 && Math.abs(v.currentTime - into) > .6 && (!v.duration || into < v.duration)) { try { v.currentTime = Math.max(0, into); } catch (er) { /* позже */ } }
          if (running && v.paused) { var p = v.play(); if (p && p.catch) p.catch(function () { if (hears) askUnlock(); }); }
          if (!running && !v.paused) v.pause();
        } else if (!v.paused) v.pause();
      }
    });
    if (hears) st.frames.forEach(function (fr, i) {
      (fr.sounds || []).forEach(function (s, j) {
        var start = fr.t0 + s.at, stop = s.loop ? fr.t0 + fr.dur : st.dur;
        if (he >= start && he < stop && s.src) sound('h' + i + '-' + j, s.src, he - start, baseVol() * s.vol, s.loop, running);
      });
    });
    lastHl = idx;
  }

  /* ---------- кадр ---------- */
  function ensureRoot() {
    if (root) return root;
    root = doc.createElement('div');
    root.className = 'intro'; root.setAttribute('role', 'dialog'); root.setAttribute('aria-label', 'Вступление к сессии');
    root.hidden = true;
    doc.body.appendChild(root);
    return root;
  }
  function stepAt(r, e) {
    for (var i = 0; i < r.steps.length; i++) { var s = r.steps[i]; if (s.dur > 0 && e >= s.t0 && e < s.t0 + s.dur) return i; }
    return -1;
  }
  function tick() {
    var r = cur();
    if (!r) { teardown(); return; }
    var e = elapsed(r), who = role(r), running = r.paused == null;
    if (e > r.end + .6 || r.stopped) {
      if (r === local) { local = null; teardown(); if (live) tick(); return; }
      teardown(); return;
    }
    ensureRoot();
    var i = stepAt(r, e), st = i >= 0 ? r.steps[i] : null;
    var key = r.id + ':' + i;
    // заставка — сцена из static/fx.js, один раз на шаг
    if (st && st.type === 'splash') {
      if (fits(st.screen, who) && !played[key] && e - st.t0 < 1.5 && window.FX) {
        played[key] = 1;
        FX.scene('session-start', {number: st.number, sub: st.sub, chapter: st.chapter, title: st.title, date: st.date, epigraph: st.epigraph, book: st.book, force: true});     // «Новая глава»: static/fx-moments.js
      }
      root.hidden = true; built = key;
    } else if (st && fits(st.screen, who)) {
      if (built !== key) {
        root.innerHTML = st.type === 'song' ? songHTML(st, r) : hlHTML(st);
        root.dataset.type = st.type; built = key; lastHl = -1;
        root.hidden = false;
        requestAnimationFrame(function () { root.classList.add('in'); });
      }
      root.classList.toggle('paused', !running);
    } else if (built !== key) {
      root.classList.remove('in'); root.hidden = true; root.innerHTML = ''; built = key;
    }
    // песни: звучат от t0 до aend, в том числе «фоном» под другими блоками
    r.steps.forEach(function (s) {
      if (s.type !== 'song' || !s.src || !fits(s.sound, who)) return;
      if (e >= s.t0 && e < s.aend) sound('song-' + r.id + '-' + s.t0, s.src, s.start + (e - s.t0), baseVol() * songVol(s, e), false, running);
    });
    if (st && !root.hidden) {
      if (st.type === 'song') paintSong(st, e);
      else if (st.type === 'highlight') paintHl(st, e, fits(st.sound, who), running);
    } else if (st && st.type === 'highlight' && fits(st.sound, who)) {
      // экран не показывает хайлайт, но звук его — здесь (например, шёпот только на планшетах)
      var he = e - st.t0;
      st.frames.forEach(function (fr, fi) {
        (fr.sounds || []).forEach(function (s, j) {
          var start = fr.t0 + s.at, stop = s.loop ? fr.t0 + fr.dur : st.dur;
          if (he >= start && he < stop && s.src) sound('h' + fi + '-' + j, s.src, he - start, baseVol() * s.vol, s.loop, running);
        });
      });
    }
    sweepAudio();
    paintBar(r, e, i);
  }
  function teardown() {
    Object.keys(audios).forEach(function (k) { audios[k]._used = false; });
    sweepAudio();
    if (root) {
      root.classList.remove('in');
      var old = root; root = null; built = '';
      setTimeout(function () { old.remove(); }, reduced() ? 0 : 700);
    }
    if (bar) { bar.remove(); bar = null; }
    if (unlockBtn) { unlockBtn.remove(); unlockBtn = null; }
    if (timer) { clearInterval(timer); timer = null; }
  }
  function run() { if (!timer) timer = setInterval(tick, 90); tick(); }

  /* ---------- пульт Мастера и закрытие предпросмотра ---------- */
  var NAMES = {splash: 'Заставка', highlight: 'Хайлайт', song: 'Песня'};
  function paintBar(r, e, i) {
    var who = r === local ? 'local' : r.role;
    if (who !== 'gm' && who !== 'local') { if (bar) { bar.remove(); bar = null; } return; }
    if (!bar) {
      bar = doc.createElement('div');
      bar.className = 'intro-bar' + (who === 'local' ? ' local' : '');
      bar.setAttribute('role', 'toolbar'); bar.setAttribute('aria-label', 'Управление вступлением');
      bar.innerHTML = '<span class="ib-title">' + (who === 'local' ? (r.replay ? 'Пересмотр' : 'Предпросмотр') : (r.preview ? 'На телевизоре (предпросмотр)' : 'Вступление')) + '</span>' +
        '<span class="ib-steps"></span><span class="ib-time"></span>' +
        '<button type="button" data-ia="toggle"></button><button type="button" data-ia="skip">⏭ Пропустить</button>' +
        (who === 'gm' ? '<button type="button" data-ia="music_off">Без музыки</button><button type="button" data-ia="watch" aria-pressed="false">Смотреть здесь</button>' : '') +
        '<button type="button" data-ia="stop">' + (who === 'local' ? '✕ Закрыть' : '■ Остановить') + '</button>';
      bar.addEventListener('click', onBar);
      doc.body.appendChild(bar);
    }
    var paused = r.paused != null;
    bar.querySelector('[data-ia=toggle]').textContent = paused ? '▶ Дальше' : '⏸ Пауза';
    var w = bar.querySelector('[data-ia=watch]'); if (w) w.setAttribute('aria-pressed', watch ? 'true' : 'false');
    var steps = r.steps.map(function (s, k) {
      var n = NAMES[s.type] + (s.type === 'song' && s.mode === 'under' ? ' (фоном)' : '');
      var state = k === i ? ' now' : (s.t0 + s.dur <= e && (s.dur > 0 || s.aend <= e) ? ' done' : '');
      return '<i class="' + state + '">' + n + '</i>';
    }).join('<span aria-hidden="true">→</span>');
    var box = bar.querySelector('.ib-steps'); if (box.innerHTML !== steps) box.innerHTML = steps;
    bar.querySelector('.ib-time').textContent = fmt(e) + ' / ' + fmt(r.end);
    bar.classList.toggle('top', !!(root && !root.hidden));
  }
  function localControl(r, action) {
    var e = elapsed(r);
    if (action === 'pause') r.paused = e;
    else if (action === 'resume') { r.t = nowSec() + r.offset - r.paused; r.paused = null; }
    else if (action === 'stop') r.stopped = true;
    else if (action === 'skip') {
      var i = stepAt(r, e);
      if (i < 0) { r.steps.forEach(function (s) { if (s.type === 'song' && e >= s.t0 && e < s.aend) s.aend = e; }); }
      else {
        var s = r.steps[i], oldEnd = s.t0 + s.dur, cut = oldEnd - e;
        s.dur = e - s.t0; if (s.type === 'song' && s.mode === 'full') s.aend = e;
        r.steps.forEach(function (x) { if (x !== s && x.t0 >= oldEnd - 1e-6) { x.t0 -= cut; if (x.aend != null) x.aend -= cut; } });
      }
      r.end = Math.max.apply(null, r.steps.map(function (x) { return Math.max(x.t0 + x.dur, x.aend || 0); }).concat([0]));
    }
  }
  function onBar(ev) {
    var b = ev.target.closest('[data-ia]'); if (!b) return;
    var r = cur(); if (!r) return;
    var action = b.dataset.ia;
    if (action === 'toggle') action = r.paused != null ? 'resume' : 'pause';
    if (action === 'watch') { watch = !watch; built = ''; tick(); return; }
    if (r === local) { localControl(r, action); tick(); return; }
    var fd = new FormData();
    fd.append('csrf_token', (window.LIVE && LIVE.csrf) || ''); fd.append('action', action);
    b.disabled = true;
    fetch(r.control, {method: 'POST', body: fd, credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}})
      .then(function (x) { return x.json(); }).then(function (j) { Intro.update(j.intro || null, 'gm'); })
      .catch(function () { /* следующий опрос покажет */ }).then(function () { b.disabled = false; });
  }
  doc.addEventListener('keydown', function (e) { if (e.key === 'Escape' && local) { local.stopped = true; tick(); } });

  /* ---------- вход ---------- */
  function prepare(p) {
    var r = JSON.parse(JSON.stringify(p));
    r.offset = (p.now || nowSec()) - nowSec();
    return r;
  }
  Intro.update = function (p, who) {
    if (!p) { if (live) { live = null; if (!local) teardown(); } return; }
    var same = live && live.id === p.id;
    live = prepare(p); live.role = who || p.role;
    if (!same) { built = ''; if (bar && !local) { bar.remove(); bar = null; } }
    run();
  };
  Intro.play = function (p, opts) {      // предпросмотр Мастера или пересмотр: только на этом устройстве
    teardown();
    local = prepare(p); local.role = 'preview'; local.replay = !!(opts && opts.replay);
    played = {}; built = '';
    run();
  };
  Intro.active = function () { return !!cur(); };
})();
