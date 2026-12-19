"""Обновления: страница /updates, пункт меню и окно «Что нового» — только у тех, у кого сайт обновлялся."""
import json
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
ok(U.remember(d, 10, os.path.join(d, "нет.db")) == 10, "свежая установка без людей в базе: окна нет")
ok(U.remember(d, 10, os.path.join(d, "нет.db")) == 10 and state(d) == {"version": 10, "from": 10}, "повторный запуск ничего не меняет")
ok(U.remember(d, 11, os.path.join(d, "нет.db")) == 10 and state(d) == {"version": 11, "from": 10}, "поставили 11 — обновились с 10")
ok(U.remember(d, 11, os.path.join(d, "нет.db")) == 10, "после перезапуска это помнится")
d = tempfile.mkdtemp()
with open(os.path.join(d, "updates_state.json"), "w") as f:
    f.write('{"fresh": true}')
ok(U.remember(d, 10, A.DB_PATH) == 10, "окно запуска отметило свежую установку: тестовые герои окна не вызывают")
d = tempfile.mkdtemp()
client("старожил")
ok(U.remember(d, 10, A.DB_PATH) == U.PRE_WINDOW, "база от версии без окна: обновились с 9")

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

# общий пункт: подробности — подсказкой при наведении
ok(U.item("Генераторы") == {"text": "Генераторы", "more": []} and
   U.item({"text": "Исправление анимаций", "more": ["Меню «⋯»", ""]}) == {"text": "Исправление анимаций", "more": ["Меню «⋯»"]},
   "пункт — строка или общий пункт с подробностями")
with A.app.test_request_context():
    view = A.app.jinja_env.get_template("_updates.html").module.updates_view
    html = str(view([{"version": "11", "n": 11, "date": "", "items": [U.item("Генераторы"),
                     U.item({"text": "Исправление анимаций", "more": ["Меню «⋯» <плавное>"]})]}], "11", 11))
ok('<li>Генераторы</li>' in html and 'class="upd-more" tabindex="0" data-tip-card>Исправление анимаций<span class="tip-card-src" hidden>' in html
   and "<li>Меню «⋯» &lt;плавное&gt;</li>" in html, "у общего пункта — подсказка со списком подробностей, текст экранирован")
print("ALL OK")
