"""Нулевая сессия, записки: два круга — классы и расы, анонимность,
решения Мастера (принять, вернуть, перебросить, жребий, принять всё равно), замок класса и расы в конструкторе героя,
занятое для опоздавших, страница игрока вместо «Кампаний»."""
import json
import os

from common import *
import seed  # noqa: F401
from turntables import zero_flow as Z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("DELETE FROM characters WHERE campaign_id = ?", (cid,))
x("DELETE FROM campaign_members WHERE campaign_id = ?", (cid,))
NAMES = ("Ярослава", "Доброгнев", "Светозар", "Милорада")        # имена, которых нет ни в одном слове сайта
P = {n: client(n) for n in NAMES}
UID = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
for n in NAMES:
    x("INSERT INTO campaign_members VALUES (?, ?)", (cid, UID[n]))
outsider = client("Чужак")
URL = f"/campaign/{cid}/zero"


def rules(**kw):
    x("UPDATE campaigns SET zero = ? WHERE id = ?", (json.dumps(dict({"prologue": True, "class_repeat": False, "race_repeat": False,
                                                                      "mystery": False, "room": "masks"}, **kw)), cid))


def act(action, code=200, **data):
    r = gm.post(URL + "/gm", data=dict(csrf_token=gm.t, action=action, **data))
    ok(r.status_code == code, f"Мастер: {action} → {code}" + (f" ({r.get_json().get('error')})" if code != 200 else ""))
    return r.get_json()


def throw(name, value="", sub="", code=200, **data):
    c = P[name] if name in P else name
    r = c.post(URL + "/slip", data=dict(csrf_token=c.t, value=value, sub=sub, **data))
    if r.status_code != code:
        raise AssertionError(f"записка {name} {value} {sub}: {r.status_code} вместо {code}: {r.get_data(as_text=True)[:200]}")
    return r.get_json()


def state(who):
    return (P[who] if who in P else who).get(URL + "/state").get_json()


def fold_all():
    """Все, у кого выбор остался, складывают свою записку: новые ложатся на стол, только когда сложили все."""
    for n in NAMES[:3]:
        if (state(n).get("me") or {}).get("fold"):
            throw(n, action="fold")


def event():
    return json.loads(q("SELECT data FROM zero_run WHERE cid = ?", (cid,))[0]["data"])["event"]


def text(resp):
    """Ответ сайта текстом: русские слова в JSON закодированы \\uXXXX — раскодируем, иначе поиск имён ничего не найдёт."""
    raw = resp.get_data(as_text=True)
    return json.dumps(json.loads(raw), ensure_ascii=False) if resp.mimetype == "application/json" else raw


def hero(c, name, **data):
    return c.post("/character/new", data={"csrf_token": c.t, "name": name, "campaign_id": cid,
                                          "data": json.dumps(dict({"level": 1}, **data))})


rules()

# ---------- слова и раскладка ----------
ok(Z.label("class", "fighter") == "Воин" and Z.label("race", "elf", "wood") == "Эльф (лесной)" and Z.label("race", "tiefling") == "Тифлинг"
   and Z.label("race", "elf", "drow") == "Эльф (тёмный, дроу)" and Z.label("race", "aasimar", "protector") == "Аасимар (защитник)"
   and Z.label("race", "genasi", "fire") == "Дженази (огня)" and Z.label("race", "human", "variant") == "Человек (вариант)"
   and Z.label("race", "dragonborn", "red") == "Драконорождённый (красный)", "раса на записке — с подрасой в скобках: «Эльф (лесной)»")
ok([Z.rows_for(n) for n in range(2, 9)] == [[2], [2, 1], [2, 2], [3, 2], [3, 3], [2, 3, 2], [3, 3, 2]] and sum(Z.rows_for(11)) == 11,
   "записки ложатся плитками: 3 → 2+1, 5 → 3+2, 7 → 2+3+2, 8 → 3+3+2")
ok(Z.valid("class", "fighter", "") and not Z.valid("class", "fighter", "wood") and not Z.valid("class", "elf", "")
   and Z.valid("race", "elf", "wood") and not Z.valid("race", "elf", "") and Z.valid("race", "tiefling", "") and Z.valid("race", "elf", "pale")
   and Z.valid("race", "goliath", "") and not Z.valid("race", "goliath", "desert"),
   "у расы с подрасами записка без подрасы не принимается, закрытые подрасы — тоже")

# ---------- пока нулевая сессия не начата ----------
ok(P["Ярослава"].get(URL).status_code == 302 and P["Ярослава"].get("/").status_code == 200 and state("Ярослава")["phase"] == "done",
   "нулевая сессия не начата: игрок на обычном сайте")
ok(throw("Ярослава", "fighter", code=409)["error"] and act("shuffle", 409)["error"], "записки не принимаются, перемешивать нечего")
ok(outsider.get(URL).status_code == 403 and outsider.get(URL + "/state").status_code == 403, "не участник кампании страницу не видит")

# ---------- пролог открывает записки ----------
x("DELETE FROM sessions WHERE campaign_id = ?", (cid,))
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="0"))
ok(q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "class", "Мастер начал пролог — записки открыты")
r = P["Ярослава"].get("/")
ok(r.status_code == 302 and r.headers["Location"].endswith(URL) and P["Ярослава"].get("/?site=1").status_code == 200,
   "игрок с главной попадает на страницу нулевой сессии; «Весь сайт» открывает остальное")
page = P["Ярослава"].get(URL).get_data(as_text=True)
ok("zero-player.js" in page and 'class="zero-page"' in page and "Кампания" in page and "Доброгнев" not in page, "страница игрока: чистая, без других игроков")
ok(P["Ярослава"].get(f"/character/new?campaign={cid}").status_code == 302, "пока идут записки, конструктор героя участнику закрыт")
ok(hero(P["Ярослава"], "Рано", **{"class": "fighter", "race": "tiefling"}).status_code == 400, "и сохранить героя в обход записок нельзя")

# ---------- сбор записок: тайна до перемешивания ----------
s = state("Ярослава")
ok(s["phase"] == "class" and s["plays"] and s["turn"] and s["me"]["state"] == "none" and s["me"]["need"] and (s["thrown"], s["total"]) == (0, 4),
   "игрок видит: записка не написана, в чаше 0 из 4")
ok(throw("Ярослава", "elf", code=400)["error"] and throw(gm, "fighter", code=403) is None and throw(outsider, "fighter", code=403) is None,
   "в круге классов раса не годится; Мастер и посторонний записок не бросают")
s = throw("Ярослава", "fighter")
ok(s["me"]["state"] == "thrown" and s["me"]["label"] == "Воин" and not s["me"]["need"] and s["thrown"] == 1, "записка в чаше")
ok(throw("Ярослава", "wizard", code=409)["error"], "вторую записку не бросить, пока первая в чаше")
ok(throw("Ярослава", code=200, action="take")["me"]["state"] == "draft" and state("Ярослава")["thrown"] == 0, "до перемешивания записку можно достать")
throw("Ярослава", "fighter"); throw("Доброгнев", "fighter"); throw("Светозар", "wizard")
throw("Милорада", "rogue"); throw("Милорада", action="take")           # передумала и не успела: опоздавшая
g = gm.get(URL + "/state")
ok(g.get_json()["thrown"] == 3 and g.get_json()["total"] == 4 and "slips" not in g.get_json() and not any(w in text(g) for w in ("Воин", "fighter", "wizard")),
   "Мастеру до перемешивания видно только «3 из 4» — ни слова с записок")
other = P["Светозар"].get(URL + "/state")
ok("fighter" not in text(other) and "Воин" not in text(other) and not any(n in text(other) for n in NAMES), "игрок чужих записок и имён не видит")

# ---------- перемешивание и раскрытие ----------
g = act("shuffle")
ok(g["phase"] == "class_open" and sorted(s["pos"] for s in g["slips"]) == [0, 1, 2] and g["rows"] == [2, 1] and g["reveal"] > 0, "чашу перемешали: три записки плитками 2+1")
ok(all(set(s) == {"pos", "state", "value", "label", "clash"} for s in g["slips"]) and "uid" not in text(gm.get(URL + "/state"))
   and not any(n in text(gm.get(URL + "/state")) for n in NAMES), "у записки на столе нет автора: только место и слово")
gm_page = gm.get(URL).get_data(as_text=True)
ok(not any(n in gm_page for n in NAMES), "и на странице Мастера имён нет")
ok(act("accept", 409, pos=0)["error"] == "Записки ещё раскрываются на экране.", "пока экран раскрывает записки, Мастер их не трогает")
Z.SHUFFLE_MS = Z.REVEAL_STEP_MS = Z.LOT_MS = 0
ok(state("Милорада")["plays"] is False and state("Милорада")["hero"]["state"] == "new" and throw("Милорада", "rogue", code=409)["error"],
   "кто не бросил записку до перемешивания, героя создаёт обычным путём")
rules(class_repeat=True)
g = gm.get(URL + "/state").get_json()
ok(g["forbid"] and [x_["label"] for x_ in g["groups"]] == ["Воин"] and sum(s["clash"] for s in g["slips"]) == 2,
   "правило круга замерло при перемешивании: совпавшие «Воин» отмечены, хотя настройку после этого сменили")
rules()

# ---------- совпадение решает Мастер ----------
clash = [s["pos"] for s in g["slips"] if s["clash"]]
free = next(s["pos"] for s in g["slips"] if not s["clash"])
ok("совпала" in act("accept", 409, pos=clash[0])["error"], "совпавшую записку по одной не принять")
g = act("accept_all")
ok([s["state"] for s in g["slips"] if s["pos"] == free] == ["accepted"] and all(s["state"] == "thrown" for s in g["slips"] if s["clash"]),
   "«Принять все» принимает только несовпавшие")
ok(state("Светозар")["me"]["state"] == "accepted" and state("Светозар")["sealed"]["class"]["label"] == "Волшебник", "автор видит: его записка принята")
both = {n: state(n)["me"] for n in ("Ярослава", "Доброгнев")}
ok(all(m["state"] == "thrown" and m["value"] == "fighter" and "fighter" not in m["blocked"] and not m["need"] for m in both.values()),
   "совпавшим своя записка не показана «занятой»: по экрану не видно, что совпал именно ты")

g = act("lot", value="fighter")
ok(sorted(s["state"] for s in g["slips"]) == ["accepted", "accepted", "empty"] and g["waiting"] == 1 and not g["groups"] and not g["can_next"],
   "жребий: одна записка получила печать, другая сгорела — её место пустует")
ok(all(set(s) == {"pos", "state", "value", "label", "clash"} for s in g["slips"]) and [s for s in g["slips"] if s["state"] == "empty"][0]["label"] == "",
   "пустое место не говорит, что на нём было")
me = {n: state(n)["me"] for n in ("Ярослава", "Доброгнев")}
win, lost = sorted(me, key=lambda n: me[n]["state"] != "accepted")
ok(me[win]["state"] == "accepted" and me[lost]["state"] == "burnt" and me[lost]["need"] and not me[win]["need"]
   and me[lost]["blocked"] == {"fighter": "занято", "wizard": "занято"}, "проигравший жребий выбирает заново, занятое для него серое")
ok(throw(lost, "fighter", code=409)["error"] and throw(lost, "wizard", code=409)["error"] and throw(win, "paladin", code=409)["error"],
   "занятое не выбрать; у кого записка на столе — тот не переписывает")
F = {n: state(n) for n in NAMES[:3]}
ok(all(F[n]["fold"] == {"done": 0, "total": 3} and not F[n]["me"]["folded"] for n in F) and F[win]["me"]["fold"] and F["Светозар"]["me"]["fold"]
   and not F[lost]["me"]["fold"] and F[lost]["me"]["need"], "место пустует — складывают все: у кого выбор остался, своя же записка одним нажатием")
ok(throw(lost, code=409, action="fold")["error"] == "Сначала выберите новую записку." and act("land", 409)["error"] == "Новых записок пока нет: их ещё выбирают.",
   "сгоревшую не сложить — сначала новая; выкладывать Мастеру пока нечего")
ok(gm.get(URL + "/state").get_json()["fold"] == {"done": 0, "total": 3, "ready": 0}, "Мастер видит только счёт: сколько сложили")
s = throw(lost, "paladin")
g = gm.get(URL + "/state").get_json()
ok(s["me"]["state"] == "folded" and s["me"]["folded"] and not s["me"]["fold"] and s["fold"]["done"] == 1 and g["fold"]["ready"] == 1
   and sorted(x_["state"] for x_ in g["slips"]) == ["accepted", "accepted", "empty"] and event()["type"] == "lot",
   "новая записка сложена, но на стол не легла: ждёт остальных")
ok("Плут" not in text(gm.get(URL + "/state")) and "Паладин" not in text(gm.get(URL + "/state")) and "paladin" not in text(gm.get(URL + "/state")),
   "что на сложенной записке, не видно и Мастеру")
ok(throw(lost, "cleric", code=409)["error"] and not state("Светозар")["me"]["blocked"].get("paladin"), "сложенную не переписать; и занятой она ни для кого не стала")
throw(win, action="fold")
ok(throw(win, code=409, action="fold")["error"] == "Ваша записка уже сложена." and state(win)["me"]["folded"] and state(win)["fold"]["done"] == 2,
   "своя же записка сложена одним нажатием, второй раз — нельзя")
throw("Светозар", action="fold")
g = gm.get(URL + "/state").get_json()
ok(sorted(x_["state"] for x_ in g["slips"]) == ["accepted", "accepted", "thrown"] and len({x_["pos"] for x_ in g["slips"]}) == 3
   and "fold" not in g and "fold" not in state(win) and event()["type"] == "land" and len(event()["pos"]) == 1 and state(lost)["me"]["state"] == "thrown",
   "сложили все — новая записка легла на пустое место")
ok(throw(win, code=409, action="fold")["error"] == "Складывать сейчас нечего." and act("land", 409)["error"] == "Складывать сейчас нечего.",
   "стол полон — складывать нечего")

# ---------- вернуть записку ----------
pos = next(x_["pos"] for x_ in g["slips"] if x_["value"] == "paladin")
g = act("return", pos=pos)
s = state(lost)
ok(g["waiting"] == 1 and s["me"]["state"] == "returned" and s["me"]["need"] and s["me"]["blocked"].get("paladin") == "вернул Мастер"
   and throw(lost, "paladin", code=409)["error"], "Мастер вернул записку: автор выбирает другое, возвращённое ему закрыто")
throw(lost, "cleric")
ok(act("next", 409)["error"] == "Сначала примите все записки.", "дальше — только когда приняты все")
g = act("land")
ok("fold" not in g and sorted(x_["state"] for x_ in g["slips"]) == ["accepted", "accepted", "thrown"] and event()["type"] == "land",
   "Мастер не стал ждать отошедших: «Выложить» кладёт сложенную записку сразу")
g = act("accept_all")
ok(g["can_next"] and all(x_["state"] == "accepted" for x_ in g["slips"]), "все записки с печатью")

# ---------- перебросить: весь круг заново ----------
act("return", pos=next(x_["pos"] for x_ in g["slips"] if x_["value"] != "wizard"))
author = next(n for n in NAMES[:3] if state(n)["me"]["state"] == "returned")
throw(author, next(v for v in ("bard", "druid", "monk") if v not in state(author)["me"]["blocked"]))
other = next(n for n in NAMES[:3] if n != author and state(n)["me"]["value"] != "wizard")
throw(other, action="fold")
ok(state(other)["fold"]["done"] == 2, "автор новой записки и ещё один игрок сложили")
act("return", pos=q("SELECT pos FROM zero_slip WHERE cid = ? AND kind = 'class' AND uid = ?", (cid, UID[other]))[0]["pos"])
ok(state(author)["me"]["fold"] and state(author)["me"]["state"] == "folded" and state(other)["me"]["state"] == "returned" and state(author)["fold"]["done"] == 0,
   "Мастер вернул ещё одну — складывают снова все, и автор уже сложенной записки тоже")
throw(other, next(v for v in ("bard", "druid", "monk") if v not in state(other)["me"]["blocked"] and v != state(author)["me"]["value"]))
fold_all()
ok(sorted(x_["state"] for x_ in gm.get(URL + "/state").get_json()["slips"]) == ["accepted", "thrown", "thrown"] and len(event()["pos"]) == 2,
   "сложили все — обе новые записки легли разом")
x("UPDATE zero_slip SET value = 'wizard' WHERE cid = ? AND kind = 'class' AND state = 'thrown'", (cid,))      # подстроенное совпадение
g = gm.get(URL + "/state").get_json()
ok([x_["label"] for x_ in g["groups"]] == ["Волшебник"], "совпали принятая и новая записка")
g = act("reroll")
states = [state(n) for n in NAMES[:3]]
ok(g["phase"] == "class" and g["round"] == 2 and g["thrown"] == 0 and "slips" not in g and all(s["me"]["state"] == "draft" and s["me"]["need"]
   and s["me"]["value"] and not s["me"]["blocked"] and s["round"] == 2 for s in states), "перебросить — выбирают заново все; прежний выбор подставлен, запретов нет")
for n, v in zip(NAMES[:3], ("fighter", "wizard", "cleric")):
    throw(n, v)
act("shuffle"); act("accept_all")
g = act("next")
ok(g["phase"] == "race" and g["strip"] == ["Воин", "Волшебник", "Жрец"] and g["total"] == 3, "классы приняты — круг рас; принятые классы названы без авторов, по алфавиту")

# ---------- круг рас: совпадение по основной расе, «принять всё равно» ----------
ok(state("Милорада")["plays"] is False and throw("Милорада", "tiefling", code=409)["error"], "опоздавшая в круге рас не участвует")
ok(throw("Ярослава", "elf", code=400)["error"], "эльф без разновидности — не записка")
throw("Ярослава", "elf", "wood"); throw("Доброгнев", "elf", "high"); throw("Светозар", "tiefling")
g = act("shuffle")
ok(sorted(s["label"] for s in g["slips"]) == ["Тифлинг", "Эльф (высший)", "Эльф (лесной)"] and [x_["label"] for x_ in g["groups"]] == ["Эльф"]
   and sum(s["clash"] for s in g["slips"]) == 2, "лесной и высший эльф совпали: считается основная раса")
g = act("force", value="elf")
ok(not g["groups"] and sum(s["state"] == "accepted" for s in g["slips"]) == 2, "«Принять всё равно» принимает совпавших вопреки правилу")
act("accept_all")
g = act("next")
ok(g["phase"] == "room" and [h["player"] for h in g["heroes"]] == sorted(NAMES[:3]) and all(h["state"] == "new" and not h["url"] for h in g["heroes"]),
   "записки разобраны — игроки создают героев")
ok(act("accept_all", 409)["error"] == "Записки уже разобраны.", "решать по запискам больше нечего")

# ---------- конструктор: класс и раса вписаны, менять может только Мастер ----------
s = state("Ярослава")
ok(s["sealed"] == {"class": {"value": "fighter", "sub": "", "label": "Воин"}, "race": {"value": "elf", "sub": "wood", "label": "Эльф (лесной)"}}
   and s["hero"]["state"] == "new" and s["hero"]["url"].endswith(f"/character/new?campaign={cid}"), "на странице игрока — обе записки с печатью и плюс «Создать героя»")
page = P["Ярослава"].get(f"/character/new?campaign={cid}").get_data(as_text=True)
zero = json.loads(page.split("const ZERO = ", 1)[1].split(";\n", 1)[0])
ok(zero == {str(cid): {"lock": {"class": "fighter", "race": "elf", "subrace": "wood"}, "stage": f"/campaign/{cid}/zero/stage",
                       "taken": {"class": ["cleric", "wizard"], "race": ["elf", "tiefling"]}}},
   "конструктор получает замок записок и адрес, куда сообщать этап пути (комната на телевизоре, tests/test_zero_room.py)")
ok("zero-race-note" in page and "zeroLock().race ? D.races.filter" in page and "zeroLock().class ? D.classes.filter" in page,
   "в конструкторе остаются только вписанные раса и класс")
ok(hero(P["Ярослава"], "Обход", **{"class": "wizard", "race": "elf", "subrace": "wood"}).status_code == 400
   and hero(P["Ярослава"], "Обход", **{"class": "fighter", "race": "elf", "subrace": "high"}).status_code == 400
   and not q("SELECT 1 FROM characters WHERE name = 'Обход'"), "сохранить героя с другим классом или расой игрок не может")
r = hero(P["Ярослава"], "Лиара", **{"class": "fighter", "race": "elf", "subrace": "wood"})
hid = q("SELECT id FROM characters WHERE name = 'Лиара'")[0]["id"]
ok(r.status_code == 302 and state("Ярослава")["hero"]["state"] == "draft", "с вписанными — герой создан, он черновик")
real, A.problems_of = A.problems_of, lambda ch: []          # чек готовности здесь не предмет проверки
r = P["Ярослава"].post(f"/character/{hid}/approval", data=dict(csrf_token=P["Ярослава"].t, action="submit"))
A.problems_of = real
ok(r.headers["Location"].endswith(URL), "отправил героя Мастеру — вернулся на страницу нулевой сессии")
ok(state("Ярослава")["hero"]["state"] == "pending" and [h["state"] for h in gm.get(URL + "/state").get_json()["heroes"] if h["player"] == "Ярослава"] == ["pending"],
   "герой ждёт Мастера — это видно и игроку, и Мастеру")
data = json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])
r = gm.post(f"/character/{hid}/edit", data={"csrf_token": gm.t, "name": "Лиара", "campaign_id": cid, "owner_id": UID["Ярослава"],
                                            "data": json.dumps(dict(data, **{"class": "ranger", "subclass": ""}))})
ok(r.status_code == 302 and state("Ярослава")["sealed"]["class"]["label"] == "Следопыт"
   and A.app.test_request_context() and q("SELECT value FROM zero_slip WHERE cid = ? AND kind = 'class' AND uid = ?", (cid, UID["Ярослава"]))[0]["value"] == "ranger",
   "Мастер сменил класс в листе — записка пошла за листом, замок игрока теперь на новом классе")

# ---------- опоздавшая: занятое серое ----------
page = P["Милорада"].get(f"/character/new?campaign={cid}").get_data(as_text=True)
zero = json.loads(page.split("const ZERO = ", 1)[1].split(";\n", 1)[0])
ok(zero == {str(cid): {"taken": {"class": ["cleric", "ranger", "wizard"], "race": ["elf", "tiefling"]}}}, "опоздавшей конструктор открыт, занятые классы и расы названы")
ok(hero(P["Милорада"], "Занято", **{"class": "wizard", "race": "dwarf", "subrace": "hill"}).status_code == 400
   and hero(P["Милорада"], "Занято", **{"class": "rogue", "race": "elf", "subrace": "drow"}).status_code == 400, "занятый класс или расу не взять")
ok(hero(P["Милорада"], "Нима", **{"class": "rogue", "race": "halfling", "subrace": "lightfoot"}).status_code == 302, "свободные — можно")
rules(class_repeat=True, race_repeat=True)
page = P["Милорада"].get(f"/character/new?campaign={cid}&x=1").get_data(as_text=True)
ok(json.loads(page.split("const ZERO = ", 1)[1].split(";\n", 1)[0]) == {}, "когда повторы разрешены, занятого нет")
rules()

# ---------- конец нулевой сессии ----------
ok(P["Светозар"].get("/").status_code == 302, "пока нулевая сессия идёт, главная ведёт на её страницу")
g = act("finish")
ok(g["phase"] == "done" and P["Светозар"].get("/").status_code == 200 and P["Светозар"].get(URL).status_code == 302 and state("Светозар")["phase"] == "done",
   "Мастер завершил — игроки на обычном сайте")
ok(json.loads(P["Светозар"].get(f"/character/new?campaign={cid}").get_data(as_text=True).split("const ZERO = ", 1)[1].split(";\n", 1)[0])
   [str(cid)].get("lock") is None, "после нулевой сессии замка записок нет")
act("start")
ok(q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "class" and not q("SELECT 1 FROM zero_slip WHERE cid = ?", (cid,)), "провести заново — чаша пуста")
throw("Светозар", "bard")
ok(act("reset")["phase"] == "class" and not q("SELECT 1 FROM zero_slip WHERE cid = ?", (cid,)), "«Начать заново» выбрасывает записки")
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="stop"))
gm.post(f"/campaign/{cid}/session/live", data=dict(csrf_token=gm.t, action="start", number="1"))
ok(q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "done", "началась первая глава — нулевая сессия закрыта сама")

# ---------- ритуал сбора открывает записки ----------
x("DELETE FROM zero_run WHERE cid = ?", (cid,))
with A.app.app_context():
    A.zero_after_ritual(cid)
    A.get_db().commit()
ok(q("SELECT phase FROM zero_run WHERE cid = ?", (cid,))[0]["phase"] == "class" and 'a.zero_after_ritual(r["cid"])' in read("turntables/ritual_live.py"),
   "после ритуала сбора у кампании с прологом записки открыты сразу")
x("DELETE FROM zero_run WHERE cid = ?", (cid,))
rules(prologue=False)
with A.app.app_context():
    A.zero_after_ritual(cid)
    A.get_db().commit()
ok(not q("SELECT 1 FROM zero_run WHERE cid = ?", (cid,)), "без пролога ритуал записок не открывает")

# ---------- экраны ----------
js = read("static/zero-player.js")
ok(">Записка на столе</button>" in js and "Ваш выбор сохранён. Ждём остальных." in js and "Ваш выбор достался другому. Выберите заново." in js
   and "return ['table', picker(kind, me.need)]" in js, "когда записки на столе, у ждущего и у выбирающего заново один экран — сетка выбора")
ok(js.count(">Сложить записку</button>") == 1 and "fold ? 'Сложить записку' : 'Бросить в чашу'" in js and "post({action: 'fold'})" in js,
   "пока складывают, у выбирающего заново и у того, чей выбор остался, одна и та же кнопка «Сложить записку»")
ok("uid" not in read("static/zero-gm.js") and "'Принять всё равно'" in read("static/zero-gm.js") and "не только совпавшие" in read("static/zero-gm.js"),
   "пульт Мастера: три решения у совпадения, «Перебросить» предупреждает, что выбирают все")
print("ALL OK")
