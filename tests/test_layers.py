"""Раздел 14: менеджер слоёв — окна и плашки не перекрывают друг друга.

Очередь с приоритетами, вытеснение и возврат окон, строка «Ещё N ждут», склейка тостов — tests/layers.cjs (Node.js).
Здесь — что менеджер подключён на всех страницах раньше скриптов окон и что окна сайта им пользуются."""
import pathlib
import re
import subprocess

from common import *

ROOT = pathlib.Path(__file__).resolve().parent.parent
r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("layers.cjs"))], capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0 and "layers.cjs: OK" in r.stdout, "очередь окон с приоритетами (layers.cjs):\n" + r.stdout[-2000:] + r.stderr[-3000:])

static = lambda name: (ROOT / "static" / name).read_text(encoding="utf-8")
live, fx, deal, tut, unsaved = static("live.js"), static("fx.js"), static("loot-deal.js"), static("tutorial.js"), static("unsaved.js")

# окна сайта сообщают менеджеру, что открылись, и ждут, когда показать нельзя
for kind in ("roll", "notice", "handout", "message"):
    ok(f"LY.show('{kind}'" in live, f"live.js: окно «{kind}» сообщает менеджеру слоёв, что открылось")
ok("LY.may('message')" in live and "LY.wait('message'" in live, "тайное послание ждёт окна поважнее")
ok("LY.want('handout'" in live and "hoMinimize(true, true)" in live, "материал сворачивается в значок «ждёт», когда открыто окно поважнее")
ok("(после боя)" in live, "«Новый уровень!» не выскакивает посреди боя")
ok("lootDealSuspend()" not in live, "делёж уступает место через менеджер, без отдельной приостановки")
ok("LY.show('scene'" in fx and "hold: true" in fx and "LY.typing()" in fx, "заставка — короткий слой, не перебивает ввод")
ok("FX.playing" in fx and "FX.playing()" in live, "ждущая заставка не держит окна бросков")
ok("LY.show('deal'" in deal and "data-layer" in deal and "LY.may('deal')" in deal, "делёж добычи — свой слой")
ok("layers:change" in tut and "tut-mini" in tut and "🎓 Шаг" in tut, "туториал сворачивается в значок и уступает важным окнам")
ok("docked" in unsaved and "float" in unsaved and "saveButton" in unsaved, "плашка «не сохранено» — у кнопки сохранения формы")

css = static("layers.css")
ok("classList.toggle('ly-nobrush'" in static("layers.js") and ".ly-dock.ly-nobrush > .sk-fab" in css,
   "«Действие» на телефоне: полосу хода развернули — кружок с кистью не ложится на поля")
ok(re.search(r"\.check-modal\s*\{\s*z-index:\s*960", css), "окно броска — выше заставок и материалов")
ok(".turn-banner { bottom: max(var(--ly-bottom), var(--ly-lift" in css and ".fb-conn { bottom: max(var(--ly-bottom), var(--ly-lift" in css,
   "«Ваш ход!» и «Нет связи» — над нижней панелью телефона и над панелью сохранения формы")
ok("bottom: calc(var(--ly-bar, 0px) + .3rem)" in css, "липкая панель сохранения формы — над нижней панелью телефона")
ok(".toasts > .ly-off" in css and ".ly-more" in css, "тосты: лишние спрятаны, «и ещё N»")
ok(".toasts.ly-hold > .toast { display: none; }" in css and "LY.holding()" in live and "'layers:toasts'" in live and "Layers.holdToasts()" in static("checks.js"),
   "уведомления от других ждут, пока открыто окно броска, и не пропадают за это время")

# подключён в <head> — раньше всех скриптов страниц (их defer-скрипты идут до скриптов base.html)
gm, pl = client("ly_gm", admin=True), client("ly_pl")
for who, c in (("Мастер", gm), ("игрок", pl)):
    html = c.get("/").get_data(as_text=True)
    head = html.split("</head>")[0]
    ok("layers.js" in head and "layers.css" in head, f"{who}: менеджер слоёв подключён в <head>")
    ok(head.index("layers.js") < (html.index("live.js") if "live.js" in html else len(html)), f"{who}: layers.js раньше live.js")
anon = A.app.test_client().get("/login").get_data(as_text=True)
ok("layers.js" in anon.split("</head>")[0], "и без входа — тосты интерфейса тоже идут одной колонкой")

print("ALL OK")
