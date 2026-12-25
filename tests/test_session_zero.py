"""Нулевая сессия: пролог вместо «Главы N», блок «Нулевая сессия»
в настройках кампании, «Пролог» в списках сессий."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import ritual_live as R
from turntables import session_zero as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]


def zero_of(campaign):
    return json.loads(q("SELECT zero FROM campaigns WHERE id = ?", (campaign,))[0]["zero"])


def fx(c, kind):
    return [e["data"] for e in c.get("/live").get_json()["fx"] if e["kind"] == kind]


# ---------- слова ----------
ok(Z.session_name(0) == "Пролог" and Z.session_name(3) == "Сессия 3" and Z.session_name("0", "acc", True) == "пролог"
   and Z.session_name(3, "acc", True) == "сессию 3" and Z.session_name(None) == "Сессия None", "нулевая сессия зовётся «Пролог», остальные — по номеру")
ok(Z.session_event(0, "started") == "Пролог начат" and Z.session_event(0, "finished") == "Пролог завершён"
   and Z.session_event(2, "resumed") == "Сессия 2 продолжена", "у пролога и слова в мужском роде: «начат», «завершён»")

# ---------- настройки ----------
ok(Z.settings(None) == Z.DEFAULTS and Z.settings({"zero": "не json"}) == Z.DEFAULTS and not Z.DEFAULTS["prologue"],
   "без настроек — умолчания: у прежних кампаний пролога нет")
ok(Z.clean({"prologue": 1, "room": "inn", "mystery": "да", "чужое": 1}) == dict(Z.DEFAULTS, prologue=True, mystery=True),
   "комната с фигурками людей не принимается, лишние поля отбрасываются")
ok(set(Z.hero_rooms()) == set(R.ROOMS) - set(Z.FIGURE_ROOMS) and "masks" in Z.hero_rooms() and set(Z.FIGURE_ROOMS) <= set(R.ROOMS),
   "комнаты создания героев — комнаты ритуала без фигурок людей, «Маски» среди них")
ok(all(os.path.isfile(os.path.join(ROOT, "animation-lab", "ritual-previews", f"room-{key}.webp")) for key in Z.hero_rooms()),
   "у каждой комнаты создания героев есть картинка для плитки выбора")
ok(Z.DEFAULTS["room"] == Z.DEFAULTS["vessel"] == Z.DEFAULTS["back"] == Z.RANDOM, "комната, место для записок и рубашка, пока не выбраны, — случайные")
ok(all(os.path.isfile(os.path.join(ROOT, "animation-lab", "ritual-previews", f"zero-{key}.webp")) for key in Z.VESSELS)
   and all(os.path.isfile(os.path.join(ROOT, "static", "backs", f"{key}.svg")) for key in list(Z.BACKS)[1:]),
   "у каждого места для записок и каждой рубашки есть картинка")
words, art = read("static/zero-words.js"), read("static/zero-vessels.js")
ok(all(f"{key}:" in words for key in Z.VESSELS) and all(f"V.{key} = " in art and f"S('zero-{key}'" in art for key in Z.VESSELS if key != "bowl"),
   "у каждого места для записок есть свои слова, а у нарисованных — сцена")
ok({Z.pick(Z.RANDOM, Z.VESSELS, "vessel", 1, at) for at in range(60)} == set(Z.VESSELS) and len({Z.pick(Z.RANDOM, Z.VESSELS, "vessel", 1, 5) for _ in range(9)}) == 1
   and Z.pick("well", Z.VESSELS, "vessel", 1, 5) == "well", "«Случайно» перебирает все места, но одно проведение держит одно место; выбранное не меняется")
ok(q("SELECT zero FROM campaigns WHERE id = ?", (cid,))[0]["zero"] == "{}" and Z.first_number(q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]) == 1,
   "прежняя кампания начинает с сессии 1")

# ---------- блок в настройках кампании ----------
page = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
block = page.split('id="zero-rules"', 1)[1].split("</section>", 1)[0]
ok(all(f'name="{n}"' in block for n in ("zero_form", "zero_prologue", "zero_class", "zero_race", "zero_heroes", "zero_room", "zero_vessel", "zero_back")) and 'href="#zero-rules"' in page,
   "в настройках кампании есть блок «Нулевая сессия» и ссылка на него в оглавлении")
ok('name="zero_prologue" value="1" >' in block.replace("checked", "").replace("  ", " ") and 'name="zero_prologue" value="1" checked' not in block,
   "у прежней кампании «Начать с пролога» выключено")
ok("в любой главе" in block and "вступил в бой, раскрывается сам" in block and "«Показать столу»" in block,
   "у «Загадки» написано: раскрыть можно в любой главе, а в бою герой раскрывается сам")
ok(block.count('name="zero_room"') == len(Z.hero_rooms()) + 1 and "room-masks.webp" in block and "room-inn.webp" not in block
   and block.count('value="random" checked') == 3 and 'value="masks" checked' not in block, "комнату выбирают плитками с картинкой, комнат с фигурками нет, по умолчанию — «Случайно»")
ok(block.count('name="zero_vessel"') == len(Z.VESSELS) + 1 and block.count('name="zero_back"') == len(Z.BACKS) + 1
   and all(f"zero-{key}.webp" in block for key in Z.VESSELS) and all(f"backs/{key}.svg" in block for key in list(Z.BACKS)[1:]),
   "место для записок и рубашку карточек выбирают такими же плитками")
ok("session-zero.css" in page, "стили блока подключены")
new = gm.get("/campaign/new").get_data(as_text=True).split('id="zero-rules"', 1)[1].split("</section>", 1)[0]
ok('name="zero_prologue" value="1" checked' in new, "у новой кампании «Начать с пролога» включено")


def save(campaign, **zero):
    c = q("SELECT * FROM campaigns WHERE id = ?", (campaign,))[0]
    return gm.post(f"/campaign/{campaign}/edit", data=dict(csrf_token=gm.t, name=c["name"], number=c["number"], status=c["status"],
                                                           summary=c["summary"] or "", zero_form="1", **zero))


save(cid, zero_prologue="1", zero_class="diff", zero_race="any", zero_heroes="mystery", zero_room="garden", zero_vessel="mimic", zero_back="eye")
ok(zero_of(cid) == {"prologue": True, "class_repeat": False, "race_repeat": True, "mystery": True, "room": "garden", "vessel": "mimic", "back": "eye"}, "блок сохраняется в кампанию")
block = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True).split('id="zero-rules"', 1)[1].split("</section>", 1)[0]
ok('name="zero_prologue" value="1" checked' in block and 'value="diff" checked' in block and 'value="mystery" checked' in block
   and all(f'value="{key}" checked' in block for key in ("garden", "mimic", "eye")), "и показывается таким, каким сохранён")
c = q("SELECT * FROM campaigns WHERE id = ?", (cid,))[0]
gm.post(f"/campaign/{cid}/edit", data=dict(csrf_token=gm.t, name=c["name"], number=c["number"], status=c["status"], summary=""))
ok(zero_of(cid)["room"] == "garden" and zero_of(cid)["prologue"], "форма без блока (старая вкладка) его не стирает")
save(cid, zero_prologue="1", zero_room="portraits", zero_vessel="ведро")
ok(zero_of(cid)["room"] == zero_of(cid)["vessel"] == zero_of(cid)["back"] == "random" and zero_of(cid)["class_repeat"] and not zero_of(cid)["mystery"], "чужая комната и чужое место для записок заменяются на «Случайно»")

# ---------- пролог — сессия 0 ----------
x("DELETE FROM sessions WHERE campaign_id = ?", (cid,))
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("▶ Начать пролог" in party and 'name="number" min="0" value="0"' in party, "кампания с прологом и без сессий начинает с нулевой: «Начать пролог»")
home = gm.get("/").get_data(as_text=True)
ok("Начать пролог" in home and "Начать сессию 0" not in home, "и на странице кампаний у Мастера — «Начать пролог»")
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="0", title="Дорога в Невервинтер", chapter_for="0"))
start = fx(pl, "session-start")
ok(len(start) == 1 and start[0]["number"] == 0 and start[0]["title"] == "Дорога в Невервинтер" and "chapter" not in start[0],
   "сцена начала получает номер 0 — по нему она напишет «Пролог»")
ok(q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))[0]["text"] == "▶ Пролог начат", "в журнале — «Пролог начат»")
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok('■ Завершить<span class="w-wide"> пролог</span>' in party and "Идёт пролог" in party and "Сессия 0" not in party, "идущая нулевая сессия везде зовётся прологом")
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="stop"))
end = fx(pl, "session-end")
ok(len(end) == 1 and end[0]["number"] == 0, "сцена конца тоже получает номер 0 — «Конец пролога»")
ok(any(r["text"] == "■ Пролог завершён" for r in q("SELECT text FROM log_entries WHERE campaign_id = ?", (cid,))), "в журнале — «Пролог завершён»")
party = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("▶ Начать сессию 1" in party and "Пролог (завершён)" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True),
   "после пролога идёт сессия 1, у игрока — «Пролог (завершён)»")
ok("Пролог" in gm.get(f"/campaign/{cid}/log").get_data(as_text=True), "в журнале кампании сессия 0 в списке — «Пролог»")

# ---------- сцены ----------
js = read("static/fx-moments.js")
ok("c.prologue ? 'Пролог'" in js and "'Конец пролога'" in js and "zero = raw === 0 || raw === '0'" in js,
   "сцены начала и конца сессии знают пролог: «Пролог» вместо «Главы N» и «Конец пролога»")
ok("'Конец пролога'" in read("static/fx.js") and "'Пролог'" in read("static/fx.js"), "прежние рамки начала и конца сессии — тоже")

print("ALL OK")
