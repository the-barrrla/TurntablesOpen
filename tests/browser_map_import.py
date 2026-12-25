"""Карта из SVG: названия достаются из файла и ложатся надписями на свои места; без названий и для поля боя — просто картинка; SVG и TIFF
для обводки в редакторе карт. Запуск: python tests/browser_map_import.py [svg|psd|pic] [папка для снимков]"""
import gzip
import os
import sys

from town_util import *
import psd_make
from PIL import Image, ImageChops, ImageFilter
from playwright.sync_api import sync_playwright

PARTS = [a for a in sys.argv[1:] if a in ("svg", "psd", "pic")] or ["svg", "psd", "pic"]
OUT = next((a for a in sys.argv[1:] if a not in ("svg", "psd", "pic")), "")
TMP = tempfile.mkdtemp()

LAND = '''<rect width="1200" height="800" fill="#9cc3cf"/><path d="M180 190C300 90 520 130 640 110S960 120 1040 260 1010 560 860 640 520 720 380 650 90 420 180 190Z" fill="#e8d9ac" stroke="#7a5c33" stroke-width="5"/>
<path d="M520 220l50-80 50 80zM600 240l60-100 60 100zM700 230l45-75 45 75z" fill="#b39a70" stroke="#4a3820" stroke-width="4"/><path d="M300 420q60-50 120 0t120 0" fill="none" stroke="#5b8ea0" stroke-width="7"/>'''
FULL = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd" [<!ENTITY ns_ai "http://ns.adobe.com/x/">]>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 1200 800" width="600px" height="400px" onload="window.top.HACK = 1">
<title>Карта</title><style>.sea {{ font-family: 'TrajanPro-Regular', 'Trajan Pro'; font-size: 44px; fill: #1f4f78; letter-spacing: 9px; font-style: italic }} .town {{ font: 700 24px Lora; fill: #2b1b0c }}</style>
<script>window.top.HACK = 1</script>
<defs><path id="ark" d="M480 330A330 330 0 0 1 860 330"/><text x="10" y="10">Не рисуется</text></defs>
{LAND}
<text class="town" x="300" y="300" stroke="#ffffff" stroke-width="6" text-anchor="middle">Белый Брод</text><text class="town" x="300" y="300" text-anchor="middle">Белый Брод</text>
<text transform="translate(150 700) rotate(-20)" class="sea">Море Бурь</text>
<text style="font-size: 34px; font-family: serif; fill: rgb(140, 40, 30); text-transform: uppercase"><textPath xlink:href="#ark" startOffset="50%" text-anchor="middle">Железные горы</textPath></text>
<text x="700" y="480" font-size="26" font-family="Arial"><tspan x="700" y="480">Старый</tspan>
  <tspan x="700" y="512">тракт</tspan></text>
<g font-family="Caveat" font-size="40" fill="#23522c"><text x="380" y="560">Л</text><text x="402" y="560">е</text><text x="420" y="560">с</text></g>
<text x="900" y="700" display="none">Скрыто</text><text x="900" y="720" font-size="20" opacity="0">Прозрачно</text>
<image href="http://127.0.0.1:9/far.png" width="10" height="10"/>
</svg>'''
PLAIN = f'<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="200mm" viewBox="0 0 1200 800">{LAND}</svg>'


def file(name, text):
    path = os.path.join(TMP, name)
    with open(path, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode())
    return path


def shot(p, name):
    if OUT:
        p.screenshot(path=os.path.join(OUT, name + ".png"))


def choose(p, path, sel=".cm-upload input[type=file]"):
    p.locator(sel).first.set_input_files(path)


def page(b, w=1180, h=820):
    p = tab(b, "gm", w, h)
    p.goto(BASE + f"/campaign/{cid}/map")
    p.wait_for_function("window.MapImport")
    p.evaluate("document.querySelectorAll('details.cm-new').forEach(d => d.open = true)")
    return p


def svg(b):
    print("— названия из SVG —")
    p = page(b)
    choose(p, file("Побережье.svg", FULL))
    p.wait_for_selector(".mi-dlg[open]", timeout=30000)
    p.wait_for_timeout(500)
    shot(p, "mi-labels")
    ok(p.locator(".mi-num b").inner_text() == "6" and p.evaluate("window.HACK") is None, "найдено шесть названий, скрипты файла не сработали")
    ok("отдельно от файла" in p.locator(".mi-side").inner_text() and "Trajan" in p.locator(".mi-fams").inner_text(), "названы шрифты файла и картинка, которой в нём нет")
    px = "(x, y) => { const c = document.querySelector('.mi-pic'), d = c.getContext('2d').getImageData(Math.round(x * c.width), Math.round(y * c.height), 1, 1).data; return [...d].join(); }"
    p.click("[data-mi=pic]")
    p.wait_for_timeout(200)
    shot(p, "mi-pic")
    full = p.evaluate("document.querySelector('.mi-pic').toDataURL().length")
    p.click("[data-mi=labels]")
    p.click(".mi-dlg [data-mf-font]")
    p.wait_for_selector(".mf-dlg[open] .mf-tile")
    p.keyboard.press("Escape")
    p.wait_for_timeout(200)
    ok(not p.locator(".mf-dlg[open]").count() and p.locator(".mi-dlg[open]").count() == 1 and full > 1000, "окно «Шрифт» закрывается, окно карты остаётся")
    with p.expect_navigation(timeout=40000):
        p.click("[data-mi-go]")
    p.wait_for_function("window.CampMap && document.querySelectorAll('.cm-labels .ml').length")
    p.wait_for_timeout(700)
    shot(p, "mi-map")
    m = q("SELECT * FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]
    ok(m["title"] == "Побережье" and (m["w"], m["h"]) == (4096, 2731) and m["file"].endswith(".webp"), "карта названа по файлу, картинка крупная: 4096 × 2731")
    L = {x["t"]: x for x in gm.get(f"/map/{m['id']}/data").get_json()["labels"]["rows"]}
    ok(set(L) == {"Белый Брод", "Море Бурь", "ЖЕЛЕЗНЫЕ ГОРЫ", "Старый", "тракт", "Лес"}, "тексты верные: строки отдельно, буквы россыпью собраны в слово, скрытое не взято")
    a = L["Белый Брод"]
    ok(abs(a["x"] - .25) < .004 and abs(a["y"] - (300 - 8) / 800) < .006 and a["h"] == "#ffffff" and a["c"] == "#2b1b0c" and a["f"] == "lora" and a["w"] == 1 and abs(a["s"] - 20) < 1, "место, размер, шрифт и белая обводка из второго текста")
    a = L["Море Бурь"]
    ok(abs(a["a"] + 20) < 1 and a["f"] == "cormorantsc" and a["c"] == "#1f4f78" and a["i"] == 1 and a["sp"] > 5, "наклон, разрядка и похожий шрифт вместо Trajan")
    a = L["ЖЕЛЕЗНЫЕ ГОРЫ"]
    ok(30 < a["b"] < 75 and abs(a["a"]) < 3 and abs(a["x"] - 670 / 1200) < .01 and a["c"] == "#8c281e", f"надпись по дуге осталась дугой: {a['b']}°")
    ok(L["Лес"]["f"] == "caveat" and L["Старый"]["f"] == "ptsans" and L["Старый"]["y"] < L["тракт"]["y"], "Arial заменён на PT Sans, Caveat есть на сайте")
    im = Image.open(os.path.join(A.MAP_DIR, m["file"])).convert("RGB")
    near = [im.getpixel((int(4096 * x), int(2731 * y))) for x in (.2, .22, .25, .28, .3) for y in (.36, .365, .37)]
    ok(all(r > 200 for r, g, b_ in near), "с картинки эти названия убраны")
    p.context.close()

    print("— окно на планшете стоя —")
    p = page(b, 820, 1180)
    choose(p, file("Сжатая.svgz", gzip.compress(FULL.encode())))
    p.wait_for_selector(".mi-dlg[open]", timeout=30000)
    p.wait_for_timeout(400)
    shot(p, "mi-port")
    ok(p.evaluate("(() => { const d = document.querySelector('.mi-dlg'); return d.scrollWidth <= d.clientWidth + 1; })()"), "сжатый SVGZ читается, окно помещается")
    p.click("[data-close-dialog]:visible")
    p.wait_for_timeout(200)
    ok(p.evaluate("document.querySelector('.cm-upload input[type=file]').files.length") == 0, "«Отмена» убирает файл из формы")
    p.context.close()


def psd(b):
    print("— названия из PSD —")
    data, bare = psd_make.world()
    path = file("Острова.psd", data)
    p = page(b)
    choose(p, path)
    p.wait_for_function("document.querySelector('.cm-upload .dz.busy .dz-size')?.textContent === 'читаю…'")
    p.wait_for_selector(".mi-dlg[open]", timeout=60000)
    p.wait_for_timeout(500)
    shot(p, "psd-labels")
    ok(p.locator("#mi-t").inner_text() == "Карта из PSD" and p.locator(".mi-num b").inner_text() == "7" and "TrajanPro" in p.locator(".mi-fams").inner_text(), "окно то же, что у SVG: семь названий и шрифты файла")
    ok("На сайте таких нет, взяты похожие" in p.locator(".mi-fams").inner_text(), "сказано, что шрифтов файла на сайте нет")
    p.click("[data-mi=pic]")
    p.wait_for_timeout(200)
    shot(p, "psd-pic")
    p.click("[data-mi=labels]")
    with p.expect_navigation(timeout=40000):
        p.click("[data-mi-go]")
    p.wait_for_function("window.CampMap && document.querySelectorAll('.cm-labels .ml').length")
    p.wait_for_timeout(700)
    shot(p, "psd-map")
    m = q("SELECT * FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]
    L = {x["t"]: x for x in gm.get(f"/map/{m['id']}/data").get_json()["labels"]["rows"]}
    ok(m["title"] == "Острова" and len(L) == 7 and L["Северный край"]["f"] == "cormorantsc" and L["Железные горы"]["f"] == "ptsans" and L["Залив Туманов"]["b"] > 50, "названия легли надписями, шрифты подобраны похожие")
    a, c = Image.open(os.path.join(A.MAP_DIR, m["file"])).convert("RGB"), bare
    far = ImageChops.difference(*(im.crop((120, 105, 420, 160)).filter(ImageFilter.GaussianBlur(3)).convert("L") for im in (a, c))).getextrema()[1]
    ok(a.size == c.size and far < 14, f"на картинке под ними букв нет: разница с картой без текстов — {far} из 255")
    choose(p, path)
    p.wait_for_selector(".mi-dlg[open]", timeout=60000)
    p.click("[data-mi=pic]")
    with p.expect_navigation(timeout=40000):
        p.click("[data-mi-go]")
    m2 = q("SELECT * FROM campaign_maps WHERE kind = 'world' ORDER BY id DESC LIMIT 1")[0]
    ok(m2["id"] != m["id"] and not gm.get(f"/map/{m2['id']}/data").get_json()["labels"]["rows"], "«Оставить на картинке»: карта как в файле, надписей нет")
    doc = psd_make.PSDImage.new("RGB", (300, 200))
    psd_make.ground(doc)
    p.evaluate("document.querySelectorAll('details.cm-new').forEach(d => d.open = true)")
    choose(p, file("Без_текста.psd", psd_make.done(doc)[0]))
    p.wait_for_function("(document.querySelector('.cm-upload input[type=file]').files[0] || {}).type === 'image/webp'", timeout=30000)
    ok(not p.locator(".mi-dlg[open]").count() and p.evaluate("document.querySelector('.cm-upload [name=title]').value") == "Без текста", "PSD без текста: окна нет, картинка готова")
    p.context.close()

    print("— окно на планшете стоя —")
    p = page(b, 820, 1180)
    choose(p, path)
    p.wait_for_selector(".mi-dlg[open]", timeout=60000)
    p.wait_for_timeout(400)
    shot(p, "psd-port")
    ok(p.evaluate("(() => { const d = document.querySelector('.mi-dlg'); return d.scrollWidth <= d.clientWidth + 1; })()"), "окно помещается")
    p.context.close()


def pic(b):
    print("— SVG без названий —")
    p = page(b)
    choose(p, file("Остров_сокровищ.svg", PLAIN))
    p.wait_for_function("(document.querySelector('.cm-upload input[type=file]').files[0] || {}).type === 'image/webp'", timeout=20000)
    ok(not p.locator(".mi-dlg[open]").count() and p.evaluate("document.querySelector('.cm-upload [name=title]').value") == "Остров сокровищ", "без названий окна нет, имя карты подставлено")
    shot(p, "mi-form")
    choose(p, file("Битый.svg", "<html>это не карта"))
    p.wait_for_function("!document.querySelector('.cm-upload input[type=file]').files.length")
    ok("Не получилось прочитать SVG" in p.locator("body").inner_text(), "негодный файл: сказано об этом, форма пустая")

    print("— поле боя —")
    p.goto(BASE + f"/campaign/{cid}/map?tab=fields")
    p.click("[data-dialog=vtt-new]:visible >> nth=0")
    choose(p, file("Склеп 30x20.svg", FULL), "#vtt-new input[data-svg]")
    p.wait_for_function("(document.querySelector('#vtt-new input[data-svg]').files[0] || {}).type === 'image/webp'", timeout=20000)
    with p.expect_navigation(timeout=40000):
        p.locator("#vtt-new form").first.locator("button.btn:not([type=button])").click()
    f = q("SELECT * FROM campaign_maps WHERE kind = 'field' ORDER BY id DESC LIMIT 1")[0]
    ok(f["w"] == 4096 and "Склеп" in f["title"], f"SVG стал полем «{f['title']}»")

    print("— обводка в редакторе карт —")
    im = Image.new("RGB", (400, 250), (60, 120, 170))
    im.paste((220, 200, 150), (120, 60, 300, 200))
    path = os.path.join(TMP, "Скан.tif")
    im.save(path)
    for path, name in ((path, "Скан"), (file("Контур.svg", PLAIN), "Контур")):
        p.goto(f"{BASE}/campaign/{cid}/world/new")
        p.wait_for_function("window.WM && (WM.w || document.querySelector('[data-wm-start-title]').value)")
        p.set_input_files("[data-wm-img]", path)
        p.wait_for_function("WM.tool === 'trace' && !document.querySelector('.wm-trace').hidden", timeout=20000)
        ok(p.evaluate("document.querySelector('.wm-trace').naturalWidth") > 300, f"«{name}» лёг под обводку")
    p.context.close()


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for name in PARTS:
        {"svg": svg, "psd": psd, "pic": pic}[name](b)
    b.close()
ok(not errors, "ошибок на страницах нет" + (": " + "; ".join(errors) if errors else ""))
print("ALL OK", flush=True)
os._exit(0)
