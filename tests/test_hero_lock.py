"""Согласованный герой (turntables/hero_lock.py): правку игрока решает Мастер, уровень растёт только повышением."""
import io
import json

from PIL import Image

from common import *
import seed
from seed import cid

gm, pl, pl2 = (client(u, create=False) for u in ("gm", "pl", "pl2"))
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps({"class": "fighter", "race": "dwarf", "level": 5, "backstory": "Кузнец.", "notes": "",
   "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}, "ability_method": "standard"}, ensure_ascii=False), hero))


def data():
    return json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])


def row():
    return q("SELECT * FROM characters WHERE id = ?", (hero,))[0]


def asked(kind=None):
    rows = q("SELECT * FROM rulings WHERE character_id = ? AND status = 'pending' ORDER BY id", (hero,))
    return [r for r in rows if kind in (None, r["kind"])]


def edit(who=pl, name="Торин", files=None, form=None, **kw):
    body = {"csrf_token": who.t, "name": name, "campaign_id": str(cid), "data": json.dumps({**data(), **kw}, ensure_ascii=False), "rules_ack": "1", "owner_id": str(seed.uid["pl"]), **(form or {}), **(files or {})}
    return who.post(f"/character/{hero}/edit", data=body, content_type="multipart/form-data", follow_redirects=True).get_data(as_text=True)


def decide(action, kind=None, note=""):
    return gm.post(f"/rulings/{asked(kind)[-1]['id']}/decide", data={"csrf_token": gm.t, "action": action, "comment": note}, follow_redirects=True).get_data(as_text=True)


def page(who, url):
    return who.get(url).get_data(as_text=True)


# ---------- лист ----------
for label, kw in (("класс", {"class": "wizard", "choices": {}}), ("раса", {"race": "elf"}), ("предыстория", {"background": "sage"}), ("история", {"backstory": "Беглец."}),
                  ("характеристики", {"ability_method": "manual", "abilities_base": {k: 18 for k in ("str", "dex", "con", "int", "wis", "cha")}}),
                  ("хиты", {"hp_max": "200"}), ("КД", {"ac": "25"}), ("внешность", {"appearance": {"eyes": "синие"}}), ("личность", {"personality": {"ideals": "Честь"}})):
    was = data()
    h = edit(**kw)
    ok(data() == was and len(asked("edit")) == 1 and "Отправлено Мастеру" in h, f"{label}: в листе ничего не изменилось, правка ждёт Мастера")
ok(edit(name="Боб") and row()["name"] == "Торин" and asked("edit")[0]["name_after"] == "Боб", "имя тоже ждёт")
ok(q("SELECT COUNT(*) n FROM rulings WHERE status = 'withdrawn'")[0]["n"] == 9, "новая правка заменяет прежнюю: в очереди одна")
h = edit()
ok(not asked() and "ничего не изменили" in h, "вернул всё как было — вопрос снят")
was = data()
edit(level=20)
ok(data()["level"] == 5 and not asked(), "уровень игрок не меняет вовсе")
h = edit(notes="Долг трактирщику")
ok(data()["notes"] == "Долг трактирщику" and not asked() and "Заметки сохранены" in h, "заметки — свои, сохраняются сразу")

# ---------- что видит Мастер и игрок ----------
edit(**{"class": "wizard", "backstory": "Беглец с севера. " * 8, "appearance": {"eyes": "синие"}, "choices": {}})
h = page(gm, "/rulings")
ok(all(t in h for t in ("Класс: Воин → Волшебник", "Глаза: — → синие", "Своя предыстория: текст изменён", "Кузнец.", "Беглец с севера.")),
   "у Мастера — «было → станет», длинный текст целиком")
h = page(pl, f"/character/{hero}")
ok("Предложить правку" in h and "Глаза: — → синие" in h and "Отозвать" in h, "игрок видит, что ждёт решения, и может отозвать")
ok("Предложить правку" not in page(gm, f"/character/{hero}"), "у Мастера кнопка обычная")
h = page(pl, f"/character/{hero}/edit")
ok("Герой согласован." in h and "прошлая правка" in h and json.dumps("Беглец с севера.")[1:-1] in h and "Отправить Мастеру" in h, "редактор открывается с правкой, которая ждёт")
ok(pl2.get(f"/character/{hero}/edit").status_code == 403, "чужого героя не предложить")
decide("accept", "edit")
ok(data()["class"] == "wizard" and data()["appearance"]["eyes"] == "синие" and data()["backstory"].startswith("Беглец") and not asked(), "принял — правка в листе")
edit(**{"class": "fighter"})
decide("reject", "edit", "Нет, волшебник")
ok(data()["class"] == "wizard" and not asked(), "не принял — лист прежний")
ok("Нет, волшебник" in page(pl, f"/character/{hero}"), "игрок видит ответ Мастера")
edit(gm, **{"class": "fighter"})
ok(data()["class"] == "fighter" and not asked(), "Мастер правит сам, без вопросов")

# ---------- нарушение правил: сперва предупреждение игроку, потом вопрос; разрешённое становится хоумрулом ----------
body = {"csrf_token": pl.t, "name": "Торин", "campaign_id": str(cid), "data": json.dumps({**data(), "feats": ["alert", "lucky", "tough", "mobile"]})}
h = pl.post(f"/character/{hero}/edit", data=body).get_data(as_text=True)
ok("Отправить Мастеру</button>" in h and 'id="rules-warn"' in h and "больше положенного" in h and not asked(), "лишние черты: сначала предупреждение самому игроку")
edit(feats=["alert", "lucky", "tough", "mobile"])
ok(asked("edit") and json.loads(asked("edit")[0]["items"]) and "Черт" in page(gm, "/rulings"), "в вопросе указано, что не по правилам")
decide("accept", "edit")
ok(len(data()["feats"]) == 4 and q("SELECT 1 FROM rule_allowances WHERE character_id = ?", (hero,)), "приняли — черты в листе, нарушение разрешено")


# ---------- портрет ----------
def png(color):
    b = io.BytesIO(); Image.new("RGB", (80, 80), color).save(b, "PNG"); b.seek(0); return b


def portrait(who=pl, **form):
    return who.post(f"/character/{hero}/portrait", data={"csrf_token": who.t, **form}, content_type="multipart/form-data")


portrait(gm, portrait=(png("red"), "a.png"))
first = row()["portrait"]
portrait(portrait=(png("blue"), "b.png"))
new = json.loads(asked("portrait")[0]["after"])["name"]
ok(row()["portrait"] == first and new and first != new, "новый портрет ждёт Мастера, на листе прежний")
for who, want, label in ((gm, 200, "Мастер"), (pl, 200, "сам игрок"), (pl2, 404, "другой игрок")):
    r = who.get(f"/portraits/{new}"); code = r.status_code; r.close()
    ok(code == want, f"непринятый портрет: {label} — {code}")
portrait(action="mask", mask="3")
now = json.loads(asked("portrait")[0]["after"])
ok(len(asked("portrait")) == 1 and now["name"] == new and now["mask"] == 3, "форма края дополняет ту же просьбу")
h = page(gm, "/rulings")
ok(first in h and new in h, "Мастер видит оба портрета рядом")
decide("accept", "portrait")
ok(row()["portrait"] == new and row()["portrait_mask"] == 3, "приняли — портрет сменился")
r = pl2.get(f"/portraits/{new}"); ok(r.status_code == 200, "принятый портрет видят все"); r.close()
edit(files={"portrait": (png("green"), "c.png")})
waits = json.loads(asked("portrait")[0]["after"])["name"]
decide("reject", "portrait")
ok(row()["portrait"] == new and not os.path.exists(os.path.join(A.PORTRAIT_DIR, waits)), "портрет из редактора: отклонили — файл удалён")
portrait(action="delete")
ok(row()["portrait"] == new and asked("portrait"), "удалить портрет — тоже просьба")
pl.post(f"/rulings/{asked('portrait')[0]['id']}/withdraw", data={"csrf_token": pl.t})
ok(not asked(), "игрок отозвал просьбу")


# ---------- вещи и деньги ----------
def items():
    return {i["name"]: i for i in A_items()}


def A_items():
    return [dict(r) for r in q("SELECT * FROM items WHERE owner_kind = 'pc' AND owner_id = ?", (hero,))]


def add(who, name, qty=1, kind="consumable"):
    return who.post(f"/character/{hero}/items", data={"csrf_token": who.t, "name": name, "kind": kind, "qty": str(qty), "weight": "1"}, follow_redirects=True).get_data(as_text=True)


def act(action, thing, **form):
    return pl.post(f"/item/{items()[thing]['id']}", data={"csrf_token": pl.t, "action": action, **form}, follow_redirects=True)


ok("Отправлено Мастеру" in add(pl, "Меч-кладенец") and not items() and "Просит вещь: «Меч-кладенец»" in page(gm, "/rulings"), "новая вещь из ниоткуда — просьба Мастеру")
ok("Ждёт Мастера:" in page(pl, f"/character/{hero}") and "Ждёт Мастера:" in page(pl, f"/campaign/{cid}/party?char={hero}"), "в «Снаряжении» и «Инвентаре» видно, что просьба ждёт")
decide("accept", "item")
ok("Меч-кладенец" in items(), "приняли — вещь у героя")
add(gm, "Зелье лечения", 3)
act("qty", "Зелье лечения", delta="-1")
ok(items()["Зелье лечения"]["qty"] == 2 and not asked(), "потратить можно самому")
act("qty", "Зелье лечения", delta="1"); act("qty", "Зелье лечения", delta="1")
ok(items()["Зелье лечения"]["qty"] == 2 and len(asked("item")) == 1 and "Ещё 2 шт." in page(gm, "/rulings"), "прибавить себе — нельзя; два нажатия — одна просьба")
act("qty", "Зелье лечения", delta="-1")
decide("accept", "item")
ok(items()["Зелье лечения"]["qty"] == 3, "приняли +2 — прибавлено к тому, что осталось")
add(gm, "Кольчуга", kind="armor")
act("equip", "Кольчуга")
ok(json.loads(items()["Кольчуга"]["data"]).get("equipped") and not asked(), "надеть и снять — самому")
act("save", "Кольчуга", name="Кольчуга +3", kind="armor", qty="1", weight="1")
ok("Кольчуга" in items() and "Кольчуга +3" in page(gm, "/rulings"), "переделать вещь — просьба")
decide("accept", "item")
ok("Кольчуга +3" in items() and json.loads(items()["Кольчуга +3"]["data"]).get("equipped"), "приняли — вещь изменена и осталась надетой")
act("delete", "Кольчуга +3")
ok("Кольчуга +3" in items() and asked("item"), "убрать вещь — просьба")
gm.post(f"/item/{items()['Кольчуга +3']['id']}", data={"csrf_token": gm.t, "action": "delete"})
ok("уже нет" in decide("accept", "item"), "вещи уже нет — Мастеру сказано")
ok(pl.post(f"/item/{items()['Зелье лечения']['id']}/deposit", data={"csrf_token": pl.t, "qty": "1", "expected_qty": "3"}).status_code == 302
   and items()["Зелье лечения"]["qty"] == 2, "положить в общую добычу — самому")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})          # идёт сессия, Мастер разрешил игрокам вносить данные
lid = q("SELECT id FROM loot WHERE name = 'Зелье лечения'")[0]["id"]
pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": str(lid), "chid": str(hero), "qty": "1"})
ok(sum(r["qty"] for r in q("SELECT qty FROM items WHERE owner_id = ? AND name = 'Зелье лечения'", (hero,))) == 3 and not q("SELECT 1 FROM loot WHERE name = 'Зелье лечения'") and not asked("item"),
   "взять из общей добычи — самому")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "end"})


def coins(who=pl, **c):
    who.post(f"/character/{hero}/coins", data={"csrf_token": who.t, **{k: str(v) for k, v in c.items()}})
    with A.app.test_request_context():
        return A.load_char_state(hero)["coins"]


ok(coins(gm, gp=10)["gp"] == 10 and coins(gp=7)["gp"] == 7 and not asked(), "заплатить — самому")
c = coins(gp=5, sp=20)
ok(c["gp"] == 5 and c["sp"] == 20 and not asked(), "разменять — самому")
c = coins(gp=500, sp=20)
ok(c["gp"] == 5 and "Деньги: +495 зм" in page(gm, "/rulings"), "денег стало больше — вопрос Мастеру")
decide("accept", "item")
with A.app.test_request_context():
    ok(A.load_char_state(hero)["coins"]["gp"] == 500, "приняли — деньги у героя")

# ---------- обходные пути ----------
r = pl.post(f"/character/{hero}/print/edit", data={"csrf_token": pl.t, "what": "story", "ideals": "Слава", "backstory": "Через печать"})
ok(r.get_json()["ok"] and "Мастеру" in r.get_json()["note"] and data()["backstory"].startswith("Беглец") and asked("edit"), "правка с листа для печати — тоже к Мастеру")
pl.post(f"/character/{hero}/print/edit", data={"csrf_token": pl.t, "what": "new", "name": "Посох", "qty": "1"})
ok("Посох" not in items() and asked("item"), "вещь с листа для печати — просьба")
decide("reject", "item")
edit(gm, backstory="Мастер дописал")
decide("accept", "edit")
ok(data()["backstory"] == "Мастер дописал" and data()["personality"]["ideals"] == "Слава", "поле, которое Мастер успел поменять, правка не затирает")

# ---------- подготовка заклинаний: сам, но только из своего и не больше положенного ----------
wiz = q("SELECT id FROM characters WHERE name = 'Элара'")[0]["id"]
S = A.dnd_data.SPELLS
book = [s["id"] for s in S if s["level"] == 1 and "wizard" in s["classes"]][:9]
alien = next(s["id"] for s in S if s["level"] == 1 and "wizard" in s["classes"] and s["id"] not in book)
w = json.loads(q("SELECT data FROM characters WHERE id = ?", (wiz,))[0]["data"])
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(dict(w, spell_ids=book)), wiz))
ready = lambda: json.loads(q("SELECT data FROM characters WHERE id = ?", (wiz,))[0]["data"]).get("prepared_ids") or []  # noqa: E731
prepare = lambda ids: pl2.post(f"/character/{wiz}/prepare", data={"csrf_token": pl2.t, "spell": ids, "rules_ack": "1"})  # noqa: E731
prepare(book[:2] + [alien])
ok(ready() == book[:2], "готовит сам, но только из своей книги: чужое заклинание не проходит")
n = len(q("SELECT 1 FROM rulings WHERE status = 'pending'"))
prepare(book)
ok(ready() == book[:2] and len(q("SELECT 1 FROM rulings WHERE status = 'pending'")) == n + 1, "больше положенного — ждёт Мастера")

# ---------- мультикласс: уровни держит Мастер, списки заклинаний идут парами «общий — по классам» ----------
wdata = lambda: json.loads(q("SELECT data FROM characters WHERE id = ?", (wiz,))[0]["data"])  # noqa: E731
wasks = lambda: q("SELECT * FROM rulings WHERE character_id = ? AND kind = 'edit' AND status = 'pending'", (wiz,))  # noqa: E731
wedit = lambda **kw: pl2.post(f"/character/{wiz}/edit", data={"csrf_token": pl2.t, "name": "Элара", "rules_ack": "1", "data": json.dumps({**wdata(), **kw})})  # noqa: E731
x("UPDATE rulings SET status = 'withdrawn' WHERE character_id = ?", (wiz,))
own = ["shield", "magic-missile", "detect-magic", "sleep"]
multi = dict(wdata(), **{"class": "wizard", "class_path": ["wizard"] * 3 + ["cleric"] * 2, "subclasses": {"wizard": "evocation", "cleric": "life"}, "spell_ids": own,
                         "abilities_base": {"str": 10, "dex": 12, "con": 13, "int": 15, "wis": 14, "cha": 8}, "spells_by": {"wizard": own}, "prepared_ids": [], "prepared_by": {}})
x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(A.clean_character_data(multi)), wiz))
ready_as = lambda c, *ids: pl2.post(f"/character/{wiz}/prepare?as={c}", data={"csrf_token": pl2.t, "as": c, "spell": list(ids)})  # noqa: E731
ready_as("wizard", "shield", "sleep")
ready_as("cleric", "guiding-bolt")
ok(wdata()["prepared_by"] == {"wizard": ["shield", "sleep"], "cleric": ["guiding-bolt"]} and not wasks(), "каждый класс готовит сам, без просьбы")
wedit()
wedit(class_path=["wizard"] * 9 + ["fighter"] * 3, level=12)
ok(wdata()["class_path"] == multi["class_path"] and not wasks(), "сохранил без изменений или подменил уровни — просьбы нет")
new = ["shield", "magic-missile", "detect-magic", "burning-hands"]
wedit(spell_ids=new, spells_by={"wizard": new})
ok(len(wasks()) == 1 and wdata()["spells_by"] == {"wizard": own}, "замена заклинания — одна просьба")
gm.post(f"/character/{wiz}/prepare", data={"csrf_token": gm.t, "op": "reopen"})
ready_as("cleric", "sanctuary")
with A.app.test_request_context():
    from turntables import hero_lock
    again = hero_lock.overlay(wdata(), wasks()[0])
ok(again["spell_ids"] == new and again["prepared_by"]["cleric"] == ["sanctuary"], "правку продолжают с нынешней подготовкой, а не с прошлой")
h = gm.post(f"/rulings/{wasks()[0]['id']}/decide", data={"csrf_token": gm.t, "action": "accept"}, follow_redirects=True).get_data(as_text=True)
d = wdata()
ok(d["spells_by"] == {"wizard": new} and d["prepared_by"] == {"wizard": ["shield"], "cleric": ["sanctuary"]} and set(d["prepared_ids"]) == {"shield", "sanctuary"},
   "приняли — заклинание сменилось, новая подготовка цела")
ok("prepared_by" not in h and "spells_by" not in h, "служебных слов в ответе Мастеру нет")
with A.app.test_request_context():
    one = {**d, "spell_ids": new + ["light"]}           # заговор есть у обоих классов
    said = [t["t"] for t in hero_lock.lines({**one, "spells_by": {"wizard": new + ["light"]}}, {**one, "spells_by": {"wizard": new, "cleric": ["light"]}})]
ok(said == ["Заклинания (волшебник): убрано Свет", "Заклинания (жрец): добавлено Свет"], f"заклинание от другого класса — Мастер видит ({said})")

# ---------- выключатель и черновик ----------
x("UPDATE campaigns SET rulings_mode = 'a:a:free' WHERE id = ?", (cid,))
edit(hp_max="77")
ok(data()["hp_max"] == "77" and not asked() and "</svg> Изменить</a>" in page(pl, f"/character/{hero}"), "«Игрок правит сам» — как раньше, сразу")
x("UPDATE campaigns SET rulings_mode = '' WHERE id = ?", (cid,))
ok('name="hero_lock"' in page(gm, f"/campaign/{cid}/edit"), "выключатель есть в настройках кампании")
x("UPDATE characters SET approval = 'draft' WHERE id = ?", (hero,))
edit(hp_max="55")
ok(data()["hp_max"] == "55" and not asked(), "черновик игрок правит как хочет")
x("UPDATE characters SET approval = 'pending' WHERE id = ?", (hero,))
ok(pl.post(f"/character/{hero}/approval", data={"csrf_token": pl.t, "action": "approve"}).status_code == 403 and row()["approval"] == "pending", "согласовать себя игрок не может")
print("ALL OK")
