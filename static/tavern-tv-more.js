/* Игры в таверне на телевизоре, продолжение: карты, три доски, крысиная дорожка, напёрстки, кулачный круг. Сцену держит static/tavern-games-tv.js,
   он передаёт сюда себя (V): D — состояние, nm — имя места, face — портрет. Рисунки — static/tavern-art.js.
   У игры: about — [крупное, подпись] под портретом, mid — середина, place — куда поставить место, paint — подвинуть живое без перерисовки, wait — пауза перед победой, мс. */
(function () {
  'use strict';
  const A = window.TavernArt, M = {};
  const pad = (list, cls) => `<span class="${cls}" style="--n:${list.length}">${list.map(c => A.card(c, 'tgv-card')).join('')}</span>`;

  M.ante = {
    wait: 2600,
    about(V, k) {
      const g = V.D.g, out = V.D.out[k];
      return [g.stage === 'ante' ? V.has(g.in, k) ? A.back('tgv-card') : '' : g.flight[k].length ? pad(g.flight[k], 'tgv-flight') + `<b class="tgv-n${g.druid ? '' : V.top(g.sum, k) ? ' best' : ''}">${g.sum[k]}</b>` : '', out ? V.OUT[out] : `фишек: ${g.hoard[k]}, карт: ${g.count[k]}`];
    },
    mid(V) {
      const g = V.D.g;
      return `<div class="tgv-ante"><div class="pot"><small>Гамбит ${g.gambit}${g.final ? ', последний' : ''}</small><b>${g.stage === 'ante' ? 'Взнос' : g.pot}</b><small>${g.stage === 'ante' ? 'каждый кладёт карту' : g.druid ? 'банк слабейшей стае' : 'фишек в банке'}</small></div>${g.center.length ? pad(g.center.map(x => x[1]), 'tgv-hand') : ''}</div>`;
    }
  };

  const LEVELS = ['Подземелье', 'Земля', 'Небо'];
  M.chess = {
    wait: 3400,
    place: i => [i ? 1660 : 260, 760],
    about(V, k) { const g = V.D.g; return [`<span class="tgv-took">${g.taken[k].split('').map(p => A.piece(p, 'tgv-pc')).join('')}</span>`, (g.gold === k ? 'золотые' : 'алые') + (V.D.turn === k && g.check ? ', шах' : '')]; },
    mid(V) {
      const g = V.D.g, last = g.last || [];
      return `<div class="tgv-tiers">${[2, 1, 0].map(z => {
        let out = '';
        for (let y = 7; y >= 0; y--) for (let x = 0; x < 12; x++) {
          const p = g.b[z * 96 + y * 12 + x], id = `${z + 1}${'abcdefghijkl'[x]}${y + 1}`;
          out += `<i class="${(x + y) % 2 ? 'l' : 'd'}${last.includes(id) ? ' last' : ''}${g.check && p === (V.D.turn === g.gold ? 'K' : 'k') ? ' check' : ''}">${p === '.' ? '' : A.piece(p, 'tgv-pc')}</i>`;
        }
        return `<div data-l="${z}"><p>${LEVELS[z]}</p><div class="tgv-board">${out}</div></div>`;
      }).join('')}</div>${g.why ? `<p class="tgv-stage">${g.why[0].toUpperCase() + g.why.slice(1)}</p>` : g.check ? '<p class="tgv-stage">Шах</p>' : ''}`;
    }
  };

  M.rats = {
    wait: 2600,
    noseats: true,
    mid(V) {
      return `<div class="tgv-track" data-n="${V.D.play.length > 5 ? 'many' : 'few'}">${V.D.play.map((k, i) => `<div data-k="${k}"><span class="who">${V.face(V.seat(k) || {name: V.nm(k), src: '', mask: 0})}<b>${V.esc(V.nm(k))}</b></span><span class="lane"><i>${A.rat(i, 'tgv-rat')}</i></span><b class="ft"></b></div>`).join('')}</div>`;
    },
    paint(V, box) {
      const g = V.D.g;
      box.querySelectorAll('[data-k]').forEach(el => {
        const k = el.dataset.k, l = g.last && g.last.by[k], luck = g.luck && g.luck.k === k ? g.luck.what : '';
        el.querySelector('i').style.setProperty('--at', Math.min(1, g.pos[k] / g.track));
        el.querySelector('.ft').textContent = g.pos[k] * 10;
        el.className = (V.D.out[k] ? 'out ' : '') + (luck ? 'luck ' + luck : '') + (V.has(V.D.waits, k) ? ' turn' : '');
        if (g.pos[k] && el.dataset.at !== String(g.pos[k])) { el.classList.add('go'); clearTimeout(el._t); el._t = setTimeout(() => el.classList.remove('go'), 1300); }
        el.dataset.at = g.pos[k];
        el.querySelector('.lane').dataset.go = l ? l.go : '';
      });
    }
  };

  let spun = '', run = 0;
  M.shell = {
    wait: 3600,
    about(V, k) { const g = V.D.g; return ['', k === g.host ? 'ведёт' : V.has(g.in, k) ? 'выбор сделан' : g.show && k in g.show.pick ? ['левый', 'средний', 'правый'][g.show.pick[k]] : g.stage === 'pick' ? 'следит' : '']; },
    mid(V) {
      return `<div class="tgv-shell">${[0, 1, 2].map(i => `<i data-c="${i}">${A.cup('tgv-cupx', false, false)}</i>`).join('')}<u hidden>${A.cup('tgv-cupx', false, true)}</u></div>`;
    },
    /* сначала ведущий показывает горошину, потом меняет стаканчики парами: их можно проследить глазами */
    paint(V, box) {
      const g = V.D.g, sp = V.D.spin || {}, key = V.D.party + (g.stage === 'hide' ? '-h' : g.stage === 'show' ? '-s' : '-p'), cups = [...box.querySelectorAll('[data-c]')], pea = box.querySelector('u');
      if (box.dataset.spin === key && spun === key) return;
      box.dataset.spin = spun = key;
      const me = ++run, X = [-300, 0, 300], put = (c, i, z) => { c.style.transform = `translate(${X[i]}px, ${z || 0}px)`; c.style.zIndex = z > 0 ? 3 : z < 0 ? 1 : 2; }, lift = (c, on) => c.classList.toggle('up', on), wait = ms => new Promise(r => setTimeout(r, ms));
      const showPea = i => { pea.hidden = i == null; if (i != null) pea.style.transform = `translate(${X[i]}px, 0)`; };
      const still = V.reduced(), at = [0, 1, 2];               // at[стаканчик] = место
      cups.forEach((c, i) => { put(c, i); lift(c, false); });
      showPea(null);
      if (g.stage === 'hide') return;
      const end = () => { (sp.swaps || []).forEach(([a, b]) => at.forEach((p, c) => { at[c] = p === a ? b : p === b ? a : p; })); };
      if (g.stage === 'show') {
        end(); cups.forEach((c, i) => { c.style.transitionDuration = '0ms'; put(c, at[i]); });
        setTimeout(() => { if (me !== run) return; cups.forEach(c => { c.style.transitionDuration = ''; }); showPea(g.show.cup); cups.forEach((c, i) => { if (g.show.cup == null || at[i] === g.show.cup) lift(c, true); }); V.sound('downtime-good'); }, 900);
        return;
      }
      (async () => {
        await wait(1200); if (me !== run) return;
        showPea(sp.start); lift(cups[sp.start], true);
        await wait(1500); if (me !== run) return;
        lift(cups[sp.start], false);
        await wait(700); if (me !== run) return;
        showPea(null);
        const ms = still ? 900 : g.tempo;
        for (const [a, b] of sp.swaps) {
          if (me !== run || !box.isConnected) return;
          const c1 = at.indexOf(a), c2 = at.indexOf(b);
          at[c1] = b; at[c2] = a;
          [[c1, b, 46], [c2, a, -40]].forEach(([c, to, z]) => { cups[c].style.transitionDuration = still ? '0ms' : ms / 2 + 'ms'; put(cups[c], still ? to : 1, still ? 0 : z); if (!still) { cups[c].style.transform = `translate(${(X[a] + X[b]) / 2}px, ${z}px)`; setTimeout(() => { if (me === run) put(cups[c], to); }, ms / 2); } });
          await wait(ms + 40);
        }
        cups.forEach(c => { c.style.transitionDuration = ''; });
      })();
    }
  };

  M.fist = {
    wait: 2200,
    place: i => [i ? 1500 : 420, 470],
    about(V, k) { const g = V.D.g; return [`<span class="tgv-dots">${[0, 1, 2].map(i => `<i${i < g.wins[k] ? ' class="win"' : ''}></i>`).join('')}</span>`, V.D.out[k] ? V.OUT[V.D.out[k]] : g.stage === 'save' && g.down === k ? 'шатается' : V.has(g.in, k) ? 'замахнулся' : '']; },
    mid(V) {
      const g = V.D.g, l = g.last, [a, b] = V.D.play;
      return `<div class="tgv-fight">${l ? `<svg class="burst${l.hard ? ' hard' : ''}" viewBox="-100 -100 200 200"><path d="${Array.from({length: 24}, (_, i) => { const r = i % 2 ? 50 : 96 - i * 7 % 22, t = i * 15 * Math.PI / 180; return (i ? 'L' : 'M') + (Math.cos(t) * r).toFixed(0) + ' ' + (Math.sin(t) * r).toFixed(0); }).join('')}Z"/></svg><div class="sums"><b class="${l.win === a ? 'best' : ''}">${l.by[a].sum}</b><i>:</i><b class="${l.win === b ? 'best' : ''}">${l.by[b].sum}</b></div><p>${l.hard ? 'Тяжёлый удар' : l.win ? 'Раунд ' + l.bout : 'Поровну'}</p>` : `<p class="tgv-stage">Раунд ${g.bout}</p>`}</div>`;
    }
  };
  window.TavernTVMore = M;
})();
