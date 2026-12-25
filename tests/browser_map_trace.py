"""Обводка картинки по цвету в редакторе карт: море, лес, горы и снег снимаются с чужой карты нажатиями. Картинку рисует сам сайт из мира,
который известен заранее, поэтому видно, сколько угадано. Запуск: python tests/browser_map_trace.py [take|hand] [папка для снимков]"""
import base64
import os
import sys

from town_util import *
from playwright.sync_api import sync_playwright

PARTS = [a for a in sys.argv[1:] if a in ("take", "hand")] or ["take", "hand"]
OUT = next((a for a in sys.argv[1:] if a not in ("take", "hand")), "")
TMP = tempfile.mkdtemp()
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
HELP = """window.TT = {
  t: MAP.random(5, 'one'),
  wet: k => TT.t.H[k] < TT.t.sea,
  want: { sea: k => TT.wet(k), wood: k => !TT.wet(k) && TT.t.F[k] > .4 && TT.t.H[k] < .4, mount: k => TT.t.H[k] > .4, snow: k => !TT.wet(k) && TT.t.B[k] === 5 && TT.t.H[k] < .4 },
  got: { sea: k => WM.w.H[k] < WM.w.sea, wood: k => WM.w.H[k] >= WM.w.sea && WM.w.F[k] > .4, mount: k => WM.w.H[k] - WM.w.sea > .4, snow: k => WM.w.H[k] >= WM.w.sea && WM.w.B[k] === 5 },
  n: k => { let s = 0; for (let i = 0; i < MAP.N; i++) s += TT.got[k](i) ? 1 : 0; return s; },
  hit: k => { let a = 0, b = 0; for (let i = 0; i < MAP.N; i++) { const x = TT.want[k](i), y = TT.got[k](i); a += x && y; b += x || y; } return +(a / b).toFixed(2); },
  spot: k => {                               // сюда нажал бы человек: внутри пятна, где цвет для него обычный
    const { GW, GH, N } = MAP, m = Uint8Array.from({ length: N }, (_, i) => +!!TT.want[k](i)), d = MAP.edt(m, 1), im = document.querySelector('.wm-trace'), c = Object.assign(document.createElement('canvas'), { width: GW, height: GH }).getContext('2d'), L = [];
    c.filter = 'blur(2px)'; c.drawImage(im, 0, 0, GW, GH);
    const px = c.getImageData(0, 0, GW, GH).data, ok = i => { const x = i % GW, y = (i / GW) | 0; return m[i] && x > 100 && x < 330 && y > 20 && y < 225; };
    let top = 0;
    for (let i = 0; i < N; i++) if (ok(i)) top = Math.max(top, d[i]);
    for (let i = 0; i < N; i++) if (ok(i) && d[i] > top * .5) L.push(i);
    const mid = [0, 1, 2].map(q => L.map(i => px[i * 4 + q]).sort((a, b) => a - b)[L.length >> 1]), off = i => [0, 1, 2].reduce((s, q) => s + Math.abs(px[i * 4 + q] - mid[q]), 0), at = L.reduce((a, b) => (off(b) < off(a) ? b : a));
    return [(at % GW) * 4 + 2, ((at / GW) | 0) * 4 + 2];
  },
}; 1"""


def shot(p, name):
    if OUT:
        p.screenshot(path=os.path.join(OUT, name + ".png"))


def picture(p, style):
    p.goto(f"{BASE}/campaign/{cid}/world/new")
    p.wait_for_selector("[data-wm-draft]:not([hidden])")
    d = p.evaluate("async st => (await MAPS.picture(MAP.random(5, 'one'), st, { S: 1 })).toDataURL('image/jpeg', .9)", style)
    path = os.path.join(TMP, f"Чужая карта {style}.jpg")
    with open(path, "wb") as f:
        f.write(base64.b64decode(d.split(",")[1]))
    return path


def tap(p, x, y):
    a = p.evaluate("([x, y]) => { const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(), X = r.x + x * WM.pz.z + WM.pz.tx, Y = r.y + y * WM.pz.z + WM.pz.ty; return [X, Y, document.elementFromPoint(X, Y)?.closest('.wm-side') ? 1 : 0]; }", [x, y])
    if a[2]:
        raise SystemExit(f"точка {x}, {y} под панелью")
    p.mouse.click(a[0], a[1])
    p.wait_for_timeout(450)


def take(p, k, name):
    p.click(f".wm-trace-side [data-k='{k}']")
    tap(p, *p.evaluate(f"TT.spot('{name}')"))
    return p.evaluate(f"TT.hit('{name}')")


def tone(p, v):
    p.evaluate("v => { const e = document.querySelector('.wm-trace-side [data-tone]'); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); }", v)
    p.wait_for_timeout(700)


def load(p, path):
    p.set_input_files("[data-wm-img]", path)
    p.wait_for_function("WM.tool === 'trace' && !document.querySelector('.wm-trace').hidden", timeout=20000)
    p.evaluate(HELP)
    p.wait_for_timeout(400)


def part_take(b):
    print("— цветная карта —")
    p = tab(b, "gm", 1180, 820)
    load(p, picture(p, "color"))
    ok(p.evaluate("[WM.w.places.length, WM.w.title].join()") == "0,Чужая карта color", "случайный мир уступил место картинке: чистое море, имя от файла")
    ok(p.evaluate("TT.n('sea') === MAP.N"), "до первого нажатия карта пуста")
    shot(p, "tc-0")
    tap(p, 260, 860)
    ok(p.evaluate("TT.hit('sea')") > .8, f"море одним нажатием: совпало {p.evaluate('TT.hit(`sea`)')}")
    n = p.evaluate("TT.n('sea')")
    tap(p, 140, 500)
    ok(0 < p.evaluate("TT.n('sea')") - n < 1500 and "Убрано" in p.inner_text(".wm-hint, [data-wm-hint]"), "нажали на компас, и острова из него нет")
    for k, name, least in (("wood", "wood", .5), ("mount", "mount", .3), ("b:5", "snow", .6)):
        v = take(p, k, name)
        ok(v > least, f"{name}: совпало {v}")
    shot(p, "tc-1")
    p.click(".wm-trace-side [data-k='sea']")
    was = p.evaluate("[TT.n('wood'), TT.n('mount')]")
    n = p.evaluate("TT.n('sea')")
    tap(p, 100, 214)
    now = p.evaluate("[TT.n('wood'), TT.n('mount')]")
    ok(p.evaluate("TT.n('sea')") > n and all(abs(x - y) < 60 for x, y in zip(was, now)), "корабль убран, лес и горы на месте")

    print("— ползунок, пятно, отмена —")
    take(p, "wood", "wood")
    n = p.evaluate("TT.n('wood')")
    tone(p, 60)
    more = p.evaluate("TT.n('wood')")
    tone(p, 14)
    less = p.evaluate("TT.n('wood')")
    ok(less < n < more, f"ползунок: {less} < {n} < {more}")
    tone(p, 34)
    ok(abs(p.evaluate("TT.n('wood')") - n) < 5, "вернули ползунок — вернулся и лес")
    p.click(".wm-trace-side [data-again]")
    p.wait_for_timeout(400)
    ok(p.is_disabled(".wm-trace-side [data-tone]") and p.evaluate("TT.n('mount')") > 1000, "«Снять заново» забывает лес, горы остаются")
    p.click(".wm-trace-side [data-all='0']")
    take(p, "wood", "wood")
    one = p.evaluate("TT.n('wood')")
    ok(0 < one < n * .75, f"«Только здесь» берёт одно пятно: {one} из {n}")
    p.click(".wm-trace-side [data-all='1']")
    p.wait_for_timeout(500)
    ok(p.evaluate("TT.n('wood')") > one, "«Всюду такое» после нажатия добирает остальное")
    p.click("[data-wm-undo]")
    p.wait_for_timeout(400)
    ok(p.evaluate("TT.n('wood')") == one, "отмена возвращает одно пятно")
    p.click("[data-wm-redo]")
    p.wait_for_timeout(400)
    ok(p.evaluate("TT.n('wood')") > one and not p.is_disabled(".wm-trace-side [data-tone]"), "повтор возвращает всё, ползунок снова работает")
    p.wait_for_function(SAVED)
    n = p.evaluate("[TT.n('wood'), TT.n('sea'), TT.n('mount')]")
    p.reload()
    p.wait_for_function("window.WM && WM.w && WM.w.title")
    p.evaluate(HELP)
    ok(all(abs(x - y) < 40 for x, y in zip(p.evaluate("[TT.n('wood'), TT.n('sea'), TT.n('mount')]"), n)), "сохранилось и открылось таким же")
    p.context.close()


def part_hand(b):
    print("— карта на пергаменте, планшет стоя —")
    p = tab(b, "gm", 820, 1180)
    load(p, picture(p, "parchment"))
    p.click(".wm-trace-side [data-k='wood']")
    tap(p, 700, 400)
    ok(p.evaluate("TT.n('sea')") == 0, "без моря: вся картинка — суша")
    p.click("[data-wm-undo]")
    p.wait_for_timeout(300)
    ok(p.evaluate("TT.n('sea') === MAP.N"), "отмена вернула пустую карту")
    p.click(".wm-trace-side [data-k='sea']")
    tap(p, 260, 860)
    ok(p.evaluate("(() => { let s = 0; for (let i = 0; i < MAP.N; i++) s += TT.got.sea(i) && !TT.want.sea(i); return s; })()") < 900, "вода не протекла внутрь суши через устья рек")
    tap(p, 1480, 760)
    v = p.evaluate("TT.hit('sea')")
    ok(v > .8, f"море и суша одного цвета, берег нашёлся двумя нажатиями: совпало {v}")
    v = take(p, "wood", "wood")
    ok(v > .28, f"лес, нарисованный пером: совпало {v}")
    shot(p, "tc-port")
    print("— кисть и обводка вместе —")
    p.click(".wm-trace-side [data-brush]")
    ok(p.evaluate("WM.tool") == "land" and p.is_hidden(".wm-trace-side"), "«Дальше кистью» возвращает кисть суши")
    p.evaluate("() => { WM.keep(); MAP.brush(WM.w, 'land', 160, 700, 50, 1); WM.remake(); WM.changed(); }")
    land = "WM.w.h(160, 700) >= WM.w.sea"
    p.evaluate("WM.setTool('trace')")
    p.wait_for_timeout(300)
    ok(p.evaluate(land) and p.is_disabled(".wm-trace-side [data-tone]"), "после кисти ползунок не трогает нарисованное")
    p.click(".wm-trace-side [data-k='sea']")
    tap(p, 100, 214)
    ok(p.evaluate(land) and p.evaluate("TT.n('wood')") > 500, "новая вода ложится поверх, нарисованный остров и лес целы")
    p.click(".wm-trace-side [data-k='wood']")
    n = p.evaluate("TT.n('sea')")
    tap(p, 260, 860)
    ok("море" in p.inner_text(".wm-hint, [data-wm-hint]") and p.evaluate("TT.n('sea')") == n, "лес в море не сажается, сайт это говорит")
    p.click(".wm-trace-side [data-off]")
    ok(p.evaluate("!WM.trace.on && document.querySelector('.wm-trace').hidden"), "«Убрать» снимает картинку, карта остаётся")
    p.context.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for name in PARTS:
        {"take": part_take, "hand": part_hand}[name](b)
    b.close()
ok(not errors, "ошибок на страницах нет" + (": " + "; ".join(errors) if errors else ""))
print("ALL OK", flush=True)
os._exit(0)
