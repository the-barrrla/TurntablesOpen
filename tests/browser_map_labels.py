"""Надписи поверх карты в браузере: поставить, повернуть, изогнуть, сменить шрифт, отменить, скрыть; что видит игрок и телевизор;
обрывок, порванная карта, печать. Запуск: python tests/browser_map_labels.py [edit|view|own]"""
import io
import json
import os
import sys

from town_util import *
from playwright.sync_api import sync_playwright

PARTS = sys.argv[1:] or ["edit", "view", "own"]
with open("turntables/learn_map.webp", "rb") as f:
    raw = f.read()
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (io.BytesIO(raw), "coast.webp")}, content_type="multipart/form-data")
mid = q("SELECT MAX(id) AS id FROM campaign_maps")[0]["id"]
do(gm, f"/map/{mid}/edit", action="publish", on="1")
page_url = BASE + f"/campaign/{cid}/map?m={mid}"


def rows():
    return [{**json.loads(r["look"]), "t": r["text"], "x": r["x"], "y": r["y"], "hidden": r["hidden"]} for r in q("SELECT * FROM map_labels WHERE map_id = ? ORDER BY id", (mid,))]


def spot(p, x, y):
    r = p.evaluate("(() => { const r = CampMap.world.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    return r[0] + r[2] * x, r[1] + r[3] * y


def drag(p, sel, dx, dy):
    b = p.locator(sel).bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
    p.mouse.move(x, y); p.mouse.down(); p.mouse.move(x + dx, y + dy, steps=5); p.mouse.up()


def settle(p):
    p.wait_for_timeout(500)
    p.wait_for_load_state("networkidle")


def edit(b):
    print("— Мастер ставит надпись —")
    p = tab(b, "gm", 1180, 820)
    p.goto(page_url)
    p.click("[data-cm-mode=label]")
    p.mouse.click(*spot(p, .3, .5))
    p.keyboard.type("Залив Туманов")
    settle(p)
    ok([l["t"] for l in rows()] == ["Залив Туманов"], "нажал на карту, набрал текст — надпись сохранилась сама")
    p.click("[data-kind='2']"); settle(p)
    l = rows()[0]
    ok(l["f"] == "ptserif" and l["i"] == 1 and l["c"] == "#1f4f78", "готовый вид «Море»: курсив, синий, свой шрифт")
    side, map_ = p.locator(".ml-panel").bounding_box(), p.locator(".cm-stage").bounding_box()
    ok(side["x"] >= map_["x"] + map_["width"], "панель стоит рядом с картой и её не закрывает")
    drag(p, ".ml-h[data-k=bend]", 0, -60); settle(p)
    ok(rows()[0]["b"] > 30 and p.locator(".cm-labels textPath").count() == 1, "потянул верхний кружок — надпись легла дугой")
    drag(p, ".ml-h[data-k=turn]", 0, 60); settle(p)
    a = rows()[0]["a"]
    ok(a > 10, "правый кружок поворачивает")
    s = rows()[0]["s"]
    drag(p, ".ml-h[data-k=size]", -50, -20); settle(p)
    ok(rows()[0]["s"] > s * 1.2, "нижний кружок меняет размер")
    p.click(".ml-font")
    p.wait_for_selector(".mf-dlg[open] [data-mf=lora]")
    ok(p.locator(".mf-dlg .mf-tile").count() >= 40 and p.locator(".mf-dlg .mf-s").first.inner_text() == "Залив Туманов", "окно «Шрифт»: образец — сам текст надписи")
    p.keyboard.press("Escape"); p.wait_for_timeout(200)
    ok(p.locator(".ml-panel").is_visible() and not p.locator(".mf-dlg[open]").count(), "Escape закрыл окно, панель осталась")
    p.click(".ml-font"); p.click(".mf-dlg [data-mf=lora]"); settle(p)
    ok(rows()[0]["f"] == "lora" and p.evaluate("document.fonts.check('30px Lora', 'Я')"), "шрифт сменился, его файл загружен")
    p.click("[data-c='c:#9c1f1f']"); p.click("[data-c='h:']"); settle(p)
    ok(rows()[0]["c"] == "#9c1f1f" and rows()[0]["h"] == "" and not p.locator(".ml-panel [data-k=hw]").is_visible(), "цвет букв и «без обводки»; толщина обводки тогда не нужна")
    x = rows()[0]["x"]
    c = spot(p, x, rows()[0]["y"])
    p.mouse.move(*c); p.mouse.down(); p.mouse.move(c[0] + 90, c[1] + 10, steps=5); p.mouse.up(); settle(p)
    ok(rows()[0]["x"] > x + .08, "надпись перетащили по карте")
    before = p.evaluate("CampMap.pz.tx")
    p.click(".ml-foot [data-act=copy]"); settle(p)
    ok(len(rows()) == 2, "«Такая же рядом»")
    p.click(".ml-foot [data-act=del]"); settle(p)
    ok(len(rows()) == 1 and not p.locator(".ml-panel").is_visible(), "убрали копию")
    p.click("[data-cm-undo]"); settle(p)
    ok(len(rows()) == 2, "стрелка над картой вернула стёртую")
    p.click("[data-cm-undo]"); settle(p); p.click("[data-cm-undo]"); settle(p)
    ok(len(rows()) == 1 and abs(rows()[0]["x"] - x) < .001, "ещё два шага назад: копии нет, надпись на прежнем месте")
    p.locator(".ml-card [data-eye]").first.click(); settle(p)
    ok(rows()[0]["hidden"] == 1 and p.locator(".cm-labels .off").count() == 1, "глазок в списке скрывает надпись от игроков, у Мастера она бледная")
    p.click("[data-cm-mode=view]")
    p.mouse.click(*spot(p, .5, .2)); p.wait_for_timeout(300)
    ok(len(rows()) == 1 and p.evaluate("CampMap.pz.tx") == before, "в режиме «Смотреть» нажатие надписей не ставит")
    p.context.close()
    for w, h in ((820, 1180), (390, 800)):
        p = tab(b, "gm", w, h, touch=True)
        p.goto(page_url); p.click("[data-cm-mode=label]")
        p.locator(".ml-go").first.scroll_into_view_if_needed(); p.click(".ml-go"); p.wait_for_timeout(600)
        l = rows()[0]
        pan, at = p.locator(".ml-panel").bounding_box(), spot(p, l["x"], l["y"])
        ok(at[1] < pan["y"] and p.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}×{h}: панель снизу, надпись над ней")
        p.context.close()


def view(b):
    print("— игрок, телевизор, обрывок, порванная карта, печать —")
    look = [{"t": "Железные горы", "x": .2, "y": .3, "f": "cormorantsc", "s": 34, "b": 40}, {"t": "Северный край", "x": .42, "y": .42, "f": "forum", "s": 60, "sp": 26}, {"t": "Логово лича", "x": .12, "y": .62, "hidden": 1}]
    do(gm, f"/map/{mid}/labels", act="add", body=json.dumps(look))
    p = tab(b, "pl", 1180, 820)
    p.goto(page_url); p.wait_for_timeout(600)
    ok(p.locator(".cm-labels g.ml").count() == 2 and "Логово лича" not in p.content(), "игрок видит две надписи, скрытой нет и в разметке")
    ok(p.evaluate("getComputedStyle(document.querySelector('.cm-labels')).pointerEvents") == "none", "нажатия надписи не перехватывают")
    do(gm, f"/map/{mid}/labels", act="add", body=json.dumps([{"t": "Новый порт", "x": .7, "y": .8}]))
    p.wait_for_function("document.querySelectorAll('.cm-labels g.ml').length === 3", timeout=9000)
    ok(True, "новая надпись появилась у игрока без перезагрузки")
    p.context.close()
    do(gm, f"/map/{mid}/edit", action="tv")
    p = tab(b, "gm", 1600, 900)
    p.goto(BASE + "/tv"); p.wait_for_timeout(1200)
    ok(p.locator(".tv-map-box .cm-labels g.ml").count() == 3 and "Логово лича" not in p.content(), "на телевизоре — то же, что у игроков")
    p.goto(BASE + f"/map/{mid}/print"); p.wait_for_timeout(600)
    ok(p.locator(".mpr-win svg g.ml").count() == 3, "на листе для печати надписи есть")
    p.select_option("[data-n]", "2")
    ok(p.locator(".mpr-win svg").count() == 4, "на плакате — на каждом листе")
    ink = "(cv) => { const c = document.querySelector(cv), x = c.getContext('2d'), d = x.getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200 && d[i] < 70 && d[i + 1] < 60 && d[i + 2] < 60) n++; return n / (d.length / 4); }"
    p.goto(BASE + f"/campaign/{cid}/torn/new?map={mid}"); p.wait_for_selector(".trm-sheet canvas:not([hidden]), [data-sheet] canvas:not([hidden])"); p.wait_for_timeout(400)
    words = p.evaluate(ink, "[data-sheet] canvas")
    p.evaluate("document.querySelector('[name=map]').selectedOptions[0].removeAttribute('data-labels'); document.querySelector('[name=map]').dispatchEvent(new Event('change'))"); p.wait_for_timeout(1500)
    ok(words > p.evaluate(ink, "[data-sheet] canvas") * 1.05, "порванная карта несёт надписи")
    p.goto(page_url); p.click(".cm-more summary"); p.click("[data-ms-start]"); p.wait_for_timeout(200)
    p.mouse.move(*spot(p, .05, .1)); p.mouse.down(); p.mouse.move(*spot(p, .6, .7), steps=6); p.mouse.up()
    p.wait_for_selector("#cm-scrap[open]")
    p.wait_for_function("!document.querySelector('#cm-scrap').classList.contains('busy')"); p.wait_for_timeout(300)
    ok(p.evaluate(ink, "#cm-scrap canvas") > .004, "обрывок загруженной карты вырезается, и надписи на нём есть")
    p.context.close()


def own(b):
    print("— свои шрифты —")
    p = tab(b, "gm", 1180, 820)
    p.goto(page_url)
    p.click("[data-cm-mode=label]"); p.mouse.click(*spot(p, .3, .5)); p.keyboard.type("Железный тракт"); settle(p)
    p.click(".ml-font"); p.wait_for_selector(".mf-dlg[open] .mf-tile")
    ok(p.locator(".mf-list h3").first.inner_text() != "Свои", "пока своих нет, группы «Свои» нет")
    add = lambda *names: p.set_input_files(".mf-add input", [os.path.join("static", "fonts", n) for n in names])
    add("kurale-400-cyrillic.woff2")
    p.wait_for_selector(".mf-own .fresh")
    ok(p.locator(".mf-list h3").first.inner_text() == "Свои" and not p.locator(".mf-own em").count(), "добавили шрифт: группа «Свои» первой, предупреждения нет")
    add("kurale-400-latin.woff2")
    p.wait_for_selector(".mf-own em")
    ok("русских букв нет" in p.locator(".mf-own em").first.inner_text(), "в шрифте одна латиница — окно предупреждает")
    p.set_input_files(".mf-add input", {"name": "битый.ttf", "mimeType": "font/ttf", "buffer": b"\x00\x01\x00\x00" + b"x" * 500})
    p.wait_for_selector("text=браузер не смог прочитать")
    ok(q("SELECT COUNT(*) AS n FROM own_fonts")[0]["n"] == 2, "битый файл на сайт не уходит")
    fid = "u" + str(q("SELECT MAX(id) AS id FROM own_fonts")[0]["id"])
    p.click(f"[data-mf={fid}]"); settle(p)
    ok(rows()[0]["f"] == fid and p.evaluate(f"[...document.fonts].some(f => f.family.includes('own-{fid}') && f.status === 'loaded')"), "надпись написана своим шрифтом")
    ok("нет русских букв" in p.locator(".ml-lack").inner_text(), "в панели — чего в шрифте нет")
    p.fill(".ml-panel [data-k=t]", "Iron Road"); settle(p)
    ok(not p.locator(".ml-lack").is_visible(), "для латинского текста предупреждения нет")
    t = tab(b, "pl", 820, 1180)
    do(gm, f"/map/{mid}/labels", act="add", body=json.dumps([{"t": "North", "x": .5, "y": .3, "f": fid, "s": 40}]))
    t.goto(page_url); t.wait_for_function(f"[...document.fonts].some(f => f.family.includes('own-{fid}') && f.status === 'loaded')", timeout=6000)
    ok(True, "у игрока свой шрифт загрузился")
    t.context.close()
    p.click(".ml-font"); p.click(f"[data-mf-del={fid}]"); p.locator("dialog[open] button", has_text="Удалить").last.click(); settle(p)
    ok(len(q("SELECT 1 FROM own_fonts")) == 1 and rows()[0]["f"] == "alegreya" and p.locator(".mf-dlg[open]").count() == 1, "удалили шрифт: надпись перешла на Alegreya, окно открыто")
    p.context.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for name in PARTS:
        {"edit": edit, "view": view, "own": own}[name](b)
    b.close()
ok(not errors, "ошибок на страницах нет" + (": " + "; ".join(errors) if errors else ""))
print("ALL OK", flush=True)
os._exit(0)
