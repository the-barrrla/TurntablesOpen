/* Заставки перерыва и простоя на телевизоре: восемь сюжетов для static/scene-kit.js. Когда и какая идёт — static/tv-scenes.js.
   Всё движется от времени t и возвращается само: кто ушёл за край, появится с другой стороны. */
(function () {
'use strict';
const {W, H, TAU, S, mix, cl, smooth, rng, rgba, tint, curve, poly, mist, fog, sky, glow, nebula, stars, star, moon, pine, ridge, grad, cloudBank, reflect, glints, motes, traveler, roofs, windows, memo} = window.SceneKit;

/* 1. Небесный кит */
S('whale', {at: 5,
  back(c) {
    sky(c, [[0, '#03061a'], [.4, '#101a4a'], [.7, '#2f3b80'], [1, '#7a6aa6']]);
    nebula(c, [96, 104, 220], .55, 4, 760, 250); nebula(c, [170, 96, 200], .26, 12, 1180, 330, 1200, 520, .2); stars(c, 420, 660, 7);
    moon(c, 1322, 168, 58); fog(c, 560, 220, [138, 140, 220], .4, 31);
    cloudBank(c, 690, 74, 11, '#6f73b8', '#2a3068'); fog(c, 640, 120, [190, 190, 246], .36, 8);
  },
  live(c, t) {
    const x = 760 - 26 * Math.sin(t * .12), y = 356 + 16 * Math.sin(t * .35), tail = Math.sin(t * .7) * .1, fin = Math.sin(t * .5) * .16;
    c.save(); c.translate(x, y); c.rotate(-.07 + .02 * Math.sin(t * .3)); c.scale(1.28, 1.28);
    const skin = c.createLinearGradient(0, -130, 0, 110); skin.addColorStop(0, '#5767b8'); skin.addColorStop(.4, '#27347a'); skin.addColorStop(1, '#0d1440');
    c.save(); c.translate(262, -16); c.rotate(tail); c.fillStyle = skin; c.fill(curve([[-20, -18], [40, -20], [92, -64], [160, -92], [142, -44], [116, -12, 1], [150, 22], [158, 62], [88, 40], [38, 12], [-20, 18]])); c.strokeStyle = 'rgba(176,196,255,.55)'; c.lineWidth = 1.6; c.stroke(curve([[40, -20], [92, -64], [160, -92], [142, -44], [116, -12]], false)); c.restore();
    c.save(); c.translate(-70, 40); c.rotate(-.1 - fin); c.fillStyle = '#121a4c'; c.fill(curve([[-20, 0], [10, 40], [70, 92], [128, 116], [96, 58], [46, 10], [26, -6]])); c.restore();
    const body = curve([[-352, 18], [-340, -40], [-282, -96], [-180, -126], [-50, -122], [80, -92], [190, -52], [286, -32], [290, 0], [190, 26], [70, 62], [-60, 92], [-190, 98], [-290, 74], [-338, 46]]);
    c.fillStyle = skin; c.fill(body);
    c.save(); c.clip(body); const r = rng(77);                         // звёзды внутри кита
    glow(c, -90, -40, 300, [120, 150, 255], .4, 110); glow(c, 80, 0, 200, [190, 120, 255], .26, 80);
    for (let i = 0; i < 130; i++) { const X = -340 + r() * 620, Y = -120 + r() * 200, s = .5 + Math.pow(r(), 4) * 2; c.fillStyle = `rgba(226,234,255,${(.3 + .7 * r()) * (.7 + .3 * Math.sin(t + i))})`; c.beginPath(); c.arc(X, Y, s, 0, TAU); c.fill(); }
    const belly = curve([[-352, 22], [-250, 34], [-120, 42], [20, 40], [130, 28], [200, 60], [0, 140], [-300, 130]]); c.fillStyle = 'rgba(170,186,250,.2)'; c.fill(belly);
    c.strokeStyle = 'rgba(190,206,255,.3)'; c.lineWidth = 1.3; for (let k = 0; k < 7; k++) c.stroke(curve([[-344, 30 + k * 7], [-240, 42 + k * 9], [-120, 48 + k * 9], [10 - k * 14, 46 + k * 7]], false));
    c.restore();
    c.strokeStyle = 'rgba(196,212,255,.75)'; c.lineWidth = 2; c.stroke(curve([[-352, 18], [-340, -40], [-282, -96], [-180, -126], [-50, -122], [80, -92], [190, -52], [286, -32]], false));
    c.strokeStyle = 'rgba(8,12,40,.7)'; c.lineWidth = 2; c.stroke(curve([[-350, 22], [-300, 20], [-252, 8], [-226, -8]], false));
    c.fillStyle = '#060920'; c.beginPath(); c.ellipse(-214, -4, 8, 6, 0, 0, TAU); c.fill(); star(c, -216, -5, 2, [255, 226, 170], .9);
    const line = [[-160, -74], [-90, -40], [-20, -62], [60, -34], [140, -20]]; c.strokeStyle = 'rgba(200,220,255,.34)'; c.lineWidth = 1; c.beginPath(); line.forEach(([X, Y], i) => i ? c.lineTo(X, Y) : c.moveTo(X, Y)); c.stroke(); line.forEach(([X, Y]) => star(c, X, Y, 2.1, [206, 222, 255], .9));
    c.restore();
    motes(c, 26, 5, [180, 200, 255], .5, t, [250, 220, 1150, 420], 5);
    cloudBank(c, 806, 96, 23, '#4a4f96', '#12163f', t, 3); fog(c, 730, 150, [176, 178, 240], .5, 17, t);
    // спящий город под облаками
    const win = roofs(c, 880, 41, '#070a26', 30, 70, X => 70 * Math.exp(-Math.pow((X - 1120) / 190, 2))); c.fillStyle = '#070a26'; c.fill(poly([[1112, H], [1112, 716], [1138, 628], [1164, 716], [1164, H]])); windows(c, win, t);
    glow(c, 1138, 748, 34, [255, 190, 100], .7);
  }});

/* 2. Спящий хребет */
const DRAKE = [[268, 716, 1], [262, 688], [276, 662], [306, 646], [352, 638], [398, 620], [430, 594], [470, 586], [512, 600], [560, 592], [620, 540], [690, 462], [780, 404], [890, 378], [1000, 392], [1090, 432], [1160, 442], [1240, 430], [1316, 462], [1370, 530], [1430, 604], [1510, 658], [1640, 690]];
S('drake', {at: 7,
  back(c) {
    sky(c, [[0, '#060718'], [.35, '#1b1a45'], [.62, '#56386f'], [.78, '#a05a78'], [1, '#d58a78']], 760);
    nebula(c, [130, 90, 200], .4, 3, 700, 190, 1700, 460); stars(c, 330, 470, 21); moon(c, 930, 330, 150, [255, 224, 206], .8, 8);
    ridge(c, 590, 130, 5, '#6b4672', {f: .005}); fog(c, 590, 150, [236, 160, 164], .5, 4); ridge(c, 650, 110, 15, '#43305c', {f: .006}); fog(c, 650, 130, [190, 120, 160], .5, 14);
  },
  live(c, t) {
    const br = 5 * Math.sin(t * .55), lift = p => [p[0], p[1] - br * Math.exp(-Math.pow((p[0] - 900) / 330, 2)), p[2]], line = DRAKE.map(lift);
    c.save(); c.beginPath(); c.rect(0, 0, W, 760); c.clip();
    // гребень
    c.fillStyle = '#0d0a1e'; const P = (x) => { for (let i = 1; i < line.length; i++) if (line[i][0] >= x && line[i - 1][0] < x) return mix(line[i - 1][1], line[i][1], smooth((x - line[i - 1][0]) / (line[i][0] - line[i - 1][0]))); return 700; };
    for (let x = 560; x < 1540; x += 36) { const h = 14 + 40 * Math.exp(-Math.pow((x - 880) / 260, 2)), y = P(x) + 8; c.fill(curve([[x - 17, y + 6, 1], [x - 4, y - h * .45], [x + 13, y - h, 1], [x + 12, y - h * .3], [x + 19, y + 8, 1]])); }
    // рога
    for (const [x, y, dx, dy] of [[452, 592, 118, -78], [474, 598, 104, -46], [430, 604, 78, -92]]) c.fill(curve([[x - 12, y + 8, 1], [x + dx * .5 - 8, y + dy * .36], [x + dx, y + dy, 1], [x + dx * .55 + 6, y + dy * .4 + 12], [x + 16, y + 12, 1]]));
    const body = curve([...line, [1640, 780, 1], [268, 780, 1]]); c.fillStyle = grad(c, 380, 760, '#1b1433', '#0a0818'); c.fill(body);
    c.save(); c.clip(body); glow(c, 900, 360, 420, [255, 170, 160], .16, 120);
    // сложенное крыло и лапа — светлые жилы
    c.strokeStyle = 'rgba(226,150,176,.3)'; c.lineWidth = 2.4; c.stroke(curve([[700, 500], [800, 442], [930, 430], [1060, 470], [1190, 570], [1270, 680]], false)); c.lineWidth = 1.5; for (const [a, b] of [[840, 690], [930, 712], [1030, 720], [1130, 716]]) c.stroke(curve([[790, 446], [(790 + a) / 2 + 40, 540], [a, b]], false));
    c.stroke(curve([[1190, 470], [1260, 520], [1290, 600], [1250, 690]], false)); c.stroke(curve([[300, 700], [350, 688], [410, 682], [452, 660]], false)); c.restore();
    c.strokeStyle = 'rgba(255,196,186,.6)'; c.lineWidth = 2; c.stroke(curve(line, false));
    c.fillStyle = '#0d0a1e'; const r = rng(6); for (let x = 600; x < 1500; x += 9 + r() * 15) if (r() < .72) pine(c, x, P(x) + 6, 10 + r() * 17);
    // глаз: открывается ненадолго
    const o = smooth(Math.sin(t * .22 - .9) * 3 - 1.4); c.save(); c.translate(414, 634); c.rotate(-.32); if (o > .02) { glow(c, 0, 0, 78, [255, 176, 70], .8 * o); c.fillStyle = '#ffd27a'; c.beginPath(); c.ellipse(0, 0, 17, 8.5 * o, 0, 0, TAU); c.fill(); c.fillStyle = '#1a0b08'; c.beginPath(); c.ellipse(1, 0, 2.4, 8 * o, 0, 0, TAU); c.fill(); } else { c.strokeStyle = 'rgba(255,180,150,.5)'; c.lineWidth = 2; c.beginPath(); c.arc(0, -8, 16, .5, 2.6); c.stroke(); } c.restore();
    // дым из ноздрей
    for (let k = 0; k < 9; k++) { const q = ((t * .09 + k / 9) % 1), X = 284 - q * 90 + 26 * Math.sin(q * 6 + k), Y = 646 - q * 330, s = 40 + q * 190; c.globalAlpha = .5 * Math.sin(q * Math.PI); c.drawImage(mist([232, 190, 214]), X - s / 2, Y - s / 2, s, s); } c.globalAlpha = 1;
    c.restore();
    ridge(c, 748, 40, 33, '#080714', {f: .006, tree: 34}); fog(c, 738, 90, [180, 116, 150], .4, 44, t);
    // деревенька у самой морды
    c.fillStyle = '#04040c'; const v = rng(12); for (let k = 0; k < 9; k++) { const x = 520 + k * 40 + v() * 12, w = 24 + v() * 10, y = 792 + v() * 14; c.fill(poly([[x, y + 30], [x, y], [x + w / 2, y - 14], [x + w, y], [x + w, y + 30]])); c.fillStyle = 'rgba(255,200,112,.95)'; c.fillRect(x + w / 2 - 3, y + 7, 6, 7); glow(c, x + w / 2, y + 10, 30, [255, 176, 86], .5); c.fillStyle = '#04040c'; }
    ridge(c, 850, 44, 71, '#04040c', {f: .005, tree: 60});
  }});

/* 3. Замок на скале */
const WIN = [[742, 372], [766, 330], [796, 296], [796, 352], [842, 236], [842, 290], [842, 344], [884, 316], [912, 372], [700, 410], [944, 404], [820, 402], [862, 404], [664, 440], [986, 438], [766, 420]];
S('castle', {at: 9,
  back(c) {
    sky(c, [[0, '#040819'], [.45, '#12254f'], [.8, '#3c6390'], [1, '#86a9c4']], 640); nebula(c, [80, 130, 210], .4, 9); stars(c, 300, 480, 14); moon(c, 990, 270, 168, [232, 238, 250], .85, 3);
    ridge(c, 600, 90, 8, '#3a5c86', {f: .005}); fog(c, 580, 150, [170, 200, 232], .6, 5); ridge(c, 636, 60, 18, '#223e64', {f: .006}); fog(c, 626, 90, [150, 186, 224], .6, 6);
    // скала
    const r = rng(4), left = [], right = []; for (let y = 440; y <= 660; y += 14) { const k = (y - 440) / 220; left.push([640 - 130 * Math.pow(k, 1.5) - r() * 24, y]); right.push([1006 + 120 * Math.pow(k, 1.3) + r() * 24, y + 6]); }
    c.fillStyle = grad(c, 430, 660, '#0b1630', '#081024'); c.fill(poly([...left, [470, 672], [1160, 672], ...right.reverse()]));
    c.strokeStyle = 'rgba(150,186,236,.2)'; c.lineWidth = 1.6; for (let k = 0; k < 13; k++) { const x = 640 + r() * 380, y = 452 + r() * 60; c.beginPath(); c.moveTo(x, y); c.lineTo(x + (x - 820) * .1 + r() * 14 - 7, y + 40 + r() * 60); c.lineTo(x + (x - 820) * .24, y + 90 + r() * 70); c.stroke(); }
    c.fillStyle = '#091228'; const tw = (x, y, w, roof, o = 1) => { c.fillRect(x - w / 2, y, w, 470 - y); if (roof) c.fill(curve([[x - w * .72, y + 2, 1], [x - w * .24, y - roof * .4], [x, y - roof, 1], [x + w * .24, y - roof * .4], [x + w * .72, y + 2, 1]])); else for (let k = 0; k < 4; k++) c.fillRect(x - w / 2 - 3 + k * (w + 6) / 3.6, y - 9, (w + 6) / 6, 10); c.fillRect(x - w / 2 - 4, y - 2, w + 8, 6); if (roof && o) { c.fillRect(x - .8, y - roof - 24, 1.6, 26); c.fill(poly([[x + 1, y - roof - 23], [x + 24, y - roof - 17], [x + 1, y - roof - 11]])); } };
    tw(842, 212, 46, 104); tw(796, 272, 34, 70); tw(884, 296, 32, 62, 0); tw(766, 312, 30, 54, 0); tw(742, 352, 40, 0); tw(912, 352, 40, 0); tw(700, 392, 34, 58); tw(944, 386, 36, 56); tw(664, 424, 34, 0); tw(986, 420, 34, 44, 0); c.fillRect(660, 398, 330, 80); for (let x = 664; x < 986; x += 17) c.fillRect(x, 390, 9, 10);
    c.fillRect(1000, 452, 250, 13); for (let k = 0; k < 4; k++) { c.fillRect(1052 + k * 54, 452, 9, 190); c.save(); c.globalCompositeOperation = 'destination-out'; c.restore(); } c.fillStyle = '#0a1530'; ridge(c, 0, 0, 0, '#0a1530', {fn: x => x < 1190 ? 700 : 668 - 226 * smooth((x - 1190) / 80) - 14 * Math.sin(x * .02), tree: 26, x0: 1236});
    c.fillStyle = '#050b1c'; c.beginPath(); c.arc(820, 462, 13, Math.PI, 0); c.fillRect(807, 462, 26, 12); c.fill();
  },
  live(c, t) {
    WIN.forEach(([x, y], i) => { const a = smooth((t * 1.3 - i * .55)) * (.82 + .18 * Math.sin(t * 2 + i)); if (a <= 0) return; c.fillStyle = `rgba(255,206,122,${a})`; c.beginPath(); c.roundRect(x - 2.6, y, 5.2, 10, 2.6); c.fill(); glow(c, x, y + 5, 28, [255, 176, 80], .55 * a); });
    c.fillStyle = '#060c1e'; for (let k = 0; k < 13; k++) { const a = t * .24 + k * 1.7, R = 150 + (k * 37 % 120), x = 860 + Math.cos(a) * R * 1.4, y = 200 + Math.sin(a * 1.3) * R * .42, f = Math.sin(t * 9 + k) * 5, s = .7 + (k % 3) * .25; c.save(); c.translate(x, y); c.scale(s, s); c.fill(curve([[0, 2, 1], [-7, -4 - f], [-17, -2 - f, 1], [-11, 2], [-6, 3, 1], [0, 6, 1], [6, 3, 1], [11, 2], [17, -2 - f, 1], [7, -4 - f]])); c.restore(); }
    fog(c, 640, 90, [150, 186, 226], .5, 25, t); reflect(c, 668, {t, a: .8, dark: [6, 14, 34], wob: 9}); glints(c, 990, 676, 880, 170, [214, 228, 255], .42, 7, t, 120); fog(c, 676, 60, [176, 206, 240], .6, 27, t, 9);
    c.fillStyle = '#030714'; const r = rng(18); for (let k = 0; k < 60; k++) { const side = k % 2, x = side ? W - Math.pow(r(), 1.7) * 420 : Math.pow(r(), 1.7) * 420, h = 60 + r() * 150, b = (r() - .5) * 40 + 5 * Math.sin(t * .8 + k); c.lineWidth = 2.4; c.strokeStyle = '#030714'; c.beginPath(); c.moveTo(x, H); c.quadraticCurveTo(x, H - h * .6, x + b, H - h); c.stroke(); c.save(); c.translate(x + b, H - h); c.rotate(b * .012); c.beginPath(); c.ellipse(0, -10, 3.6, 15, 0, 0, TAU); c.fill(); c.restore(); }
  }});

/* 4. Караван */
function camel(c, x, y, s, t, o) {
  c.save(); c.translate(x, y); c.scale(s, s); c.fillStyle = c.strokeStyle = o.col; c.lineCap = 'round'; c.lineJoin = 'round';
  const st = t * 2.1 + o.p; [[-28, 0], [-21, 3.1], [20, 1.6], [27, 4.7]].forEach(([lx, p]) => { const q = Math.sin(st + p), up = Math.max(0, Math.cos(st + p)) * 5; c.lineWidth = 6.4; c.beginPath(); c.moveTo(lx, -46); c.lineTo(lx + q * 5, -26); c.stroke(); c.lineWidth = 4; c.beginPath(); c.moveTo(lx + q * 5, -26); c.lineTo(lx + q * 10, -1 - up); c.stroke(); });
  c.fill(curve([[-37, -48], [-34, -62], [-20, -70], [-8, -88], [6, -72], [20, -64], [30, -60], [40, -62], [47, -76], [50, -94], [57, -102], [68, -99], [75, -93], [72, -88], [60, -88], [56, -76], [52, -56], [42, -44], [26, -38], [4, -36], [-20, -38], [-33, -40]]));
  c.lineWidth = 2; c.beginPath(); c.moveTo(-37, -54); c.quadraticCurveTo(-46, -44, -43, -30); c.stroke();
  if (o.rider) { c.fill(curve([[-23, -72, 1], [-16, -96], [-8, -112], [-9, -122], [-2, -130], [6, -124], [6, -114], [12, -98], [15, -72, 1]])); c.fill(curve([[-30, -74], [-6, -80], [22, -72], [24, -50], [-4, -46], [-30, -52]])); }
  else { c.beginPath(); c.roundRect(-32, -84, 24, 34, 5); c.roundRect(2, -86, 24, 38, 5); c.fill(); c.fillRect(-26, -96, 44, 14); }
  c.strokeStyle = 'rgba(255,226,186,.55)'; c.lineWidth = 1.5; c.stroke(curve([[50, -94], [57, -102], [68, -99]], false)); c.stroke(curve(o.rider ? [[-9, -122], [-2, -130], [6, -124]] : [[-26, -96], [18, -96]], false));
  if (o.lamp) { c.strokeStyle = o.col; c.lineWidth = 2; c.beginPath(); c.moveTo(10, -92); c.lineTo(32, -124); c.lineTo(32, -112); c.stroke(); glow(c, 32, -105, 60, [255, 176, 84], .9); c.fillStyle = '#ffe2a4'; c.beginPath(); c.roundRect(28, -112, 8, 12, 3); c.fill(); }
  c.restore();
}
S('caravan', {at: 6,
  back(c) {
    sky(c, [[0, '#070a24'], [.4, '#232a62'], [.72, '#6b4d86'], [.9, '#c07c80'], [1, '#e8a884']], 640); nebula(c, [120, 110, 220], .5, 6, 500, 170, 1600, 420, -.3); stars(c, 420, 480, 31); moon(c, 1010, 352, 232, [255, 226, 196], .8, 12);
    const d = (y, a, s, col, rim) => ridge(c, y, a, s, col, {f: .0026, rim, rimW: 2}); d(600, 80, 3, '#7a5478', 'rgba(255,206,176,.4)'); fog(c, 590, 110, [240, 170, 160], .5, 2);
  },
  live(c, t) {
    const crest = x => 640 - 74 * Math.exp(-Math.pow((x - 960) / 430, 2)) - 12 * Math.sin(x * .006 + 1);
    // верблюд номер n вышел из-за края в свою минуту и уйдёт за другой: номера не повторяются, скачка назад нет
    const go = t * 13 + 1420, ring = 9 * 142 + 520;
    for (let g = Math.floor((go - W - 300) / ring); g <= Math.floor((go + 200) / ring); g++) { const many = 6 + ((g * 7) % 4 + 4) % 4;
      for (let k = 0; k < many; k++) { const x = go - g * ring - k * 142, n = g * 10 + k, r = rng(n * 31 + 5), load = r(); if (x < -120 || x > W + 120) continue; camel(c, x, crest(x) + 3, .9 + .07 * r(), t, {p: n * 1.3, col: '#120c24', rider: k === 0 || load < .42, lamp: k === 0 || k === many - 1 || k === 4}); } }
    ridge(c, 0, 0, 1, grad(c, 560, 760, '#35234c', '#1a1230'), {fn: crest, rim: 'rgba(255,214,176,.75)', rimW: 2.2});
    fog(c, 690, 90, [214, 140, 150], .32, 51, t);
    const s2 = x => 742 + 60 * Math.sin(x * .0042 + 2.2); ridge(c, 0, 0, 1, grad(c, 680, 880, '#22183c', '#0e0a20'), {fn: s2, rim: 'rgba(230,170,170,.42)'});
    c.save(); c.globalCompositeOperation = 'lighter'; c.strokeStyle = 'rgba(255,196,180,.07)'; c.lineWidth = 1.4; for (let k = 1; k < 12; k++) { c.beginPath(); for (let x = 0; x <= W; x += 16) { const y = s2(x) + k * 13 + 4 * Math.sin(x * .02 + k); x ? c.lineTo(x, y) : c.moveTo(x, y); } c.stroke(); } c.restore();
    ridge(c, 0, 0, 1, '#080614', {fn: x => 862 - 70 * smooth((420 - x) / 420) - 16 * Math.sin(x * .005), rim: 'rgba(200,140,170,.3)'}); motes(c, 34, 8, [255, 206, 170], .34, t, [0, 560, W, 300], 2);
  }});

/* 5. Затонувший город */
function jelly(c, x, y, s, col, t, a = 1) {
  c.save(); c.translate(x, y + 8 * Math.sin(t * .7)); c.scale(s, s); const b = 1 + .06 * Math.sin(t * 1.5), n = 11;
  glow(c, 0, -20, 170, col, .5 * a); c.lineCap = 'round';
  for (let k = 0; k < n; k++) { const X = (k / (n - 1) - .5) * 84 * b, L = 120 + (k * 53 % 70); c.strokeStyle = rgba(tint(col, .45), (k % 3 ? .38 : .75) * a); c.lineWidth = k % 3 ? 1.6 : 3.4; c.beginPath(); c.moveTo(X, 6); for (let q = 1; q <= 10; q++) c.lineTo(X * (1 - q * .02) + Math.sin(q * .7 + t * 1.6 + k) * q * 1.8, 6 + L * q / 10); c.stroke(); }
  const bell = curve([[-52 * b, 8, 1], [-54 * b, -20], [-34 * b, -56], [0, -70 / b], [34 * b, -56], [54 * b, -20], [52 * b, 8, 1], [26, 1], [0, 9], [-26, 1]]), g = c.createRadialGradient(0, -22, 4, 0, -20, 66); g.addColorStop(0, rgba(tint(col, .85), .95 * a)); g.addColorStop(.45, rgba(tint(col, .2), .6 * a)); g.addColorStop(1, rgba(tint(col, -.25), .35 * a)); c.fillStyle = g; c.fill(bell);
  c.strokeStyle = rgba(tint(col, .7), .9 * a); c.lineWidth = 1.8; c.stroke(bell); c.strokeStyle = rgba(tint(col, .7), .3 * a); for (const q of [-24, 0, 24]) c.stroke(curve([[q * .3, -66], [q, -36], [q * 1.3, 4]], false)); c.restore();
}
function column(c, x, y, w, h, broken) { c.fillRect(x - w / 2, y - h, w, h); c.fillRect(x - w * .8, y - 16, w * 1.6, 16); if (broken) c.fill(poly([[x - w / 2, y - h], [x - w * .3, y - h - 22], [x, y - h - 6], [x + w * .25, y - h - 30], [x + w / 2, y - h]])); else { c.fillRect(x - w * .78, y - h - 14, w * 1.56, 14); c.fillRect(x - w * .64, y - h, w * 1.28, 9); } }
S('deep', {at: 4,
  back(c) {
    sky(c, [[0, '#3f9fa8'], [.16, '#1b6c84'], [.45, '#0b3a58'], [1, '#04101f']]); glow(c, 760, -40, 760, [150, 240, 230], .6, 420);
    fog(c, 420, 320, [70, 170, 186], .32, 3); const g = (col, y, set) => { c.fillStyle = col; set.forEach(a => column(c, ...a)); };
    g('#11496a', 0, []); g('#11496a', 0, [[470, 700, 26, 250], [560, 700, 26, 250], [650, 700, 26, 250], [740, 700, 26, 250], [830, 700, 26, 250], [920, 700, 26, 180, 1], [1010, 700, 26, 250]]); c.fillRect(446, 420, 420, 22); c.fill(poly([[440, 420], [650, 344], [872, 420]]));
    ridge(c, 712, 30, 5, '#0f4262', {f: .008}); fog(c, 640, 200, [60, 160, 180], .5, 13);
    g('#0a2c46', 0, [[210, 800, 46, 420], [350, 800, 46, 300, 1], [1190, 800, 48, 430], [1340, 800, 48, 430]]); c.fillRect(1150, 330, 236, 34); c.save(); c.translate(1470, 790); c.rotate(1.36); c.fillStyle = '#0a2c46'; column(c, 0, 0, 44, 300, 1); c.restore();
    ridge(c, 800, 40, 25, '#08263d', {f: .007}); fog(c, 770, 170, [50, 140, 166], .5, 23);
  },
  live(c, t) {
    c.save(); c.globalCompositeOperation = 'lighter'; const r = rng(17); for (let k = 0; k < 11; k++) { const x = 260 + k * 104 + 30 * Math.sin(t * .2 + k), w = 16 + r() * 46, a = .05 + .07 * (.5 + .5 * Math.sin(t * .5 + k * 1.9)), g = c.createLinearGradient(0, 0, 0, 760); g.addColorStop(0, `rgba(190,255,240,${a * 1.6})`); g.addColorStop(1, 'rgba(120,230,230,0)'); c.fillStyle = g; c.fill(poly([[x, -10], [x + w, -10], [x + w * 3 + (x - 760) * .5, 780], [x - w + (x - 760) * .5, 780]])); } c.restore();
    // левиафан — тень вдали
    c.save(); c.globalAlpha = .5; c.translate(1900 - ((t * 9 + 700) % 2600), 250 + 14 * Math.sin(t * .2)); c.fillStyle = '#0a3350'; c.fill(curve([[-210, 0], [-130, -40], [0, -44], [120, -16], [210, -4], [270, -34], [262, 0], [274, 30], [208, 10], [100, 26], [-40, 36], [-150, 26]])); c.restore();
    jelly(c, 812, 300, 1.5, [120, 240, 230], t); jelly(c, 330, 250, .8, [190, 150, 255], t + 2, .85); jelly(c, 1360, 210, .62, [120, 200, 255], t + 4, .8); jelly(c, 1080, 470, .5, [255, 170, 220], t + 5, .75); jelly(c, 560, 520, .42, [150, 230, 255], t + 1, .7);
    c.fillStyle = '#062036'; const q = rng(33); for (let k = 0; k < 46; k++) { const x = 1700 - ((1200 - (k % 12) * 34 + t * 14) % 2300) + q() * 26 + Math.sin(t * .4 + k) * 8, y = 596 + (k / 12 | 0) * 22 + q() * 20 + Math.sin(x * .02) * 16; c.beginPath(); c.ellipse(x, y, 8, 2.6, 0, 0, TAU); c.fill(); c.fill(poly([[x + 7, y], [x + 14, y - 4], [x + 14, y + 4]])); }
    ridge(c, 872, 40, 45, '#031019', {f: .006}); c.strokeStyle = '#031019'; c.lineCap = 'round'; const e = rng(8); for (let k = 0; k < 54; k++) { const s = k % 2, x = s ? W - Math.pow(e(), 1.6) * 460 : Math.pow(e(), 1.6) * 460, h = 90 + e() * 240; c.lineWidth = 4 + e() * 6; c.beginPath(); c.moveTo(x, H); for (let p = 1; p <= 8; p++) c.lineTo(x + Math.sin(p * .8 + t * .8 + k) * p * 3, H - h * p / 8); c.stroke(); }
    motes(c, 46, 6, [170, 250, 240], .5, t, [0, 60, W, 840], 26);
  }});

/* 6. Парящие острова */
function isle(c, x, y, w, seed, col, rim, deco) {
  const r = rng(seed), low = [], n = 34; for (let k = 0; k <= n; k++) { const q = k / n, X = mix(w / 2, -w / 2, q), d = Math.pow(Math.sin(Math.PI * Math.pow(q, .9)), 1.35), z = k % 3 === 1 ? 1.12 : .86; low.push([X + (r() - .5) * w * .02, 7 + d * w * .5 * z * (.8 + r() * .3)]); }
  c.save(); c.translate(x, y); c.fillStyle = grad(c, -10, w * .6, col[0], col[1]); c.fill(poly([[-w / 2, 0], [-w * .3, -9], [0, -14], [w * .3, -8], [w / 2, 0], ...low]));
  c.strokeStyle = rim; c.lineWidth = 2; c.stroke(curve([[-w / 2, 0], [-w * .3, -9], [0, -14], [w * .3, -8], [w / 2, 0]], false)); c.fillStyle = col[0]; deco && deco(); c.restore();
}
function fall(c, x, y, w, h, t) { const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, 'rgba(236,240,255,.95)'); g.addColorStop(.6, 'rgba(210,214,250,.4)'); g.addColorStop(1, 'rgba(200,200,246,0)'); c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = g; c.fill(poly([[x - w / 2, y], [x + w / 2, y], [x + w * 1.2, y + h], [x - w * 1.2, y + h]])); c.globalAlpha = .5; for (let k = 0; k < 7; k++) { const q = ((t * .35 + k / 7) % 1); c.fillStyle = `rgba(255,255,255,${.4 * (1 - q)})`; c.fillRect(x - w / 2 + (k * 7 % w), y + q * h, 1.6, 34); } c.restore(); }
S('isles', {at: 6,
  back(c) { sky(c, [[0, '#0b0f34'], [.34, '#33357e'], [.62, '#8a5fa6'], [.82, '#e29aa4'], [1, '#ffd0a6']]); nebula(c, [150, 120, 240], .4, 2, 500, 200); stars(c, 260, 400, 19); moon(c, 330, 190, 44, [255, 240, 226], .8); glow(c, 1130, 700, 760, [255, 176, 140], .6, 300); cloudBank(c, 742, 70, 8, '#f0b4b4', '#a672a6'); fog(c, 690, 150, [255, 206, 196], .55, 9); isle(c, 1360, 330, 150, 4, ['#6a5596', '#57488a'], 'rgba(255,214,210,.5)'); isle(c, 1210, 250, 80, 14, ['#7a63a2', '#66559a'], 'rgba(255,214,210,.4)'); isle(c, 130, 460, 180, 24, ['#5b4a8c', '#463c7c'], 'rgba(255,210,214,.5)', () => { const r = rng(3); for (let k = 0; k < 12; k++) pine(c, -70 + k * 12, -4, 14 + r() * 18); }); },
  live(c, t) {
    const b = k => 7 * Math.sin(t * .4 + k), dk = ['#231c4c', '#140f34'];
    isle(c, 1190, 478 + b(2), 330, 34, ['#2e2760', '#1c1746'], 'rgba(255,206,196,.75)', () => { const r = rng(5); for (let k = 0; k < 16; k++) pine(c, -146 + k * 11, -5, 20 + r() * 30); c.fillRect(70, -74, 8, 70); c.fillRect(100, -74, 8, 70); c.fillRect(62, -82, 54, 10); });
    isle(c, 680, 462 + b(0), 560, 44, dk, 'rgba(255,216,200,.85)', () => {
      const r = rng(6); for (let k = 0; k < 15; k++) { pine(c, -262 + k * 12, -4, 24 + r() * 44); if (k > 5) pine(c, 100 + k * 11, -5, 20 + r() * 34); }
      const T = (x, y, w, h, roof) => { c.fillRect(x - w / 2, y - h, w, h); c.fill(poly([[x - w * .75, y - h], [x, y - h - roof], [x + w * .75, y - h]])); }; T(10, -10, 38, 150, 70); T(-26, -10, 26, 92, 46); T(48, -10, 28, 108, 52); c.fillRect(-44, -56, 108, 48); c.fill(poly([[-50, -56], [10, -84], [72, -56]]));
      for (const [x, y] of [[10, -132], [10, -98], [-26, -78], [48, -92], [-10, -36], [28, -36]]) { c.fillStyle = '#ffd98c'; c.beginPath(); c.roundRect(x - 3, y, 6, 12, 3); c.fill(); glow(c, x, y + 6, 34, [255, 180, 90], .7); } c.fillStyle = dk[0]; });
    fall(c, 1318, 480 + b(2), 11, 300, t); fall(c, 470, 456 + b(0), 20, 350, t); fall(c, 884, 458 + b(0), 11, 320, t + 1);
    // воздушный кораблик
    c.save(); c.translate(1720 - ((t * 9 + 680) % 1900), 210 + b(4)); c.fillStyle = '#2a2258'; c.beginPath(); c.ellipse(0, 0, 58, 21, 0, 0, TAU); c.fill(); c.fill(poly([[44, 0], [76, -16], [72, 0], [76, 16]])); c.fill(curve([[-30, 36, 1], [30, 36, 1], [22, 50], [-20, 50]])); c.strokeStyle = '#2a2258'; c.lineWidth = 1.5; c.beginPath(); for (const x of [-26, 0, 26]) { c.moveTo(x, 16); c.lineTo(x * .9, 38); } c.stroke(); c.strokeStyle = 'rgba(255,220,210,.8)'; c.stroke(curve([[-56, -4], [-30, -18], [0, -21], [34, -17], [56, -5]], false)); glow(c, -30, 42, 26, [255, 186, 90], .9); c.restore();
    c.strokeStyle = 'rgba(40,30,84,.8)'; c.lineWidth = 2; for (let k = 0; k < 8; k++) { const x = -160 + ((t * 13 + 500) % 2100) + (k * 23 % 90) + k * 12, y = 300 + (k * 17 % 50), f = 4 * Math.sin(t * 5 + k); c.beginPath(); c.moveTo(x - 9, y - f); c.quadraticCurveTo(x - 4, y - 4, x, y); c.quadraticCurveTo(x + 4, y - 4, x + 9, y - f); c.stroke(); }
    cloudBank(c, 818, 88, 17, '#c98cb4', '#4d3c80', t, 4); fog(c, 760, 170, [255, 200, 206], .6, 19, t); cloudBank(c, 892, 80, 27, '#5a4488', '#1b1642', t, 7);
  }});

/* 7. Врата между мирами */
const WORLDS = [
  c => { sky(c, [[0, '#ff9d5c'], [.5, '#ffd08a'], [1, '#fff0c4']], 620); glow(c, 800, 390, 260, [255, 240, 190], .9); ridge(c, 480, 70, 3, '#e08a58', {f: .012}); ridge(c, 540, 50, 13, '#a85a48', {f: .014, tree: 26}); },
  c => { sky(c, [[0, '#052a3a'], [.6, '#0e7a80'], [1, '#8df0d0']], 620); stars(c, 200, 500, 3); moon(c, 860, 300, 54, [190, 255, 236]); moon(c, 760, 260, 22, [255, 220, 240]); ridge(c, 500, 120, 23, '#0a4a56', {f: .016}); ridge(c, 560, 50, 33, '#062c38', {f: .02}); },
  c => { sky(c, [[0, '#2a0a24'], [.5, '#a02a3c'], [1, '#ffb060']], 620); ridge(c, 470, 150, 43, '#5a1626', {f: .018}); glow(c, 830, 420, 200, [255, 150, 60], .9); ridge(c, 560, 60, 53, '#260812', {f: .02}); }];
S('gate', {at: 5,
  back(c) { sky(c, [[0, '#04061a'], [.5, '#141a46'], [1, '#2e3568']], 700); nebula(c, [100, 100, 220], .5, 8); nebula(c, [60, 160, 190], .25, 18, 1200, 200, 1100, 420, .3); stars(c, 380, 600, 23); ridge(c, 620, 90, 6, '#1b2150', {f: .005}); fog(c, 610, 130, [110, 124, 206], .5, 3); ridge(c, 668, 50, 16, '#10143a', {f: .006, tree: 30}); },
  live(c, t) {
    const x = 800, y = 398, R = 214, ph = t / 14, i = Math.floor(ph) % 3, k = smooth((ph % 1 - .86) / .14), wcol = [[255, 190, 110], [110, 240, 214], [255, 130, 80]], col = wcol[i].map((v, q) => mix(v, wcol[(i + 1) % 3][q], k));
    glow(c, x, y, 620, col, .42); fog(c, 640, 120, col.map(v => v * .8), .3, 31, t);
    c.save(); c.beginPath(); c.arc(x, y, R - 8, 0, TAU); c.clip(); c.fillStyle = '#000'; c.fillRect(0, 0, W, H); for (const [q, a] of [[i, 1], [(i + 1) % 3, k]]) if (a > 0) { const id = 'gate-world-' + q; c.globalAlpha = a; c.drawImage(memo(id, WORLDS[q]), 0, 0); } c.globalAlpha = 1;
    c.globalCompositeOperation = 'lighter'; for (let q = 0; q < 26; q++) { const a = q * .7 + t * .5, r = R * (.62 + .36 * ((q * .37 + t * .05) % 1)); c.strokeStyle = rgba(tint(col, .6), .26); c.lineWidth = 2; c.beginPath(); c.arc(x, y, r, a, a + .7); c.stroke(); } c.restore();
    // кольцо из камней: часть выбита и парит
    c.save(); c.translate(x, y); const r = rng(15); for (let q = 0; q < 26; q++) { const a = q / 26 * TAU - Math.PI / 2, loose = q === 3 || q === 4 || q === 19, d = loose ? 26 + 6 * Math.sin(t * .8 + q) : 0, w = .1165; c.save(); c.translate(Math.cos(a) * d, Math.sin(a) * d); if (loose) c.rotate(.05 * Math.sin(t * .5 + q)); const o = R + 40 + r() * 8; c.fillStyle = '#090c24'; c.beginPath(); c.arc(0, 0, o, a - w, a + w); c.arc(0, 0, R - 8, a + w, a - w, true); c.closePath(); c.fill(); c.strokeStyle = rgba(tint(col, .3), .85); c.lineWidth = 2; c.beginPath(); c.arc(0, 0, R - 8, a - w, a + w); c.stroke(); if (q % 2) { c.fillStyle = c.strokeStyle = rgba(tint(col, .5), .55 + .4 * Math.sin(t + q)); c.lineWidth = 2; const X = Math.cos(a) * (R + 16), Y = Math.sin(a) * (R + 16); c.translate(X, Y); c.rotate(a + Math.PI / 2); c.beginPath(); c.moveTo(-5, 7); c.lineTo(0, -8); c.lineTo(5, 7); if (q % 4 === 1) { c.moveTo(-7, 0); c.lineTo(7, 0); } c.stroke(); } c.restore(); } c.restore();
    ridge(c, 0, 0, 1, grad(c, 610, 860, '#0a0d28', '#04050f'), {fn: X => 700 - 78 * Math.exp(-Math.pow((X - 800) / 330, 2)) + 10 * Math.sin(X * .01), rim: rgba(tint(col, .2), .4)});
    c.save(); c.globalCompositeOperation = 'lighter'; const g = c.createRadialGradient(0, 0, 0, 0, 0, 1); g.addColorStop(0, rgba(col, .55)); g.addColorStop(1, rgba(col, 0)); c.translate(800, 664); c.scale(420, 92); c.fillStyle = g; c.beginPath(); c.arc(0, .1, 1, 0, TAU); c.fill(); c.restore();
    traveler(c, 706, 668, 1.12, {col: '#05060f', rim: rgba(tint(col, .3), .95)}); c.fillStyle = 'rgba(2,3,10,.5)'; c.fill(poly([[690, 668], [730, 668], [604, 800], [500, 800]]));
    const e = rng(28); c.lineCap = 'round'; for (let q = 0; q < 330; q++) { const X = e() * W, Y = 716 + Math.pow(e(), .8) * 190, h = 12 + e() * 34 * (Y - 660) / 120, b = (e() - .5) * 14 + 4 * Math.sin(t + X * .02), near = Math.exp(-Math.pow((X - 800) / 300, 2)) * Math.exp(-(Y - 700) / 90); c.strokeStyle = near > .16 ? rgba(tint(col, -.45), .8) : '#03040c'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(X, Y); c.quadraticCurveTo(X, Y - h * .6, X + b, Y - h); c.stroke(); }
    motes(c, 40, 3, col, .6, t, [520, 330, 560, 420], 16);
  }});

/* 8. Луна, которая смотрит */
S('eye', {at: 7.4,
  back(c) { sky(c, [[0, '#030613'], [.5, '#0c1c36'], [.85, '#28506a'], [1, '#4d7d8c']], 700); nebula(c, [70, 130, 170], .4, 5); stars(c, 330, 560, 29); },
  live(c, t) {
    const x = 800, y = 312, R = 198, o = smooth(Math.sin(t * .28 - .5) * 2.6 - .7), blink = 1 - .97 * Math.max(0, 1 - Math.abs(((t + 3) % 9.4) - 8.8) / .17), e = o * blink;
    moon(c, x, y, R, [214, 230, 240], .75 * (1 - .5 * o), 21);
    if (o > .01) {
      // сверху и снизу на диск ложится тень, как в затмение, и остаётся разрез глаза
      const ix = x + 34 * o * Math.sin(t * .33), iy = y + 6 * Math.sin(t * .21), up = mix(R * 1.25, 98, o) * mix(.02, 1, blink), dn = mix(R * 1.25, 78, o) * mix(.02, 1, blink), w = mix(R * 1.5, R * .9, o), q = 96;
      const slit = new Path2D(); slit.moveTo(x - w, y + 14 * o); slit.bezierCurveTo(x - w * .52, y - up * 1.02, x - w * .3, y - up * 1.12, x + w * .06, y - up * 1.08); slit.bezierCurveTo(x + w * .5, y - up * 1.02, x + w * .76, y - up * .5, x + w, y - 10 * o);
      slit.bezierCurveTo(x + w * .66, y + dn * .8, x + w * .36, y + dn * 1.25, x - w * .06, y + dn * 1.18); slit.bezierCurveTo(x - w * .5, y + dn * 1.1, x - w * .74, y + dn * .5, x - w, y + 14 * o); slit.closePath();
      c.save(); c.beginPath(); c.arc(x, y, R, 0, TAU); c.clip();
      c.save(); c.clip(slit); c.globalAlpha = o; c.fillStyle = 'rgba(8,30,52,.62)'; c.fillRect(x - R, y - R, R * 2, R * 2);
      glow(c, ix, iy, 170, [255, 150, 60], .4 * o, 120);
      const g = c.createRadialGradient(ix, iy, 6, ix, iy, q); g.addColorStop(0, '#fff3bd'); g.addColorStop(.3, '#ffc850'); g.addColorStop(.66, '#d8691f'); g.addColorStop(.9, '#5c1c0e'); g.addColorStop(1, '#1c0a0c'); c.fillStyle = g; c.beginPath(); c.arc(ix, iy, q, 0, TAU); c.fill();
      c.lineWidth = 1.6; const f = rng(9); for (let k = 0; k < 76; k++) { const a = k / 76 * TAU + f() * .05, r0 = q * (.2 + f() * .2), r1 = q * (.7 + f() * .22); c.strokeStyle = k % 3 ? 'rgba(96,30,10,.42)' : 'rgba(255,236,170,.4)'; c.beginPath(); c.moveTo(ix + Math.cos(a) * r0, iy + Math.sin(a) * r0); c.lineTo(ix + Math.cos(a) * r1, iy + Math.sin(a) * r1); c.stroke(); }
      const ph = q * .9, pw = 9 + 5 * Math.sin(t * .9); c.fillStyle = '#04050a'; c.beginPath(); c.moveTo(ix, iy - ph); c.quadraticCurveTo(ix + pw * 1.7, iy, ix, iy + ph); c.quadraticCurveTo(ix - pw * 1.7, iy, ix, iy - ph); c.fill();
      c.fillStyle = 'rgba(255,255,255,.92)'; c.beginPath(); c.ellipse(ix - 34, iy - 36, 8, 6, -.5, 0, TAU); c.fill();
      c.lineWidth = 44; c.strokeStyle = 'rgba(3,8,16,.5)'; c.filter = 'none'; c.stroke(slit); c.lineWidth = 20; c.stroke(slit); c.restore();
      const lids = new Path2D(); lids.rect(x - R - 5, y - R - 5, R * 2 + 10, R * 2 + 10); lids.addPath(slit); c.fillStyle = `rgba(4,16,36,${.84 * o})`; c.fill(lids, 'evenodd');
      c.strokeStyle = `rgba(255,190,110,${.5 * o})`; c.lineWidth = 2; c.stroke(slit); c.restore();
      c.strokeStyle = `rgba(190,216,236,${.5 * o})`; c.lineWidth = 1.6; c.beginPath(); c.arc(x, y, R - 1, 0, TAU); c.stroke(); glow(c, ix, iy, 300, [255, 160, 70], .17 * e);
    }
    ridge(c, 600, 80, 7, '#23475f', {f: .005}); fog(c, 600, 150, [130, 180, 196], .6, 5, t); ridge(c, 664, 50, 17, '#112a40', {f: .006, tree: 22}); fog(c, 676, 110, [120, 170, 190], .55, 15, t);
    ridge(c, 746, 34, 27, '#091826', {f: .004}); const r = rng(5); c.fillStyle = '#071420'; for (let k = 0; k < 9; k++) { const X = 420 + k * 95 + r() * 20, hh = 90 + r() * 90 + 30 * Math.sin(k / 8 * Math.PI), W2 = 30 + r() * 14, l = (r() - .5) * 18, Y = 758; c.fillStyle = '#071420'; c.fill(curve([[X - W2 / 2, Y, 1], [X - W2 / 2 + l * .5, Y - hh * .7], [X - W2 * .3 + l, Y - hh], [X + W2 * .34 + l, Y - hh * .96], [X + W2 / 2 + l * .5, Y - hh * .6], [X + W2 / 2, Y, 1]])); c.strokeStyle = `rgba(190,222,236,${.5 + .2 * o})`; c.lineWidth = 1.6; c.stroke(curve([[X - W2 / 2 + l * .5, Y - hh * .7], [X - W2 * .3 + l, Y - hh], [X + W2 * .34 + l, Y - hh * .96]], false)); if (k % 2 === 0) { const a = .35 + .6 * o; glow(c, X + l * .5, Y - hh * .55, 46, [255, 190, 90], .6 * a); c.strokeStyle = `rgba(255,214,140,${a})`; c.lineWidth = 2; c.beginPath(); c.moveTo(X + l * .5 - 6, Y - hh * .55 + 9); c.lineTo(X + l * .5, Y - hh * .55 - 10); c.lineTo(X + l * .5 + 6, Y - hh * .55 + 9); c.moveTo(X + l * .5, Y - hh * .55 - 10); c.lineTo(X + l * .5, Y - hh * .55 + 14); c.stroke(); } }
    fog(c, 770, 110, [120, 172, 190], .7, 25, t, 9); ridge(c, 868, 60, 37, '#030a12', {f: .005}); c.lineCap = 'round'; for (let k = 0; k < 220; k++) { const X = r() * W, h2 = 16 + r() * 40, b = (r() - .5) * 18 + 4 * Math.sin(t + X * .02); c.strokeStyle = '#030a12'; c.lineWidth = 1.8; c.beginPath(); c.moveTo(X, 868); c.quadraticCurveTo(X, 868 - h2 * .6, X + b, 850 - h2); c.stroke(); }
    c.save(); c.translate(1262, 812); c.scale(1.5, 1.5); c.translate(0, -26); c.fillStyle = '#030a12'; c.fill(curve([[-8, 30, 1], [-14, 6], [-8, -16], [2, -26], [12, -22], [22, -14, 1], [10, -12], [12, 6], [4, 30, 1]])); c.fill(poly([[-12, 4], [-34, 30], [-4, 26]])); c.restore();
  }});
})();
