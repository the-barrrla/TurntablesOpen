"""F-054, «рядом»: что остаётся от прежнего класса, когда класс героя меняют в редакторе.
Лист: «Новое с N-го уровня» и история брали итог повышения, записанный при прежнем классе, — у нового класса на листе
стояло «Всплеск действий» воина с подписью «умение класса на 2 уровне». Редактор: вместе с классом пропадали выборы расы,
предыстории и черт, а сообщение называло убранным и выбор инструмента дварфа, который на деле остаётся."""
import json

from forge_kit import *
from turntables import levelup_view as LV

pl = client("pl", create=False)
hid, tick = tor["id"], [0]
BASE = {"race": "dwarf", "subrace": "hill", "background": "sailor", "alignment": "ng", "ability_method": "standard", "feats": ["tough"],
        "abilities_base": {"str": 15, "dex": 14, "con": 13, "int": 12, "wis": 10, "cha": 8}, "skills": ["athletics", "perception"],
        "choices": {"fstyle": ["defense"], "dwarf_tool": ["smith"]}, "proficiency_choices": {"race:dwarf:tools": ["tool:smiths-tools"]}}


def put(**more):
    """Лист героя напрямую, как его сохранил бы редактор."""
    tick[0] += 1
    old = json.loads(q("SELECT data FROM characters WHERE id = ?", (hid,))[0]["data"])
    x("UPDATE characters SET data = ?, approval = 'approved', updated_at = ? WHERE id = ?", (json.dumps({**old, **more}, ensure_ascii=False), f"{A.now()}.{tick[0]}", hid))


def gains():
    with A.app.test_request_context():
        A.session["user_id"] = seed.gm
        return LV.gains(A.get_db(), A.get_character(hid))


def new_names():
    g = gains()
    return [f["name"] for f in g["new"]["features"]] if g and g["new"] else []


def history(lv):
    return next((h for h in gains()["history"] if h["level"] == lv), None)


keeper = save("class", klass("Страж маяка", feats=[feat(1, "Свет во тьме"), feat(2, "Ровное пламя")]))
x("UPDATE characters SET data = ?, approval = 'approved' WHERE id = ?", (json.dumps({**BASE, "class": "fighter", "level": 1}, ensure_ascii=False), hid))
gm.post(f"/campaign/{cid_}/levelup", data={"csrf_token": gm.t, "pc": [hid]})
lid = q("SELECT id FROM levelups WHERE character_id = ? AND status = 'pending'", (hid,))[0]["id"]
r = pl.post(f"/levelup/{lid}", data={"csrf_token": pl.t, "hp_mode": "roll", "hp_roll": "4"})
done = json.loads(q("SELECT summary FROM levelups WHERE id = ?", (lid,))[0]["summary"])
ok(r.status_code == 302 and done["to"] == 2 and done["of"] == "fighter", f"воин 1 → 2: итог записан и называет класс, который рос: {done.get('of')}")
ok(new_names() == ["Всплеск действий"] and history(2)["saved"], f"пока герой воин, лист показывает «Всплеск действий»: {new_names()}")

# ---------------- класс сменили в редакторе ----------------
put(**{"class": keeper, "subclass": "", "choices": {"dwarf_tool": ["smith"]}})
ok("Всплеск действий" not in new_names(), f"у нового класса «Всплеска действий» в «Новом с 2-го уровня» нет: {new_names()}")
h = history(2)
ok(h and not h["saved"] and h["features"] == ["Ровное пламя"], f"история 2 уровня — по таблице нового класса: {h}")
html = gm.get(f"/character/{hid}").get_data(as_text=True)
ok("Всплеск действий" not in html, "на листе героя «Всплеска действий» нет нигде")

# старые итоги класс не называют: их узнаём по умениям
x("UPDATE levelups SET summary = ? WHERE id = ?", (json.dumps({k: v for k, v in done.items() if k != "of"}, ensure_ascii=False), lid))
put(note="старый итог")
ok("Всплеск действий" not in new_names() and not history(2)["saved"], f"итог без названия класса: умения сверены с таблицей, чужих нет: {new_names()}")

# вернули воина — итог снова к месту
put(**{"class": "fighter"})
ok(new_names() == ["Всплеск действий"] and history(2)["saved"], f"класс вернули — итог повышения снова на листе: {new_names()}")
x("UPDATE levelups SET summary = ? WHERE id = ?", (json.dumps(done, ensure_ascii=False), lid))
put(note="итог с классом")
ok(new_names() == ["Всплеск действий"], "и с названием класса тоже")

# умение, которого в таблице класса больше нет (Мастер убрал или переименовал), в «Новом» не стоит; остальное остаётся
x("UPDATE levelups SET summary = ? WHERE id = ?", (json.dumps({**done, "features": done["features"] + [{"lvl": 2, "name": "Пропавшее умение", "sub": False}]}, ensure_ascii=False), lid))
put(note="лишнее умение")
ok(new_names() == ["Всплеск действий"], f"умение, которого у класса нет, не показано: {new_names()}")

# заклинание, записанное в итог, но которого у героя уже нет, тоже не «новое»
x("UPDATE levelups SET summary = ? WHERE id = ?", (json.dumps({**done, "spells": [{"id": "fireball", "auto": False, "src": "ваш выбор", "why": ""}]}, ensure_ascii=False), lid))
put(note="лишнее заклинание")
g = gains()
ok(g["new"] and not g["new"]["spells"], f"заклинания, которого у героя нет, в «Новом» нет: {[s['sp']['name'] for s in g['new']['spells']]}")

# ---------------- редактор: при смене класса остаются выборы не от класса ----------------
src = open(A.os.path.join(A.app.root_path, "templates", "character_edit.html"), encoding="utf-8").read()
pick = src[src.index("onPick: id => {\n      if (adding)"):][:400]
ok("classLost();" in pick and "st.choices = {}" not in pick, "смена класса больше не стирает все выборы разом")
lost = src[src.index("function classLost()"):][:900]
ok("otherRows()" in lost and "st.choices = keep" in lost, "остаются выборы расы, предыстории, черт и даров Мастера")
ok("function otherRows()" in src and "tag(otherRows(), heroWho())" in src, "список выборов «не от класса» один на редактор")
print("ALL OK")
