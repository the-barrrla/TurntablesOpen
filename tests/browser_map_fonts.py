"""Шрифт названий у нарисованных карт: вся карта и одна подпись в редакторах мира и города, картинка для игроков, печать, запасной
шрифт после удаления своего. Запуск: python tests/browser_map_fonts.py [world|town] [папка для снимков]"""
import os
import sys

from town_util import *
from playwright.sync_api import sync_playwright

PARTS = [a for a in sys.argv[1:] if a in ("world", "town")] or ["world", "town"]
OUT = next((a for a in sys.argv[1:] if a not in ("world", "town")), "")
SAVED = "document.querySelector('[data-wm-state]').textContent === 'Сохранено'"
FAMS = """(cv => { const F = Object.getOwnPropertyDescriptor(CanvasRenderingContext2D.prototype, 'font'), T = CanvasRenderingContext2D.prototype.fillText;
  window.USED = new Map(); CanvasRenderingContext2D.prototype.fillText = function (s, ...a) { USED.set(String(s), F.get.call(this) + ' | ' + this.fillStyle); return T.call(this, s, ...a); }; })()"""


def shot(p, name):
    if OUT:
        p.screenshot(path=os.path.join(OUT, name + ".png"))


def pick(p, fid):
    p.wait_for_selector(".mf-dlg[open] .mf-tile")
    p.click(f".mf-dlg [data-mf='{fid}']")
    p.wait_for_timeout(700)


def world(b):
    print("— карта мира —")
    p = tab(b, "gm", 1180, 820)
    p.goto(BASE + f"/campaign/{cid}/world/new")
    p.wait_for_selector("[data-wm-draft]:not([hidden])")
    p.click("[data-wm-keep]")
    p.wait_for_function(SAVED)
    p.evaluate("(() => { const w = WM.w; w.title = 'Северные земли'; w.names = [{ t: 'Железные горы', x: 800, y: 420, len: 330, bend: 20, k: 'mount' }, { t: 'Море Бурь', x: 800, y: 760, len: 300, bend: 0, k: 'sea' }]; WM.remake(); WM.changed(); })()")
    p.wait_for_timeout(400)
    p.wait_for_function(SAVED)
    p.evaluate(FAMS)
    used = lambda s: (p.evaluate("(() => { USED.clear(); WM.full(); })()"), p.wait_for_timeout(250), p.evaluate(f"USED.get({json.dumps(s)}) || ''"))[2]
    was = used("Ж")
    ok("Alegreya" in was, "сначала пишет шрифт стиля")
    p.click("[data-g=world]")
    ok("Как у стиля" in p.locator(".wm-side [data-mf-font]").inner_text(), "в панели «Мир» есть «Шрифт названий»")
    p.click(".wm-side [data-mf-font]")
    pick(p, "lora")
    ok(p.evaluate("WM.w.look.font") == "lora" and "Lora" in used("Ж") and "Lora" in used("Б") and "bold" in used("Ж"), "вся карта пишется выбранным шрифтом, жирность стиля осталась")
    p.click(".wm-side [data-mf-font]")
    pick(p, "forum")
    ok("Forum" in used("Ж") and "bold" not in used("Ж"), "у шрифта без жирного подделки нет")
    p.wait_for_function(SAVED)
    p.click("[data-g=name]")
    p.wait_for_timeout(500)
    x, y = p.evaluate("(() => { const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.x + 800 * WM.pz.z + WM.pz.tx, r.y + 402 * WM.pz.z + WM.pz.ty]; })()")
    p.mouse.click(x, y)
    p.wait_for_selector(".wm-pop [data-mf-card]")
    p.click(".wm-pop [data-mf-font]")
    p.wait_for_selector(".mf-dlg[open]")
    p.keyboard.press("Escape")
    p.wait_for_timeout(250)
    ok(not p.locator(".mf-dlg[open]").count() and p.locator(".wm-pop").is_visible(), "Escape закрывает окно «Шрифт», карточка подписи остаётся")
    p.click(".wm-pop [data-mf-font]")
    pick(p, "caveat")
    p.click(".wm-pop [data-mf-c='ink:#9c1f1f']")
    p.click(".wm-pop [data-mf-c='halo:']")
    p.locator(".wm-pop [data-f=s]").fill("1.6")
    p.wait_for_timeout(500)
    n = p.evaluate("WM.w.names[0]")
    ok((n["f"], n["ink"], n["halo"], n["s"]) == ("caveat", "#9c1f1f", "", 1.6) and "Caveat" in used("Ж") and "#9c1f1f" in used("Ж") and "Forum" in used("Б"), "у подписи свой шрифт, цвет, размер и нет обводки; остальные прежние")
    shot(p, "wf-name")
    p.click(".wm-pop [data-mf-c='ink:auto']")
    ok("ink" not in p.evaluate("WM.w.names[0]"), "«А» возвращает цвет стиля")
    p.click(".wm-pop [data-mf-c='ink:#1f4f78']")
    p.click("[data-ok]")
    p.click("[data-wm-undo]")
    ok("f" not in p.evaluate("WM.w.names[0]"), "отмена убирает правки карточки разом")
    p.click("[data-wm-redo]")
    p.click("[data-g=world]")
    p.wait_for_timeout(400)
    shot(p, "wf-world")
    p.wait_for_function(SAVED)
    mid = p.evaluate("WM.cfg.mid")
    p.goto(BASE + f"/map/{mid}/draw")
    p.wait_for_function("window.WM && WM.w && WM.w.names.length === 2")
    ok(p.evaluate("[WM.w.look.font, WM.w.names[0].f, document.fonts.check('30px Forum', 'Ж'), document.fonts.check('30px Caveat', 'Ж')].join()") == "forum,caveat,true,true", "после перезагрузки шрифты карты загружены до рисования")
    p.goto(BASE + f"/map/{mid}/print")
    p.wait_for_function("document.querySelector('[data-state]').textContent === '' && document.querySelector('.mpr-win img').src.startsWith('blob:')", timeout=40000)
    ok(p.evaluate("document.fonts.check('30px Caveat', 'Ж')"), "печать рисует теми же шрифтами")
    p.context.close()


def city(b):
    print("— город —")
    r = do(gm, "/fonts/own", miss="")
    ok(not r.get_json()["ok"], "без файла свой шрифт не заводится")
    raw = open("static/fonts/kurale-400-cyrillic.woff2", "rb").read()
    fid = gm.post("/fonts/own", data={"csrf_token": gm.t, "file": (io.BytesIO(raw), "Городской.woff2")}, headers=FETCH, content_type="multipart/form-data").get_json()["font"]["id"]
    j = send(gm, f"/campaign/{cid}/town", town(title="Белый Брод", o={"folk": "dwarf", "font": fid}, names=[{"t": "Старая гавань", "x": 420, "y": 330, "s": 2, "a": 0, "k": "water"}, {"t": "Северный холм", "x": 560, "y": 100, "s": 2}]), title="Белый Брод", style="color").get_json()
    mid = j.get("mid") or q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
    p = tab(b, "gm", 1180, 820)
    p.goto(BASE + f"/map/{mid}/town")
    p.wait_for_function("window.TM && TM.ready")
    p.evaluate(FAMS)
    used = lambda s: p.evaluate(f"(async () => {{ USED.clear(); await TOWNS.picture(TM.w, TM.style, 800); return USED.get({json.dumps(s)}) || ''; }})()")
    ok(f"own-{fid}" in used("Белый Брод") and f"own-{fid}" in used("Старая гавань"), "город открылся со своим шрифтом Мастера")
    p.click("[data-g=town]")
    ok("Городской" in p.locator(".wm-side [data-mf-font]").inner_text(), "в панели «Город» он назван")
    shot(p, "tf-town")
    p.click("[data-g=name]")
    p.wait_for_timeout(500)
    x, y = p.evaluate("(() => { const r = document.querySelector('[data-wm-stage]').getBoundingClientRect(); return [r.left + TM.X(560), r.top + TM.Y(100)]; })()")
    p.mouse.click(x, y)
    p.wait_for_selector(".wm-pop [data-mf-card]")
    p.click(".wm-pop [data-mf-font]")
    pick(p, "lobster" if p.locator(".mf-dlg [data-mf=lobster]").count() else "lora")
    p.click(".wm-pop [data-mf-c='ink:#23522c']")
    p.wait_for_timeout(400)
    shot(p, "tf-name")
    ok("own-" not in used("Северный холм") and "#23522c" in used("Северный холм") and f"own-{fid}" in used("Старая гавань"), "у одной подписи другой шрифт и цвет")
    p.click("[data-act=ok]")
    p.wait_for_function(SAVED)
    do(gm, f"/fonts/own/{fid[1:]}/delete")
    p.goto(BASE + f"/map/{mid}/town")
    p.wait_for_function("window.TM && TM.ready")
    p.evaluate(FAMS)
    ok("Alegreya" in used("Белый Брод"), "свой шрифт удалили — карта пишет шрифтом стиля")
    p.context.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for name in PARTS:
        {"world": world, "town": city}[name](b)
    b.close()
ok(not errors, "ошибок на страницах нет" + (": " + "; ".join(errors) if errors else ""))
print("ALL OK", flush=True)
os._exit(0)
