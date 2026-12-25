"""Новый герой своего класса из мастерской (CS-11) и класс, которого уже нет (CS-12).
Свой класс стоял в списке «Нового персонажа», но «Сохранить» отвечало «Ошибка 400. Неизвестный класс»: у своих классов нет
набора стартового снаряжения. А класс, которого сайт не знает (убрали в черновик, удалили, лист откатили), давал ошибку 500."""
import json

from forge_kit import *

pl, pl2 = client("pl", create=False), client("pl2", create=False)
BASE = {"race": "human", "subrace": "standard", "background": "sage", "level": 1, "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8},
        "ability_method": "standard", "choices": {}}
rows = lambda name: q("SELECT * FROM characters WHERE name = ?", (name,))          # noqa: E731
items = lambda hid: q("SELECT name, data FROM items WHERE owner_kind = 'pc' AND owner_id = ? ORDER BY sort", (hid,))          # noqa: E731


def make(c, name, cls, **more):
    """Сохранить нового героя из формы → (код ответа, текст страницы)."""
    try:
        r = c.post("/character/new", data={"csrf_token": c.t, "name": name, "campaign_id": cid_, "data": json.dumps({**BASE, "class": cls, **more}, ensure_ascii=False)})
    except Exception as e:          # noqa: BLE001 — в проверках ошибка сервера приходит исключением
        return f"{type(e).__name__}: {e}", ""
    return r.status_code, r.get_data(as_text=True)


keeper = save("class", klass("Страж маяка", equipment="Фонарь, посох и плащ смотрителя."))
copy = save("class", {**klass("Воин гарнизона"), "like": "fighter"})
page = pl.get("/character/new").get_data(as_text=True)
ok("Страж маяка" in page and "Воин гарнизона" in page, "свои классы «в игре» стоят в списке нового героя")

# ---------------------------------------------------------------- CS-11: героя своего класса можно создать
for c, who, name, cls in ((pl, "игрок", "Маячник", keeper), (gm, "Мастер", "Смотритель", keeper), (pl2, "игрок", "Гарнизонный", copy)):
    code, text = make(c, name, cls)
    got = rows(name)
    ok(code == 302 and len(got) == 1 and json.loads(got[0]["data"])["class"] == cls, f"{who}: новый герой своего класса создан: {code} {text[:80].strip()!r}")
    bag = items(got[0]["id"])
    ok(bag and all(json.loads(i["data"]).get("from_background") for i in bag), f"{who}: в инвентаре снаряжение предыстории, набора класса нет: {[i['name'] for i in bag][:5]}")
    coins = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (got[0]["id"],))[0]["data"])["coins"]
    ok(coins.get("gp", 0) >= 10, f"{who}: монеты кошеля предыстории на месте: {coins}")
ok(rows("Маячник")[0]["approval"] == "draft" and rows("Смотритель")[0]["approval"] == "approved", "герой игрока — черновик, герой Мастера согласован: как у книжных классов")
hid = rows("Маячник")[0]["id"]
ok(pl.get(f"/character/{hid}").status_code == 200 and "Страж маяка" in pl.get(f"/character/{hid}").get_data(as_text=True), "лист нового героя открывается, класс назван")

# книжный класс — как раньше: набор класса и снаряжение предыстории
code, _ = make(pl, "Книжный", "fighter")
bag = [json.loads(i["data"]) for i in items(rows("Книжный")[0]["id"])] if rows("Книжный") else []
ok(code == 302 and any(not d.get("from_background") for d in bag) and any(d.get("from_background") for d in bag), "книжный класс получает и набор класса, и снаряжение предыстории")
code, text = make(pl, "Без выбора", "fighter", starting_equipment=[])
ok(code == 400 and "Завершите выбор стартового снаряжения" in text and not rows("Без выбора"), "незавершённый выбор набора книжного класса по-прежнему не проходит")
js = open("static/starting-equipment.js", encoding="utf-8").read() if __import__("os").path.exists("static/starting-equipment.js") else open("../static/starting-equipment.js", encoding="utf-8").read()
ok("У этого класса нет готового набора" in js and "st.class ?" in js, "форма у своего класса говорит про набор, а не «Выберите класс»")

# ---------------------------------------------------------------- CS-12: класса уже нет
ghost = save("class", klass("Тень перевала"))
ok(make(pl, "Раз", ghost)[0] == 302, "пока класс в игре, герой создаётся")
x("DELETE FROM characters WHERE name = 'Раз'")
r = gm.post(f"/ref/forge/{ghost}", data={"csrf_token": gm.t, "data": json.dumps(klass("Тень перевала"), ensure_ascii=False), "status": "draft"})
ok(r.status_code == 302 and ghost not in D.CLASSES_BY_ID, "Мастер убрал класс в черновик: в игре его нет")
for cls, why in ((ghost, "класс убран в черновик, пока лист был открыт"), ("zzz", "класса никогда не было")):
    code, text = make(pl, "Призрак", cls)
    ok(code == 200 and "Такого класса больше нет" in text and not rows("Призрак"), f"{why}: сообщение в форме, герой не создан: {code}")
    ok('value="Призрак"' in text, f"{why}: лист остаётся в форме")
ok(A.clean_character_data({"class": "zzz", "level": 5, "hp_rolls": {"2": 12, "3": 4}})["hp_rolls"] == {"2": 12, "3": 4}, "разбор листа с неизвестным классом не падает")

# лист откатили к версии с классом, которого больше нет
old = json.loads(rows("Маячник")[0]["data"])
x("UPDATE characters SET data = ?, approval = 'approved' WHERE id = ?", (json.dumps({**old, "class": ghost}, ensure_ascii=False), hid))
ok(pl.get(f"/character/{hid}").status_code == 200 and gm.get(f"/character/{hid}/edit").status_code == 200, "лист и редактор героя с пропавшим классом открываются")


def edit(c, **more):
    try:
        r = c.post(f"/character/{hid}/edit", data={"csrf_token": c.t, "name": "Маячник", "campaign_id": cid_, "data": json.dumps({**old, **more}, ensure_ascii=False)})
    except Exception as e:          # noqa: BLE001
        return f"{type(e).__name__}: {e}", ""
    return r.status_code, r.get_data(as_text=True)


code, text = edit(gm, **{"class": ghost})
ok(code == 200 and "Такого класса больше нет" in text and json.loads(rows("Маячник")[0]["data"])["class"] == ghost, f"сохранить как есть: сообщение, а не ошибка 500; лист не тронут: {code}")
code, text = edit(gm, **{"class": "fighter"})
ok(code == 302 and json.loads(rows("Маячник")[0]["data"])["class"] == "fighter", f"выбрали другой класс — сохранилось: {code}")
print("ALL OK")
