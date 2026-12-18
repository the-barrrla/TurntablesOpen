/* Подготовка сессии (templates/session_prep.html): файлы сессии, порядок вступления, кадры хайлайта, предпросмотр.
   Звук разбирается прямо в браузере Мастера: длина, волна для плеера, название, исполнитель и обложка из тегов mp3. */
(function () {
  'use strict';
  var P = window.PREP, form = document.getElementById('prep-form');
  if (!P || !form) return;
  var files = P.files, csrf = form.querySelector('[name=csrf_token]').value;
  var list = document.getElementById('prep-files'), framesBox = document.getElementById('hl-frames');
  var framesInput = form.querySelector('[name=frames]'), frames = [];
  try { frames = JSON.parse(framesInput.value || '[]'); } catch (e) { frames = []; }

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; }); }
  function fmt(s) { s = Math.max(0, Math.round(s || 0)); return Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2); }
  function mb(n) { return n > 1048576 ? (n / 1048576).toFixed(1) + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ'; }
  function byId(id) { id = +id; return files.find(function (f) { return f.id === id; }); }
  function url(tpl, id) { return tpl.replace('/0/', '/' + id + '/'); }
  function dirty() { form.dispatchEvent(new Event('input', {bubbles: true})); }
  function post(u, body, json) {
    var opt = {method: 'POST', credentials: 'same-origin', headers: {'X-Requested-With': 'fetch'}};
    if (json) { var fd = new FormData(); fd.append('csrf_token', csrf); fd.append('data', JSON.stringify(body)); body = fd; }
    opt.body = body;
    return fetch(u, opt).then(function (r) { return r.json().catch(function () { return {ok: false, error: 'Ошибка ' + r.status}; }); });
  }

  /* ---------- файлы ---------- */
  function thumb(f) {
    if (f.kind === 'image') return '<img src="' + esc(f.url) + '" alt="" loading="lazy">';
    if (f.kind === 'video') return '<video src="' + esc(f.url) + '#t=0.5" muted preload="metadata"></video>';
    var cover = f.meta && f.meta.cover && byId(f.meta.cover);
    return cover ? '<img src="' + esc(cover.url) + '" alt="">' : '<span class="pf-note" aria-hidden="true">♪</span>';
  }
  function renderFiles() {
    list.innerHTML = files.length ? files.map(function (f) {
      var m = f.meta || {}, info = [P.kinds[f.kind], mb(f.size)];
      if (f.kind === 'audio') info.push(m.duration ? fmt(m.duration) : 'разбираю…');
      if (m.artist || m.title) info.push([m.artist, m.title].filter(Boolean).join(' — '));
      return '<li class="pf pf-' + f.kind + '" data-id="' + f.id + '"><div class="pf-thumb">' + thumb(f) + '</div>' +
        '<input class="pf-name" value="' + esc(f.name) + '" aria-label="Название файла" maxlength="120">' +
        '<span class="muted small">' + esc(info.join(' · ')) + '</span>' +
        (f.kind !== 'image' ? '<audio class="pf-play" src="' + esc(f.url) + '" preload="none" controls></audio>' : '') +
        '<button type="button" class="btn btn-small btn-ghost pf-del" aria-label="Удалить файл">✕</button></li>';
    }).join('') : '<li class="muted small">Файлов пока нет.</li>';
    list.querySelectorAll('.pf-video .pf-play').forEach(function (a) { a.remove(); });
    fillSelects();
    renderFrames();
    sums();
  }
  list.addEventListener('change', function (e) {
    var inp = e.target.closest('.pf-name'); if (!inp) return;
    var li = inp.closest('.pf'), f = byId(li.dataset.id), fd = new FormData();
    fd.append('csrf_token', csrf); fd.append('name', inp.value);
    post(url(P.edit, f.id), fd).then(function (j) { if (j.ok) { f.name = j.name; fillSelects(); renderFrames(); } });
  });
  list.addEventListener('click', function (e) {
    var b = e.target.closest('.pf-del'); if (!b) return;
    var f = byId(b.closest('.pf').dataset.id);
    if (!confirm('Удалить «' + f.name + '»? Его уберут и из вступления.')) return;
    var fd = new FormData(); fd.append('csrf_token', csrf);
    post(url(P.del, f.id), fd).then(function (j) {
      if (!j.ok) return;
      files = files.filter(function (x) { return x.id !== f.id; });
      frames.forEach(function (fr) { if (fr.file === f.id) fr.file = null; fr.sounds = (fr.sounds || []).filter(function (s) { return s.file !== f.id; }); });
      saveFrames(); renderFiles();
    });
  });

  var state = document.getElementById('prep-upload-state'), input = document.getElementById('prep-file');
  function upload(list) {
    if (!list || !list.length) return;
    var fd = new FormData(); fd.append('csrf_token', csrf);
    Array.prototype.forEach.call(list, function (f) { fd.append('file', f); });
    state.textContent = 'Загружаю: ' + list.length + '…';
    return post(form.dataset.upload, fd).then(function (j) {
      (j.files || []).forEach(function (f) { files.push(f); });
      state.textContent = (j.errors || []).concat(j.files && j.files.length ? ['Загружено: ' + j.files.length] : []).join(' ') || (j.error || '');
      input.value = ''; input.dispatchEvent(new Event('change'));      // зона загрузки (static/files.js) очищает список
      renderFiles();
      (j.files || []).forEach(function (f) { if (f.kind === 'audio') analyze(f); });
      return j.files || [];
    }).catch(function () { state.textContent = 'Не удалось загрузить. Проверьте связь.'; });
  }
  input.addEventListener('change', function () { upload(input.files); });

  /* ---------- разбор звука: длина, волна, теги ID3 ---------- */
  function text(bytes, enc) {
    var label = enc === 1 ? 'utf-16' : enc === 2 ? 'utf-16be' : enc === 3 ? 'utf-8' : 'latin1';
    try { return new TextDecoder(label).decode(bytes).replace(/\0+$/, '').replace(/^﻿/, '').trim(); } catch (e) { return ''; }
  }
  function id3(buf) {
    var b = new Uint8Array(buf), out = {};
    if (b.length < 10 || b[0] !== 73 || b[1] !== 68 || b[2] !== 51) return out;
    var ver = b[3], size = (b[6] << 21) | (b[7] << 14) | (b[8] << 7) | b[9], p = 10, end = Math.min(b.length, 10 + size);
    var idLen = ver === 2 ? 3 : 4, head = ver === 2 ? 6 : 10;
    while (p + head < end) {
      var id = String.fromCharCode.apply(null, b.subarray(p, p + idLen));
      if (!/^[A-Z0-9]+$/.test(id)) break;
      var n = ver === 2 ? (b[p + 3] << 16) | (b[p + 4] << 8) | b[p + 5]
        : ver === 4 ? (b[p + 4] << 21) | (b[p + 5] << 14) | (b[p + 6] << 7) | b[p + 7]
          : ((b[p + 4] << 24) | (b[p + 5] << 16) | (b[p + 6] << 8) | b[p + 7]) >>> 0;
      var d = b.subarray(p + head, p + head + n);
      if (id === 'TIT2' || id === 'TT2') out.title = text(d.subarray(1), d[0]);
      else if (id === 'TPE1' || id === 'TP1') out.artist = text(d.subarray(1), d[0]);
      else if (id === 'TALB' || id === 'TAL') out.album = text(d.subarray(1), d[0]);
      else if ((id === 'APIC' || id === 'PIC') && !out.cover) {
        var enc = d[0], q = 1, mime = 'image/jpeg';
        if (id === 'APIC') { var m0 = q; while (q < d.length && d[q] !== 0) q++; mime = text(d.subarray(m0, q), 0) || mime; q++; }
        else { mime = text(d.subarray(1, 4), 0).toLowerCase() === 'png' ? 'image/png' : 'image/jpeg'; q = 4; }
        q++;                                                              // тип картинки
        if (enc === 1 || enc === 2) { while (q + 1 < d.length && !(d[q] === 0 && d[q + 1] === 0)) q += 2; q += 2; }
        else { while (q < d.length && d[q] !== 0) q++; q++; }
        if (q < d.length) out.cover = new Blob([d.subarray(q)], {type: mime.indexOf('/') > 0 ? mime : 'image/' + mime});
      }
      p += head + n;
    }
    return out;
  }
  function peaksOf(audio, n) {
    var ch = audio.numberOfChannels, len = audio.length, step = Math.max(1, Math.floor(len / n)), out = [], max = 0;
    var data = []; for (var c = 0; c < ch; c++) data.push(audio.getChannelData(c));
    for (var i = 0; i < n; i++) {
      var sum = 0, cnt = 0, from = i * step, to = Math.min(len, from + step);
      for (var k = from; k < to; k += 64) { for (var c2 = 0; c2 < ch; c2++) { var v = data[c2][k]; sum += v * v; } cnt += ch; }
      var rms = cnt ? Math.sqrt(sum / cnt) : 0; out.push(rms); if (rms > max) max = rms;
    }
    return out.map(function (v) { return max ? Math.round(v / max * 1000) / 1000 : 0; });
  }
  function analyze(f) {
    var Ctx = window.AudioContext || window.webkitAudioContext; if (!Ctx) return;
    fetch(f.url, {credentials: 'same-origin'}).then(function (r) { return r.arrayBuffer(); }).then(function (buf) {
      var tags = id3(buf), ctx = new Ctx();
      return ctx.decodeAudioData(buf.slice(0)).then(function (audio) {
        ctx.close();
        var meta = {duration: audio.duration, peaks: peaksOf(audio, 240), title: tags.title || '', artist: tags.artist || '', album: tags.album || ''};
        if (!tags.cover) return meta;
        var fd = new FormData(); fd.append('csrf_token', csrf);
        fd.append('file', new File([tags.cover], 'Обложка — ' + f.name + (tags.cover.type === 'image/png' ? '.png' : '.jpg'), {type: tags.cover.type}));
        return post(form.dataset.upload, fd).then(function (j) {
          var img = (j.files || [])[0]; if (img) { files.push(img); meta.cover = img.id; }
          return meta;
        });
      });
    }).then(function (meta) {
      return post(url(P.meta, f.id), meta, true).then(function (j) { if (j.ok) { f.meta = j.meta; renderFiles(); songMeta(); } });
    }).catch(function () { f.meta = Object.assign({}, f.meta, {duration: f.meta && f.meta.duration || 0}); });
  }
  files.forEach(function (f) { if (f.kind === 'audio' && !(f.meta && f.meta.duration)) analyze(f); });

  /* ---------- выбор файлов ---------- */
  function options(kind, value, empty) {
    var ok = kind === 'visual' ? ['image', 'video'] : [kind];
    return '<option value="">' + esc(empty) + '</option>' + files.filter(function (f) { return ok.indexOf(f.kind) >= 0; }).map(function (f) {
      return '<option value="' + f.id + '"' + (+value === f.id ? ' selected' : '') + '>' + esc(f.name) + (kind === 'visual' && f.kind === 'video' ? ' (видео)' : '') + '</option>';
    }).join('');
  }
  function fillSelects() {
    form.querySelectorAll('select[data-files]').forEach(function (s) {
      var v = s.value || s.dataset.value || '';
      s.innerHTML = options(s.dataset.files, v, s.options[0] ? s.options[0].textContent : '—');
      s.dataset.value = s.value;
    });
  }
  function songMeta() {
    var f = byId(form.song_file.value), m = (f && f.meta) || {};
    form.song_title.placeholder = m.title || (f ? f.name : 'из файла');
    form.song_artist.placeholder = m.artist || '';
  }
  form.song_file.addEventListener('change', function () { form.song_file.dataset.value = form.song_file.value; songMeta(); sums(); });

  /* ---------- кадры хайлайта ---------- */
  function saveFrames() { framesInput.value = JSON.stringify(frames); }
  function renderFrames() {
    framesBox.innerHTML = frames.map(function (fr, i) {
      var f = byId(fr.file), pic = f ? (f.kind === 'video' ? '<video src="' + esc(f.url) + '#t=0.5" muted preload="metadata"></video>' : '<img src="' + esc(f.url) + '" alt="">') : '<span class="muted small">текст</span>';
      return '<li class="hf" data-i="' + i + '"><div class="hf-pic">' + pic + '</div><div class="hf-main">' +
        '<div class="row"><label class="grow">Картинка, гифка или видео <select data-k="file">' + options('visual', fr.file, '— без картинки, только текст —') + '</select></label>' +
        '<label>Секунд <input type="number" data-k="dur" min="1" max="120" step="0.5" value="' + (fr.dur || 6) + '" style="width:80px"></label></div>' +
        '<label>Текст (каждая строка появляется отдельно) <textarea data-k="text" rows="2" maxlength="600">' + esc(fr.text || '') + '</textarea></label>' +
        '<div class="hf-sounds">' + (fr.sounds || []).map(function (s, j) {
          return '<div class="row hs" data-j="' + j + '"><label class="grow">Звук <select data-s="file">' + options('audio', s.file, '— выберите —') + '</select></label>' +
            '<label>С секунды кадра <input type="number" data-s="at" min="0" step="0.5" value="' + (s.at || 0) + '" style="width:80px"></label>' +
            '<label>Громкость <input type="range" data-s="vol" min="0" max="1" step="0.05" value="' + (s.vol == null ? 1 : s.vol) + '"></label>' +
            '<label class="switch"><input type="checkbox" data-s="loop"' + (s.loop ? ' checked' : '') + '><span class="slider"></span> по кругу</label>' +
            '<button type="button" class="btn btn-small btn-ghost" data-act="sdel" aria-label="Убрать звук">✕</button></div>';
        }).join('') + '</div>' +
        '<div class="row hf-acts"><button type="button" class="btn btn-small btn-ghost" data-act="sadd">＋ Звук</button>' +
        '<span class="grow"></span><button type="button" class="btn btn-small btn-ghost" data-act="up" aria-label="Кадр выше">↑</button>' +
        '<button type="button" class="btn btn-small btn-ghost" data-act="down" aria-label="Кадр ниже">↓</button>' +
        '<button type="button" class="btn btn-small btn-ghost" data-act="del" aria-label="Удалить кадр">✕</button></div></div></li>';
    }).join('') || '<li class="muted small">Кадров пока нет: добавьте картинки или текст.</li>';
  }
  framesBox.addEventListener('input', onFrame);
  framesBox.addEventListener('change', onFrame);
  function onFrame(e) {
    var li = e.target.closest('.hf'); if (!li) return;
    var fr = frames[+li.dataset.i], k = e.target.dataset.k, sk = e.target.dataset.s;
    if (k === 'file') fr.file = +e.target.value || null;
    else if (k === 'dur') fr.dur = +e.target.value || 6;
    else if (k === 'text') fr.text = e.target.value;
    else if (sk) {
      var s = fr.sounds[+e.target.closest('.hs').dataset.j];
      s[sk] = sk === 'loop' ? e.target.checked : sk === 'file' ? (+e.target.value || null) : +e.target.value;
    }
    saveFrames(); sums();
    if (k === 'file' && e.type === 'change') renderFrames();
  }
  framesBox.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]'); if (!b) return;
    var li = b.closest('.hf'), i = +li.dataset.i, fr = frames[i], act = b.dataset.act;
    if (act === 'del') frames.splice(i, 1);
    else if (act === 'up' && i > 0) frames.splice(i - 1, 0, frames.splice(i, 1)[0]);
    else if (act === 'down' && i < frames.length - 1) frames.splice(i + 1, 0, frames.splice(i, 1)[0]);
    else if (act === 'sadd') (fr.sounds = fr.sounds || []).push({file: null, at: 0, vol: 1, loop: false});
    else if (act === 'sdel') fr.sounds.splice(+b.closest('.hs').dataset.j, 1);
    saveFrames(); renderFrames(); sums(); dirty();
  });
  document.getElementById('hl-add').addEventListener('click', function () { frames.push({file: null, text: '', dur: 6, sounds: []}); saveFrames(); renderFrames(); sums(); dirty(); });
  document.getElementById('hl-all').addEventListener('click', function () {
    var used = frames.map(function (f) { return f.file; }), covers = files.map(function (f) { return f.meta && f.meta.cover; });
    files.forEach(function (f) {
      if ((f.kind === 'image' || f.kind === 'video') && used.indexOf(f.id) < 0 && covers.indexOf(f.id) < 0) frames.push({file: f.id, text: '', dur: 6, sounds: []});
    });
    saveFrames(); renderFrames(); sums(); dirty();
  });

  /* ---------- порядок блоков и длительность ---------- */
  var blocks = document.getElementById('prep-blocks');
  blocks.addEventListener('click', function (e) {
    var b = e.target.closest('[data-move]'); if (!b) return;
    var li = b.closest('.ib-block');
    if (+b.dataset.move < 0 && li.previousElementSibling) blocks.insertBefore(li, li.previousElementSibling);
    else if (+b.dataset.move > 0 && li.nextElementSibling) blocks.insertBefore(li.nextElementSibling, li);
    form.order.value = Array.prototype.map.call(blocks.children, function (x) { return x.dataset.block; }).join(',');
    b.focus(); sums(); dirty();
  });
  function sums() {
    var total = 0, t = 0, ends = [];
    Array.prototype.forEach.call(blocks.children, function (li) {
      var type = li.dataset.block, on = form['on_' + type].checked, label = '', dur = 0;
      if (type === 'splash') { dur = 6.4; label = '0:06'; }
      else if (type === 'song') {
        var f = byId(form.song_file.value);
        if (!f) label = 'файл песни не выбран, блок пропустится';
        else {
          var len = Math.max(1, ((f.meta && f.meta.duration) || 180) - (+form.song_start.value || 0));
          if (form.song_mode.value === 'under') { label = 'фоном, ' + fmt(len); if (on) ends.push(t + len); }
          else { dur = len; label = fmt(len); }
        }
      } else {
        var used = frames.filter(function (fr) { return byId(fr.file) || (fr.text || '').trim(); });
        dur = used.reduce(function (a, fr) { return a + (+fr.dur || 6); }, 0);
        label = used.length ? used.length + ' кадр. · ' + fmt(dur) : 'нет кадров, блок пропустится';
      }
      li.classList.toggle('off', !on);
      li.querySelector('[data-sum]').textContent = label;
      if (on) t += dur;
    });
    total = Math.max.apply(null, [t].concat(ends));
    document.getElementById('prep-total').textContent = fmt(total);
  }
  form.addEventListener('change', function (e) { if (e.target.name && /^(on_|song_)/.test(e.target.name)) sums(); });
  form.addEventListener('input', function (e) { if (e.target.name === 'song_start') sums(); });

  /* ---------- предпросмотр и пересмотр ---------- */
  function flash(msg, bad) {
    var box = document.getElementById('toasts') || document.body, el = document.createElement('div');
    el.className = 'toast' + (bad ? ' toast-error' : ''); el.textContent = msg; box.appendChild(el);
    setTimeout(function () { el.remove(); }, 4000);
  }
  form.addEventListener('click', function (e) {
    var b = e.target.closest('[data-preview-where]'), r = e.target.closest('[data-replay]');
    if (b) {
      saveFrames();
      var fd = new FormData(form); fd.append('where', b.dataset.previewWhere);
      b.disabled = true;
      post(form.dataset.preview, fd).then(function (j) {
        if (!j.ok) { flash(j.error || 'Не получилось', true); return; }
        if (j.tv) flash('Вступление идёт на телевизоре. Управление внизу экрана.');
        else if (window.Intro) Intro.play(j.run);
      }).then(function () { b.disabled = false; });
    } else if (r) {
      fetch(r.dataset.replay, {credentials: 'same-origin'}).then(function (x) { return x.json(); }).then(function (j) { if (j.ok && window.Intro) Intro.play(j.run, {replay: true}); });
    }
  });
  form.addEventListener('submit', saveFrames);

  renderFiles();
  songMeta();
})();
