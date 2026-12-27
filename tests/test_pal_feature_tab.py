"""Окно «Действие» у напарника-бойца (F-057): есть вкладка «Умение» с «Вторым дыханием», на плитке — счётчик, как у героя;
лечение записывается, счётчик тратится. Сама вкладка в браузере — tests/browser_pal_feature_tab.py."""
import json
import re

from common import *
import seed

from turntables import bestiary as B

gm, pl = seed.gm, client("pl", create=False)
cid, uid = seed.cid, seed.uid
nid = q("SELECT id FROM npcs WHERE name = 'Гоблин-проводник'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
WOLF = next(m for m in B.SRD if m["name"] == "Волк")
ref = WOLF["id"] if str(WOLF["id"]).startswith("srd:") else "srd:" + str(WOLF["id"])
r = gm.post("/pal/make", data={"csrf_token": gm.t, "npc": nid, "pick": "Волк", "pick_was": "Волк", "ref": ref, "cls": "warrior", "cls_was": "warrior",
                               "role": "attacker", "lv": "5", "lead": uid["pl"], "save": "dex", "skills": ["acrobatics", "athletics"], "show": "1"}).get_json()
ok(r["ok"], "волк — напарник-боец 5 уровня, ведёт игрок")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin], "npc": [nid],
                                         "enemies": json.dumps([{"enemy_name": "Гоблин", "enemy_count": 1, "enemy_hp": 7}])})
state = lambda: json.loads(q("SELECT data FROM npc_state WHERE npc_id = ?", (nid,))[0]["data"])      # noqa: E731
URL = f"/campaign/{cid}/action?actor=npc:{nid}"


def tiles(html):
    """{название умения: (подпись плитки, погашена ли)} на вкладке «Умение»."""
    out = {}
    for attrs, body in re.findall(r'<button([^>]*data-sel="src-feature"[^>]*)>(.*?)</button>', html, re.S):
        words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()
        out[words.split(" ")[0] + " " + words.split(" ")[1] if " " in words else words] = (words, "is-off" in attrs)
    return out


h = pl.get(URL).get_data(as_text=True)
ok(re.search(r'<label><input type="radio" name="type" value="feature"', h) and 'id="src-feature"' in h, "у напарника-бойца в окне есть вкладка «Умение»")
t = tiles(h)
ok(t.get("Второе дыхание") == ("Второе дыхание 1 из 1 · бонусное", False), f"на плитке счётчик, хотя в трекере его ещё нет: {t}")

# лист напарника, «В бою»: строка умения со ссылкой в окно на вкладку «Умение»
sheet = pl.get(f"/npc/{nid}/pal").get_data(as_text=True)
row = re.search(r'<li class="pal-act">(?:(?!</li>).)*Второе дыхание(?:(?!</li>).)*</li>', sheet, re.S)
ok(row and "Вернуть 1к10 + 5 хитов" in row.group(0), "на листе напарника в «В бою» есть «Второе дыхание»")
ok(row and re.search(r'href="[^"]*ty=feature[^"]*econ=bonus', row.group(0).replace("&amp;", "&")) and "Применить" in row.group(0), f"строка ведёт в окно «Действие»: {row.group(0)[:300] if row else None}")

# счётчика в трекере ещё нет («+ Ресурсы класса» не нажимали) — окно всё равно предлагает его потратить
ok(state().get("resources") in (None, []), "в трекере напарника счётчиков пока нет")
ok(re.search(r'<option value="key:pal_wind" data-key="pal_wind" data-name="Второе дыхание">Второе дыхание \(1/1\)</option>', h), "в окне — «Ресурс: Второе дыхание (1/1)»")
with A.app.test_request_context():
    st = A.load_npc_state(nid)
    st["hp"] = 12
    A.save_npc_state(nid, st)
    A.get_db().commit()


def wind(res, amount="9"):
    return pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"npc:{nid}", "type": "feature", "src_sel": "src-feature=Второе дыхание", "desc": "Второе дыхание",
                                                     "econ": "bonus", "effect": "heal", "amount": amount, "target": f"npc:{nid}", "res_idx": res, "res_n": "1"})


r = wind("key:pal_wind")
st = state()
ok(r.status_code == 302 and st["hp"] == 21, f"лечение записано: хиты {st['hp']}")
ok([(r_["key"], r_["name"], r_["cur"], r_["max"], r_["reset"]) for r_ in st["resources"]] == [("pal_wind", "Второе дыхание", 0, 1, "short")], f"счётчик заведён и потрачен: {st['resources']}")
log = " / ".join(x_["text"] for x_ in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 2"))
ok("Второе дыхание −1" in log, f"в логе названы умение и трата: {log[:200]}")
h = pl.get(URL).get_data(as_text=True)
t = tiles(h)
ok(t.get("Второе дыхание") == ("Второе дыхание 0 из 1 · бонусное", True), f"потраченное умение погашено: {t}")
ok('data-key="pal_wind"' not in h, "пустой счётчик потратить больше не предлагают")

# второй раз тем же адресом: счётчик уже есть и пуст — отказ, хиты прежние
x("UPDATE combatants SET econ = '{}'")
r = wind("key:pal_wind", "5")
ok(state()["hp"] == 21 and len(state()["resources"]) == 1, f"второй раз без счётчика не лечит: хиты {state()['hp']}, {state()['resources']}")
ok("осталось только 0" in pl.get(URL).get_data(as_text=True), "и окно говорит почему")

# после короткого отдыха счётчик полон: теперь он в трекере, окно шлёт его номер
with A.app.test_request_context():
    st = A.load_npc_state(nid)
    st["resources"][0]["cur"] = 1
    A.save_npc_state(nid, st)
    A.get_db().commit()
h = pl.get(URL).get_data(as_text=True)
ok(re.search(r'<option value="0" data-key="pal_wind"', h) and "key:pal_wind" not in h, "счётчик из трекера — по номеру, второй строки нет; «Как в прошлый раз» помнит номер")
wind("0", "4")
st = state()
ok(st["hp"] == 25 and st["resources"][0]["cur"] == 0, f"по номеру тоже тратится: хиты {st['hp']}, {st['resources']}")
ok(wind("key:нет").status_code == 302 and len(state()["resources"]) == 1, "выдуманный счётчик не заводится")

# у героя так же: «Второе дыхание» Торина заводит и тратит счётчик, которого в трекере не было
def cstate():
    with A.app.test_request_context():
        return A.load_char_state(torin)


HURL = f"/campaign/{cid}/action?actor=pc:{torin}"
h = pl.get(HURL).get_data(as_text=True)
ok('value="key:second_wind"' in h, "герою окно предлагает счётчик, которого ещё нет в трекере")
x("UPDATE combatants SET econ = '{}'")
with A.app.test_request_context():
    st = A.load_char_state(torin)
    st["hp"] = 10
    A.save_char_state(torin, st)
    A.get_db().commit()
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Второе дыхание", "desc": "Второе дыхание",
                                          "econ": "bonus", "effect": "heal", "amount": "7", "target": f"pc:{torin}", "res_idx": "key:second_wind", "res_n": "1"})
st = cstate()
ok(st["hp"] == 17 and [(r_["key"], r_["cur"], r_["max"]) for r_ in st["resources"]] == [("second_wind", 0, 1)], f"у героя счётчик заведён и потрачен: хиты {st['hp']}, {st['resources']}")
t = tiles(pl.get(HURL).get_data(as_text=True))
ok(t.get("Второе дыхание", ("",))[0].startswith("Второе дыхание 0 из 1") and t.get("Всплеск действий", ("",))[0].startswith("Всплеск действий 1 из 1"), f"плитки героя: {t}")
print("ALL OK")
