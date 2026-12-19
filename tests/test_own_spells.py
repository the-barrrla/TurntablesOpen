"""Свои заклинания Мастера: окно создания с нуля и «на основе», числа сразу
проверены, общий список (справочник, spells.json конструктора, запреты кампании, враги и НПС), черновик только Мастеру,
«только выдать» — дар Мастера в листе героя (игрок его не подделает), архив и удаление."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2, герои Торин и Элара)
from turntables import dnd_data as D
from turntables import own_spells as OS
from turntables import spell_rules as R

gm = seed.gm
pl = client("pl")
elara = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
FORM = {"name": "Ледяной шар", "level": "3", "school": "Воплощение", "time": "1 действие", "range": "150 фт.",
        "duration": "Мгновенная", "v": "1", "s": "1", "desc": "Шар холода взрывается в точке. Существа в сфере делают спасбросок Ловкости.",
        "save": "dex", "half": "1", "dmg": "8к6", "dt": "cold", "up": "1к6", "shape": "sphere", "ft": "20",
        "access": "classes", "classes": ["wizard", "sorcerer"], "status": "ready"}


def post(url, c=gm, **form):
    return c.post(url, data=dict(form, csrf_token=c.t))


def text(r):
    return r.get_data(as_text=True)


def calc_spells(hid):
    with A.app.test_request_context():
        A.session["uid"] = 1
        return {sp["id"]: sp for sp in A.get_character(hid)["calc"]["spells"]}


# ---------------------------------------------------------------- пусто и доступ
ok(len(D.SPELLS) == 514 and not any(s["id"].startswith("own-") for s in D.SPELLS), "без своих — 514 справочных заклинаний")
ok(gm.get("/spells/my").status_code == 200 and "Своих заклинаний пока нет" in text(gm.get("/spells/my")), "Мастеру — пустой список")
ok(pl.get("/spells/my").status_code in (302, 403) and pl.get("/spells/my/new").status_code in (302, 403), "игроку окно создания закрыто")
ok("Мои заклинания" in text(gm.get("/")), "пункт «Мои заклинания» в меню Мастера")

# ---------------------------------------------------------------- проверки формы
r = post("/spells/my/new", **dict(FORM, dt=""))
ok(r.status_code == 400 and "У урона нужен вид" in text(r) and 'value="Ледяной шар"' in text(r), "урон без вида — ошибка, введённое остаётся")
r = post("/spells/my/new", **dict(FORM, name="Огненный шар"))
ok(r.status_code == 400 and "уже есть" in text(r), "имя справочного заклинания занято")
r = post("/spells/my/new", **dict(FORM, classes=[]))
ok(r.status_code == 400 and "Отметьте хотя бы один класс" in text(r), "«по классам» без классов — ошибка")
ok(not q("SELECT * FROM own_spells"), "с ошибками ничего не сохранилось")

# ---------------------------------------------------------------- создание с нуля
r = post("/spells/my/new", **FORM)
ok(r.status_code == 302 and r.headers["Location"].endswith("/spell/own-1"), "сохранено — переход на страницу заклинания")
sp = D.SPELLS_BY_ID["own-1"]
ok(len(D.SPELLS) == 515 and sp in D.SPELLS and sp["book_id"] == "own" and sp["classes"] == ["wizard", "sorcerer"]
   and sp["components"] == "В, С" and sp["summary"].startswith("Шар холода"), "готовое — в общем списке, книга «Свои заклинания»")
n = q("SELECT * FROM spell_numbers WHERE spell_id = 'own-1'")[0]
nums = json.loads(n["data"])
ok(n["checked"] == 1 and nums["dmg"] == "8к6" and nums["dt"] == "cold" and nums["save"] == "dex" and nums["half"] and nums["shape"] == "sphere",
   "числа записаны сразу проверенными")
with A.app.test_request_context():
    ok((A.spell_numbers_checked("own-1") or {}).get("dt") == "cold", "окно «Действие» подставит числа (проверенные)")
page = text(pl.get("/spell/own-1"))
ok("Ледяной шар" in page and "Сделать своё" not in page and "Изменить" not in page, "игрок видит страницу, без кнопок Мастера")
page = text(gm.get("/spell/own-1"))
ok("★ Своё заклинание" in page and "/spells/my/1/edit" in page and "Выдать герою" in page, "Мастеру — правка, архив, выдать")
ok(pl.get("/ref/spells/own-1").status_code == 200 and "Ледяной шар" in text(pl.get("/ref/spells")), "в справочнике у игрока")
ok("Свои заклинания" in text(gm.get("/ref/spells")), "в фильтре справочника — источник «Свои заклинания»")
js = pl.get("/static/spells.json")
ok(js.status_code == 200 and any(s["id"] == "own-1" for s in js.get_json()["spells"]) and len(js.get_json()["spells"]) == 515
   and "no-cache" in js.headers.get("Cache-Control", ""), "spells.json конструктора героя — вместе со своими")
js.close()
ok("own=" in text(gm.get(f"/character/{elara}/edit")), "адрес spells.json меняется вместе со своими заклинаниями")
with A.app.test_request_context():
    A.session["uid"] = 1
    ok(any(s["id"] == "own-1" for s in A.spell_npc_list()), "враги и НПС накладывают своё из окна «Действие»")
gl = text(gm.get("/spells/my"))
ok("★ Ледяной шар" in gl and "8к6" in gl and "Волшебник" in gl, "в списке Мастера — имя, числа, классы")

# ---------------------------------------------------------------- запреты кампании
ok(R.book_counts()["own"] == (1, 0) and R.banned_ids({"own"}, set()) == {"own-1"}, "кампания может выключить книгу своих")
ok('value="own"' in text(gm.get(f"/campaign/{seed.cid}/edit")), "книга «Свои заклинания» в настройках кампании")

# ---------------------------------------------------------------- «на основе» справочного
page = text(gm.get("/spells/my/new?from=fireball"))
ok('value="Огненный шар (своё)"' in page and 'value="8к6"' in page and 'value="fireball"' in page and "Копия заклинания «Огненный шар»" in page,
   "«на основе»: карточка и числа справочного, оригинал не тронут")
ok("Сделать своё на основе" in text(gm.get("/spell/fireball")) and "Сделать своё на основе" not in text(pl.get("/spell/fireball")),
   "кнопка «Сделать своё на основе» — только Мастеру")
r = post("/spells/my/new", **dict(FORM, name="Огненный шар (своё)", dt="fire", base="fireball", level="3"))
ok(r.status_code == 302 and D.SPELLS_BY_ID["own-2"]["base"] == "fireball", "копия сохранена со ссылкой на основу")

# ---------------------------------------------------------------- черновик
r = post("/spells/my/new", **dict(FORM, name="Тайный замысел", status="draft", dmg="", dt="", save="", half=""))
ok(r.status_code == 302 and "own-3" in D.SPELLS_BY_ID and D.SPELLS_BY_ID["own-3"] not in D.SPELLS, "черновик не в общем списке")
ok(pl.get("/spell/own-3").status_code == 404 and pl.get("/ref/spells/own-3").status_code == 404 and gm.get("/spell/own-3").status_code == 200,
   "черновик видит только Мастер")
js = pl.get("/static/spells.json")
ok(all(s["id"] != "own-3" for s in js.get_json()["spells"]), "черновика нет в списке конструктора")
js.close()
post("/spells/my/3/status", to="ready")
ok(D.SPELLS_BY_ID["own-3"] in D.SPELLS and pl.get("/spell/own-3").status_code == 200, "«Готово» — видят игроки")

# ---------------------------------------------------------------- правка
r = post("/spells/my/1/edit", **dict(FORM, dmg="9к6"))
ok(r.status_code == 302 and json.loads(q("SELECT data FROM spell_numbers WHERE spell_id = 'own-1'")[0]["data"])["dmg"] == "9к6",
   "правка меняет и числа")
ok(post("/spells/my/2/edit", **dict(FORM, name="Ледяной шар")).status_code == 400, "имя другого своего заклинания занято")

# ---------------------------------------------------------------- только выдать: дар Мастера
r = post("/spells/my/new", **dict(FORM, name="Слово Изгнания", level="0", access="gift", classes=[], dmg="1к10", dt="radiant",
                                     cantrip="1", up=""))
ok(r.status_code == 302 and D.SPELLS_BY_ID["own-4"]["classes"] == [] and D.SPELLS_BY_ID["own-4"]["access"] == "gift",
   "«Только выдать»: в списках классов нет")
page = text(gm.get("/spell/own-4"))
ok("Элара" in page and "Торин" in page, "на странице — герои кампании, кому выдать")
r = post("/spells/my/4/gift", hero=str(torin), act="give")
ok(r.status_code == 302 and json.loads(q("SELECT data FROM characters WHERE id = ?", (torin,))[0]["data"])["gift_spells"] == ["own-4"],
   "выдано — в листе героя")
sp = calc_spells(torin).get("own-4")
ok(sp and sp["tag"] == "дар Мастера" and sp["mode"] == "granted" and sp["castable"] and sp["ways"], "в листе — с пометкой «дар Мастера», можно наложить")
ok(q("SELECT note FROM character_revisions WHERE character_id = ? ORDER BY id DESC LIMIT 1", (torin,))[0]["note"].startswith("выдано"),
   "выдача записана в истории героя")
# игрок не подделает дары, сохраняя лист: остаются прежние
with A.app.test_request_context(f"/character/{torin}/edit", method="POST"):
    A.session["uid"] = seed.uid["pl"]
    ok(A.clean_character_data({"class": "fighter", "gift_spells": ["own-1", "own-4"]}).get("gift_spells") == ["own-4"],
       "игрок, сохраняя лист, даров не добавит")
    ok(A.clean_character_data({"class": "fighter"}).get("gift_spells") == ["own-4"], "и не потеряет")
with A.app.test_request_context():
    ok(A.clean_character_data({"gift_spells": ["own-1", "fireball", "own-99"]}).get("gift_spells") == ["own-1"],
       "в дарах — только существующие свои заклинания")

# ---------------------------------------------------------------- архив и удаление
x("UPDATE characters SET data = json_set(data, '$.spell_ids', json('[\"own-1\"]')) WHERE id = ?", (elara,))
A._PROBLEM_CACHE.clear()
r = post("/spells/my/1/delete")
ok(r.status_code == 302 and "own-1" in D.SPELLS_BY_ID, "удалить нельзя, пока заклинание есть у героя")
ok("Элара" in text(gm.get("/spell/own-1")), "Мастер видит, у кого оно есть")
post("/spells/my/1/status", to="archived")
ok("own-1" in D.SPELLS_BY_ID and D.SPELLS_BY_ID["own-1"] not in D.SPELLS and "own-1" in calc_spells(elara),
   "в архиве: у Элары осталось, новым не предлагается")
with A.app.test_request_context():
    A.session["uid"] = 1
    ok(all(s["id"] != "own-1" for s in A.spell_npc_list()), "архивного нет у врагов")
post("/spells/my/1/status", to="ready")
ok(D.SPELLS_BY_ID["own-1"] in D.SPELLS, "из архива вернулось")
r = post("/spells/my/2/delete")
ok(r.status_code == 302 and "own-2" not in D.SPELLS_BY_ID and not q("SELECT 1 FROM spell_numbers WHERE spell_id = 'own-2'"),
   "неиспользуемое удаляется вместе с числами")

# ---------------------------------------------------------------- вид: фигура и цвет ролика (этап 2)
page = text(gm.get("/spells/my/1/edit"))
ok('name="look_m"' in page and "Взрыв — как «Огненный шар»" in page and "▶ Показать" in page, "в окне — фигура, свой цвет и «Показать»")
r = post("/spells/my/1/edit", **dict(FORM, look_m="explosion", look_own="1", look_color="#33AAFF"))
ok(r.status_code == 302 and D.SPELLS_BY_ID["own-1"]["look"] == {"m": "explosion", "color": "#33aaff"}, "фигура и цвет сохранены")
post("/spells/my/3/edit", **dict(FORM, name="Тайный замысел", status="ready", look_m="comet", look_color="#ff0000"))
ok(D.SPELLS_BY_ID["own-3"]["look"] == {"m": "comet", "color": ""}, "без галочки «свой цвет» — цвет вида урона")
post("/spells/my/4/edit", **dict(FORM, name="Слово Изгнания", level="0", access="gift", classes=[], dmg="1к10", dt="radiant", look_m="нет-такой"))
ok(D.SPELLS_BY_ID["own-4"]["look"] == {}, "неизвестная фигура не сохраняется")
r = pl.get("/static/own-spells-fx.js")
js = text(r)
ok(r.status_code == 200 and "javascript" in r.headers["Content-Type"] and '"id": "own-1", "m": "explosion", "t": "cold", "color": "#33aaff"' in js
   and '"id": "own-3", "m": "comet"' in js and "own-4" not in js, "ролики своих заклинаний отдаются странице (с видом урона из чисел)")
r.close()
home = text(pl.get("/"))
ok(home.index("fx-spells.js") < home.index("own-spells-fx.js"), "скрипт роликов — после fx-spells.js")

# ---------------------------------------------------------------- после перезапуска (свежий процесс читает таблицу)
OS._state["fp"] = None
D.SPELLS, D.SPELLS_BY_ID = list(OS.BASE), {k: v for k, v in D.SPELLS_BY_ID.items() if not k.startswith("own-")}
gm.get("/")
ok({"own-1", "own-3", "own-4"} <= set(D.SPELLS_BY_ID) and len(D.SPELLS) == 517 and D.SPELLS_BY_ID["own-1"]["look"]["m"] == "explosion",
   "общий список собирается из базы заново")
print("ALL OK")
