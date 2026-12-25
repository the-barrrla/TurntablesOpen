"""Обновления: страница /updates, пункт меню и окно «Что нового» — только у тех, у кого сайт обновлялся."""
import json
import re
import tempfile

from common import *  # noqa: F401,F403
from turntables import updates as U

rel = U.load(os.path.join(os.path.dirname(U.__file__), "updates.json"))
nums = [r["n"] for r in rel]
ok(nums == sorted(nums, reverse=True) and len(set(nums)) == len(nums) and all(r["items"] for r in rel),
   "в списке версии по убыванию, без повторов, в каждой есть пункты")
ok(all(r["date"] for r in rel), "у каждой версии дата")


def state(d):
    with open(os.path.join(d, "updates_state.json"), encoding="utf-8") as f:
        return json.load(f)


# с какой версии обновились
d = tempfile.mkdtemp()
ok(U.remember(d, (10, 0), os.path.join(d, "нет.db")) == (10, 0), "свежая установка без людей в базе: окна нет")
ok(U.remember(d, (10, 0), os.path.join(d, "нет.db")) == (10, 0) and state(d) == {"version": "10", "from": "10"}, "повторный запуск ничего не меняет")
ok(U.remember(d, (11, 0), os.path.join(d, "нет.db")) == (10, 0) and state(d) == {"version": "11", "from": "10"}, "поставили 11 — обновились с 10")
ok(U.remember(d, (11, 0), os.path.join(d, "нет.db")) == (10, 0), "после перезапуска это помнится")
d = tempfile.mkdtemp()
with open(os.path.join(d, "updates_state.json"), "w") as f:
    f.write('{"fresh": true}')
ok(U.remember(d, (10, 0), A.DB_PATH) == (10, 0), "окно запуска отметило свежую установку: тестовые герои окна не вызывают")
d = tempfile.mkdtemp()
client("старожил")
ok(U.remember(d, (10, 0), A.DB_PATH) == U.PRE_WINDOW, "база от версии без окна: обновились с 9")

# номера с точкой: 16 < 16.1 < 16.9 < 16.10 < 17
d = tempfile.mkdtemp()
with open(os.path.join(d, "updates.json"), "w", encoding="utf-8") as f:
    json.dump([{"version": v, "date": "2026-12-22", "items": ["Пункт"]} for v in ("16.9", "17", "16", "16.10", "16.1")], f)
dotted = U.load(os.path.join(d, "updates.json"))
ok([r["version"] for r in dotted] == ["17", "16.10", "16.9", "16.1", "16"], "версии с точкой стоят по порядку")
with open(os.path.join(d, "VERSION"), "w") as f:
    f.write("16.1\n")
ok(U.installed_version(d, dotted) == (16, 1) and [r["version"] for r in dotted if r["n"] <= (16, 1)] == ["16.1", "16"],
   "стоит 16.1: видны 16.1 и всё, что раньше")
with open(os.path.join(d, "updates_state.json"), "w") as f:
    f.write('{"version": 15, "from": 14}')            # так файл записывали версии до 16
ok(U.remember(d, (16, 0), "нет.db") == (15, 0) and state(d) == {"version": "16", "from": "15"}, "прежний файл с числами читается: 15 → 16")
ok(U.remember(d, (16, 1), "нет.db") == (16, 0) and state(d) == {"version": "16.1", "from": "16"}, "16 → 16.1: окно «Что нового» будет")
ok(U.remember(d, (16, 1), "нет.db") == (16, 0) and U.remember(d, (17, 0), "нет.db") == (16, 1), "после перезапуска помнится, дальше — 17")
ok(U._num("2026.12.18.2") == () and U._num("бета") == () and U._text((16, 10)) == "16.10", "дата и слово — не номер")
ok(U.item({"text": "x", "media": [{"src": "16.1/a.webp"}, {"src": "16..1/a.webp"}]})["media"][0]["src"] == "16.1/a.webp"
   and len(U.item({"text": "x", "media": [{"src": "16.1/a.webp"}, {"src": "../a.webp"}, {"src": "16..1/a.webp"}]})["media"]) == 1,
   "картинки из папки 16.1 показываются, выход из папки — нет")
with A.app.test_request_context("/"):
    html = str(A.app.jinja_env.get_template("_updates.html").module.updates_dialog(dotted, "16.1"))
ok('data-upd-version="16.1"' in html and html.count(">у вас<") == 1 and html.index('data-upd-ver="16.1"') < html.index(">у вас<") < html.index('data-upd-ver="16"'),
   "«у вас» — только у 16.1, номер окна — с точкой")

# страница и меню
c = client("читатель")
page = c.get("/updates").get_data(as_text=True)
ok(c.get("/updates").status_code == 200 and "Обновления" in page and f"Версия {rel[-1]['version']}" in page,
   "страница открывается, на ней все версии")
ok(page.count('data-upd-ver="') == len([r for r in rel if r["n"] <= A.updates_mod.installed_version(A.BASE_DIR, rel)]),
   "каждая версия — своим разделом")
ok('href="/updates"' in c.get("/").get_data(as_text=True), "«Обновления» — в меню под именем")
ok(A.app.test_client().get("/updates").status_code == 302, "без входа — на страницу входа")
ok(f'data-upd-ver="{rel[1]["version"]}"' in c.get(f"/updates?v={rel[1]['version']}").get_data(as_text=True),
   "ссылка ?v= открывает нужную версию")

# пункт: короткая строка, по нажатию — что и где сделано
ok(U.item("Генераторы") == {"text": "Генераторы", "more": [], "about": "", "media": [], "soon": ""} and
   U.item({"text": "Исправление анимаций", "more": ["Меню «⋯»", ""]})["more"] == ["Меню «⋯»"],
   "пункт — строка или общий пункт с подробностями")
ok(U.item({"text": "Генераторы", "about": " Погода и книги — на «Генераторах» "})["about"] == "Погода и книги — на «Генераторах»"
   and U.item("Генераторы")["about"] == "", "у пункта может быть пояснение")
ok(U.item({"text": "Простой", "soon": "готовится"})["soon"] == "готовится", "недоделанный пункт помечен «готовится»")
ok([m["src"] for m in U.item({"text": "x", "media": [{"src": "14/a.webp"}, {"src": "../app.py"}, {"src": "14/b.webm"}, "y"]})["media"]]
   == ["14/a.webp", "14/b.webm"] and U.item({"text": "x", "media": [{"src": "14/b.webm"}]})["media"][0]["video"]
   and U.item({"text": "x", "media": [{"src": "14/c.mp4"}]})["media"][0]["video"]
   and not U.item({"text": "x", "media": [{"src": "14/a.webp"}]})["media"][0]["video"],
   "картинки — только из static/updates/, ролик узнаётся по расширению")
mm = [U.item({"text": "x", "media": [{"src": "15/a.webp", "phone": 1, "max": v}]})["media"][0] for v in ("640", "много", 99999)]
ok(mm[0]["phone"] is True and [m["max"] for m in mm] == [640, 0, 2000],
   "снимок телефона и наибольшая ширина картинки — числом в разумных пределах")
ok(str(U.rich("Раз [«Генераторы»](/campaign/~/generators) <b>\n\nДва [ref](/ref)", 7)) ==
   '<p>Раз <a href="/campaign/7/generators">«Генераторы»</a> &lt;b&gt;</p><p>Два <a href="/ref">ref</a></p>'
   and 'href="/"' in str(U.rich("[x](/campaign/~/prep)")) and "<a" not in str(U.rich("[x](javascript:alert(1))")),
   "пояснение: абзацы, ссылки только на страницы сайта, «~» — кампания человека")
ok(str(U.rich("**Жирно** <b>")) == "<p><strong>Жирно</strong> &lt;b&gt;</p>", "**слово** — жирным, теги экранированы")

# полный патчноут: разделы, картинки, ролики, «было / стало»
ok(U.page(None) is None and U.page({"sections": []}) is None and U.page({"sections": [{"id": "x"}]}) is None,
   "без разделов страницы нет")
pg = U.page({"title": "Что нового", "cover": ["15/c1.webp", "../app.py", "15/c2.webp", "15/c3.webp", "15/c4.webp"], "sections": [
    {"id": "fin", "tag": "Анимации", "title": "Финалы", "blocks": [
        {"text": "Абзац"}, {"list": ["раз", "", "два"]}, {"note": "Где искать"},
        {"media": {"src": "15/f.mp4", "poster": "15/f.webp", "max": 640}},
        {"row": [{"src": "15/p.mp4", "phone": True}, {"src": "../x"}]},
        {"compare": {"before": "15/a.webp", "after": "15/b.webp", "w": 704, "h": 801, "phone": True, "max": 560, "start": 60}},
        {"compare": {"before": "15/a.webp", "after": "../b.webp"}}, {"media": {"src": "../x.mp4"}}, "мусор"]},
    {"id": "плохой id", "title": "Простой", "soon": "Готовится", "blocks": []}]})
b = pg["sections"][0]["blocks"]
ok([x["type"] for x in b] == ["text", "list", "note", "media", "row", "compare"] and b[1]["items"] == ["раз", "два"]
   and len(b[4]["items"]) == 1 and b[5]["phone"] and b[5]["labels"] == ["Было", "Стало"] and b[3]["m"]["max"] == 640,
   "куски раздела: текст, список, плашка, ролик, ряд, слайдер; чужие пути отброшены")
ok([U._start({"start": v}) for v in (None, 60, 300, "середина")] == [50, 60, 95, 50], "черта слайдера сначала посередине или там, где сказано")
ok(pg["sections"][1]["id"] == "s2" and pg["sections"][1]["soon"] == "Готовится" and pg["clips"] == 2 and pg["compares"] == 1
   and pg["cover"] == ["15/c1.webp", "15/c2.webp"], "якорь раздела безопасный, ролики и сравнения посчитаны, обложка — до трёх картинок")

with A.app.test_request_context():
    mod = A.app.jinja_env.get_template("_updates.html").module
    html = str(mod.updates_view([{"version": "11", "n": 11, "date": "", "page": None, "items": [U.item("Генераторы"),
                     U.item({"text": "Исправление анимаций", "more": ["Меню «⋯» <плавное>"]}),
                     U.item({"text": "Простой", "soon": "готовится"}),
                     U.item({"text": "Погода", "about": "На «Генераторах» <за ширмой>",
                             "media": [{"src": "14/w.webp", "w": 800, "h": 450, "alt": "Погода"}, {"src": "14/o.webm", "poster": "14/o.webp"}]})]}], "11", "11"))
    ok('<li>Генераторы</li>' in html and '<details class="upd-about"><summary>Исправление анимаций</summary><div class="upd-full"><ul class="upd-points"><li>Меню «⋯» &lt;плавное&gt;</li></ul>' in html,
       "у общего пункта по нажатию — список, что и где сделано, текст экранирован")
    ok('<li>Простой <span class="upd-soon">готовится</span></li>' in html, "недоделанный пункт — с пометкой")
    ok('<details class="upd-about"><summary>Погода</summary><div class="upd-full"><p>На «Генераторах» &lt;за ширмой&gt;</p>' in html
       and 'src="/static/updates/14/w.webp" alt="Погода" width="800" height="450" loading="lazy"' in html
       and 'src="/static/updates/14/o.webm" poster="/static/updates/14/o.webp"' in html and 'preload="none"' in html,
       "пункт с пояснением раскрывается нажатием: пояснение экранировано, картинка с размерами, ролик с кадром-обложкой")
    ok("upd-cta" not in html and "upd-short" not in html, "версия без полного патчноута — просто список")
    html = str(mod.updates_view([{"version": "15", "n": 15, "date": "", "page": pg, "items": [U.item("Генераторы")]}], "15", "15"))
    ok('class="upd-cta" href="/updates/15"' in html and "2 раздела · 2 ролика · «было / стало»" in html
       and html.count('class="upd-cta-art"') == 1 and '<details class="upd-short"><summary>' in html
       and '<details class="upd-short" open' not in html, "у версии с патчноутом — большая кнопка на страницу, короткий список свёрнут")
    ok('style="max-width: 640px"' in str(mod.upd_media(b[3]["m"])) and 'class="upd-fig upd-phone"' in str(mod.upd_media(b[4]["items"][0])),
       "картинка не шире заданного, снимок телефона — узкий")
    ok('style="max-width: 800px"' in str(mod.upd_media({"src": "15/a.webp", "video": False, "w": 800, "h": 450, "alt": "", "caption": "", "poster": "", "phone": False, "max": 0})),
       "без заданной ширины картинка не крупнее себя самой: место под неё известно до загрузки")

# своя страница патчноута целиком: шаблон из templates/
own = U.page({"template": "updates_17.html", "chapters": 17, "clips": 6, "compares": True, "cover": ["17/a.webp"]})
ok(own["template"] == "updates_17.html" and own["chapters"] == 17 and own["clips"] == 6 and own["compares"] and U.page({"template": "../app.html"}) is None,
   "своя страница патчноута: только шаблон updates_<версия>.html")
full = c.get("/updates/17").get_data(as_text=True)
files = set(re.findall(r'(?:src|poster)="/static/(updates/17/[^"?]+)"', full))
ok("Версия 17" in full and 'id="multiclass"' in full and 'href="/updates?v=17"' in full and "Черновик" not in full, "патчноут 17 открывается, есть путь назад")
ok(len(files) > 180 and all(os.path.exists(os.path.join(A.BASE_DIR, "static", f)) for f in files), f"все снимки и ролики патчноута 17 на месте: {len(files)}")
ok("17 глав · 6 роликов · «было / стало»" in c.get("/updates?v=17").get_data(as_text=True), "кнопка патчноута 17 считает главы")
full = c.get("/updates/18").get_data(as_text=True)
files = set(re.findall(r'(?:src|poster)="/static/(updates/18/[^"?]+)"', full))
ok("Версия 18" in full and 'id="forge"' in full and 'href="/updates?v=18"' in full and "Черновик патчноута" not in full, "патчноут 18 открывается, есть путь назад")
ok(len(files) > 400 and all(os.path.exists(os.path.join(A.BASE_DIR, "static", f)) for f in files), f"все снимки и ролики патчноута 18 на месте: {len(files)}")
ok("28 глав · 9 роликов · «было / стало»" in c.get("/updates?v=18").get_data(as_text=True), "кнопка патчноута 18 считает главы")

# страница патчноута
with A.app.test_request_context():
    ctx = {}
    for f in A.app.template_context_processors[None]:
        ctx.update(f())
shown = ctx["updates_list"]
fake = {"version": "t1", "n": 0, "date": "", "items": [U.item("Генераторы")], "page": pg}
shown.append(fake)
try:
    r = c.get("/updates/t1")
    full = r.get_data(as_text=True)
    ok(r.status_code == 200 and "<h1>Что нового</h1>" in full and 'id="fin"' in full and 'href="#s2" class="updp-toc-soon"' in full
       and 'class="updp-cmp upd-phone" data-cmp style="max-width: 560px"' in full and 'class="updp-cmp-range" type="range"' in full and 'max="100" value="60"' in full and "--pos: 60%" in full
       and 'data-upd-clip' in full and "updp-tag-soon" in full and full.index('class="updp-cmp-labs"') < full.index('class="updp-cmp-box"'), "страница патчноута: разделы, оглавление, слайдер, ролики, «готовится»")
    ok(c.get("/updates/нет").status_code == 404 and A.app.test_client().get("/updates/t1").status_code == 302,
       "нет такой версии — 404, без входа — на страницу входа")
finally:
    shown.remove(fake)
base = open(os.path.join(A.BASE_DIR, "templates", "base.html"), encoding="utf-8").read()
ok("request.endpoint not in ('updates_page', 'updates_full')" in base, "окно «Что нового» не всплывает поверх страниц обновлений")
print("ALL OK")
