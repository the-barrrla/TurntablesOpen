"""Заряды посоха в удар: выбор 0–3 после попадания, урон силовым полем отдельным видом, списание, «Отменить», спасбросок «Увядания»."""
import json

from common import *
import seed  # noqa: F401
from werkzeug.datastructures import MultiDict

from turntables import combat_rules as CR
from turntables import inventory as I
from turntables import magic_items as MI

FORCE = "силовое поле"

# ---------- что предлагает окно ----------
base = {"name": "Посох ударов", "melee": True, "weapon": True}
row = lambda d, **src: next(iter(CR.charge_addons(dict(base, charge=MI.charge_hits(d), **src))), None)
d = {"mid": "staff-of-striking", "charges": 7, "charges_max": 10, "attunement": True, "attuned": True}
r = row(d)
ok((r["id"], r["dice"], r["dtype"], r["of"], r["n"], r["ok"]) == ("charge:1", "1к6", FORCE, 3, 3, True), f"до трёх зарядов, по 1к6 силовым полем: {r}")
ok("7\u00a0из\u00a010" in r["cost"], "видно, сколько осталось")
r = row(dict(d, charges=2))
ok(r["of"] == 3 and r["n"] == 2, "осталось два — третий выбрать нельзя")
r = row(dict(d, charges=0))
ok(not r["ok"] and r["why"] == "заряды кончились", "пустой посох — строка серая с причиной")
ok(row(dict(d, attuned=False))["why"] == "нужна настройка на предмет", "без настройки заряды не идут")
ok(row(d, melee=False)["why"] == "только рукопашная атака", "брошенный посох зарядов не тратит")
ok(row(dict(d, unid=True)) is None, "неопознанный посох о зарядах молчит")
ok(row({"srd": "quarterstaff"}) is None and row({"mid": "staff-of-fire", "charges": 5, "charges_max": 10}) is None, "простой посох и посох огня строки не дают")
ok(row(dict(d, mid="staff-of-power"))["of"] == 1 and row(dict(d, mid="staff-of-power"))["dice"] == "1к6", "посох силы: один заряд, 1к6")
r = row(dict(d, mid="staff-of-withering"))
ok(r["of"] == 1 and r["dice"] == "2к10" and r["dtype"] == "некротический" and "спасбросок Телосложения Сл\u00a015" in r["cost"], "посох увядания: 2к10 некротической и спасбросок")

# ---------- бой ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def staff(name, **more):
    _n, kind, qty, weight, data = I.clean_item(MultiDict(I.catalog_form(name)))
    data.update({"equipped": True, "attuned": True, "proficient": True}, **more)
    return x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 0, ?)",
             (torin, name, kind, qty, weight, json.dumps(data, ensure_ascii=False), A.now()))


striking, power, withering = staff("Посох ударов"), staff("Посох силы"), staff("Посох увядания")
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin],
                                         "enemies": json.dumps([{"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r_['id']}": "20" if r_["kind"] == "pc" else "5" for r_ in rows}, csrf_token=gm.t))
foe = next(r_["id"] for r_ in rows if r_["kind"] == "enemy")
item = lambda iid: next(iter(q("SELECT * FROM items WHERE id=?", (iid,))), None)
left = lambda iid: json.loads(item(iid)["data"])["charges"]
hp = lambda: q("SELECT hp FROM combatants WHERE id=?", (foe,))[0]["hp"]
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
saves = lambda: [json.loads(r_["data"]) for r_ in q("SELECT data FROM group_saves WHERE status='open' ORDER BY id")]
asks = lambda: q("SELECT * FROM item_prompts WHERE status='open' ORDER BY id")


def roll(iid, d1="18", who=pl, **more):
    x("UPDATE combatants SET hp = 60, hp_max = 60, state = '{}' WHERE id = ?", (foe,))
    x("UPDATE combatants SET econ = '{}'")
    return who.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": who.t, "actor": f"pc:{torin}", "target": f"en:{foe}", "src": f"src-weapon={iid}", "d1": d1}, **more)).get_json()


def write(iid, shot, *addon, who=pl, **more):
    A._PROBLEM_CACHE.clear()
    return who.post(f"/campaign/{cid}/action", data=dict({"csrf_token": who.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={iid}", "econ": "attack",
                                                          "effect": "damage", "amount": "5", "dtype": "дробящий", "target": f"en:{foe}", "atk_id": str(shot["id"]), "addon": list(addon)}, **more))


shot = roll(striking)
offer = next(a for a in shot["addons"] if a["id"] == "charge:1")
ok(shot["hit"] and offer["of"] == 3 and offer["n"] == 3, "после попадания окно предлагает заряды")
write(striking, shot, "charge:2", part_n="7", part_dt=FORCE)
ok(hp() == 60 - 10 - 7, f"скелет: дробящий удвоен уязвимостью, силовое поле — нет ({60 - hp()} урона)")
ok(left(striking) == 8 and "Посох ударов: заряды −2 → 8/10" in last() and "Заряды посоха" in last(), f"списаны два заряда, это в логе: {last()}")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(left(striking) == 10 and hp() == 60, "«Отменить» возвращает и хиты, и заряды")
write(striking, roll(striking))
ok(left(striking) == 10 and hp() == 50, "ноль зарядов — обычный удар")

crit = roll(striking, "20")
write(striking, crit, "charge:3", part_n="21", part_dt=FORCE, part_cm="18", crit="1", amount="7")
ok(crit["crit"] and left(striking) == 7 and hp() == 60 - 14 - 21, "крит: кости удваивает окно, сайт прибавляет выпавшее один раз")

x("UPDATE items SET data = json_set(data, '$.charges', 2) WHERE id = ?", (striking,))
shot = roll(striking)
write(striking, shot, "charge:3", part_n="9", part_dt=FORCE)
ok(left(striking) == 2 and hp() == 60, "три заряда при двух оставшихся — действие не записано")
write(striking, shot, "charge:1", "charge:2", part_n="9", part_dt=FORCE)
ok(left(striking) == 2 and hp() == 60, "и двумя строками больше остатка не взять")
miss = roll(striking, "2")
write(striking, miss, "charge:1", part_n="4", part_dt=FORCE, effect="none", amount="")
ok(not miss["hit"] and left(striking) == 2, "промах зарядов не тратит")

shot = roll(striking, who=gm)
write(striking, shot, "charge:1", who=gm, part_n="4", part_dt=FORCE)
ok(any(a["id"] == "charge:1" for a in shot["addons"]) and left(striking) == 1 and hp() == 60 - 10 - 4, "Мастер бьёт за героя — так же")
write(striking, roll(striking), "charge:1", part_n="3", part_dt=FORCE)
ok(left(striking) == 0 and [a["kind"] for a in asks()] == ["break"], "последний заряд — окно с к20")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(left(striking) == 1 and not asks(), "«Отменить» закрывает и это окно")

# ---------- посох силы и посох увядания ----------
shot = roll(power)
ok(next(a for a in shot["addons"] if a["id"].startswith("charge:"))["n"] == 1, "посох силы: не больше одного")
write(power, shot, "charge:2", part_n="6", part_dt=FORCE)
ok(left(power) == 20 and hp() == 60, "два заряда посоха силы в удар не идут")
write(power, shot, "charge:1", part_n="6", part_dt=FORCE)
ok(left(power) == 19 and hp() == 60 - 10 - 6, "посох силы: −1 заряд, +1к6 силовым полем")


def wither(res):
    write(withering, roll(withering), "charge:1", part_n="11", part_dt="некротический")
    gid = q("SELECT id FROM group_saves WHERE status='open' ORDER BY id DESC")[0]["id"]
    g_ = saves()[-1]
    for act in (res, "apply"):
        gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": act, "row": f"en:{foe}"})
    return g_, json.loads(q("SELECT state FROM combatants WHERE id=?", (foe,))[0]["state"] or "{}").get("marks") or []


g_, marks = wither("fail")
ok(left(withering) == 2 and hp() == 60 - 10 - 11 and g_["ab"] == "con" and g_["dc"] == 15, "посох увядания: урон сразу, у цели — спасбросок ТЕЛ Сл 15")
ok(len(marks) == 1 and marks[0]["rf"] == "dis:ab:str,con dis:sv:str,con" and marks[0]["rounds"] == 600, f"провал — час помехи на Силу и Телосложение: {marks}")
_g, marks = wither("ok")
ok(left(withering) == 1 and not marks, "успех — только урон")

# ---------- посох грома и молний: у каждого свойства свой счёт на день ----------
storm = staff("Посох грома и молний")
used = lambda: json.loads(item(storm)["data"]).get("used") or []
page = lambda who=pl: who.get(f"/character/{torin}").get_data(as_text=True)
shot = roll(storm)
offer = {a["id"]: a for a in shot["addons"] if a["id"].startswith("charge:")}
ok(list(offer) == ["charge:lightning:1", "charge:thunder:1"] and offer["charge:lightning:1"]["dice"] == "2к6" and offer["charge:thunder:1"]["cost"] == "раз в день; цели — спасбросок Телосложения Сл\u00a017 или ошеломление",
   f"молния и гром — две строки: {offer}")
write(storm, shot, "charge:lightning:1", part_n="8", part_dt="электричество")
ok(hp() == 60 - 10 - 8 and used() == ["lightning"] and "Молния" in last(), f"молния: +2к6 электричеством, отметка на вещи: {last()}")
shot = roll(storm)
offer = {a["id"]: a for a in shot["addons"]}
ok(offer["charge:lightning:1"]["why"] == "снова после рассвета" and offer["charge:thunder:1"]["ok"], "молния была, а гром ещё нет")
write(storm, shot, "charge:lightning:1", part_n="8", part_dt="электричество")
ok(hp() == 60 and used() == ["lightning"], "подставить её второй раз нельзя")
write(storm, shot, "charge:thunder:1")
gid = q("SELECT id FROM group_saves WHERE status='open' ORDER BY id DESC")[0]["id"]
g_ = saves()[-1]
for act in ("fail", "apply"):
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": act, "row": f"en:{foe}"})
c = json.loads(q("SELECT state FROM combatants WHERE id=?", (foe,))[0]["state"])["conditions"]
me = next(r_["id"] for r_ in rows if r_["kind"] == "pc")
ok((g_["ab"], g_["dc"]) == ("con", 17) and [(i["key"], i["until"]["who"], i["until"]["when"], i["until"]["skip"]) for i in c] == [("stunned", f"cb:{me}", "end", 1)],
   f"гром: провал — ошеломление до конца следующего хода героя: {c}")
ok(used() == ["lightning", "thunder"], "обе бусины погасли")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(used() == ["lightning"], "«Отменить» удара возвращает гром")

# плашки «Раз в день» на карточке вещи
html = page()
ok(html.count('formaction="/item/%d/daily"' % storm) == 5 and "Молния: уже было, вернуть" in html and "Удар молнии: ещё можно, отметить" in html and "снова на рассвете" in html, "на листе — пять плашек")
ok("Молния: уже было, вернуть" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "и в «Отряде»")
pl.post(f"/item/{storm}/daily", data={"csrf_token": pl.t, "k": "bolt"})
ok(used() == ["lightning", "bolt"] and "Удар молнии — уже было" in q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"], "нажали плашку — отмечено, это в логе")
pl.post(f"/item/{storm}/daily", data={"csrf_token": pl.t, "k": "lightning"})
ok(used() == ["bolt"], "нажали ещё раз — снова можно")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(used() == ["lightning", "bolt"], "и это отменяется")
pl2 = client("pl2", create=False)
ok(pl2.post(f"/item/{storm}/daily", data={"csrf_token": pl2.t, "k": "clap"}).status_code == 403 and pl.post(f"/item/{storm}/daily", data={"csrf_token": pl.t, "k": "x"}).status_code == 400
   and pl.post(f"/item/{striking}/daily", data={"csrf_token": pl.t, "k": "bolt"}).status_code == 400 and used() == ["lightning", "bolt"], "чужой герой, чужое свойство и посох ударов — нет")
ok(MI.daily({"mid": "staff-of-thunder-and-lightning", "unid": True}) == [] and MI.charge_hits({"mid": "staff-of-thunder-and-lightning", "unid": True}) == [], "неопознанный посох молчит")

# рассвет снимает отметки, сумерки — у клинка Ахерона
blade = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Клинок Ахерона', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"mid": "acheron-blade", "srd": "longsword", "used": ["temp"]}), A.now()))
ends = lambda: (used(), json.loads(item(blade)["data"])["used"])
clock = lambda **more: gm.post(f"/campaign/{cid}/time", data=dict({"csrf_token": gm.t}, **more))
clock(action="set", year="1", month="0", day="1", time="12:00")
clock(action="add", minutes="300")
ok(ends() == (["lightning", "bolt"], ["temp"]), "до 17:00 ничего не вернулось")
clock(action="add", minutes="120")
ok(ends() == (["lightning", "bolt"], []), "в сумерки — клинок Ахерона, посох ждёт рассвета")
clock(action="add", minutes="720")
ok(ends() == ([], []), "рассвет: посох снова готов")
x("DELETE FROM items WHERE id = ?", (blade,))

# ---------- последний заряд: что решает к20 ----------
def last_one(iid, v):
    """Потратить последний заряд ударом и записать к20 → (вопрос окна, строка лога)."""
    x("UPDATE item_prompts SET status = 'done'")
    x("UPDATE items SET data = json_set(data, '$.charges', 1) WHERE id = ?", (iid,))
    write(iid, roll(iid), "charge:1", part_n="3", part_dt=FORCE)
    ask = next(p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "itemp")
    pl.post(ask["url"], data={"csrf_token": pl.t, "value": v})
    return ask["text"], q("SELECT text FROM log_entries ORDER BY id DESC")[0]["text"]


text, line = last_one(striking, "7")
ok("на «1» посох становится обычным немагическим боевым посохом" in text and "предмет цел" in line and item(striking), "окно говорит словами книги; 7 — посох цел")
text, line = last_one(striking, "1")
it = item(striking)
d = json.loads(it["data"])
ok(it["name"] == "Боевой посох" and d["equipped"] and d["damage"] == "1к6" and not d["magic"] and not d["magic_bonus"] and not d["attunement"]
   and "charges_max" not in d and "mid" not in d, f"посох ударов на 1 — обычный боевой посох в руках: {it['name']}")
ok("становится обычным боевым посохом" in line and pl.get(f"/character/{torin}").status_code == 200, f"и это в логе: {line}")
ok(not any(a["id"].startswith("charge:") for a in roll(striking)["addons"]), "зарядов в удар у него больше нет")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(item(striking)["name"] == "Посох ударов" and json.loads(item(striking)["data"])["magic_bonus"] == 3, "«Отменить» возвращает магический посох")
text, line = last_one(power, "20")
ask = next(p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "itemp")
ok(ask["kind"] == "recharge" and "1к8+2" in ask["text"], "посох силы на 20 возвращает 1к8+2 — окно просит вписать")
pl.post(ask["url"], data={"csrf_token": pl.t, "value": "6"})
ok(left(power) == 6, "вписали — заряды вернулись")
last_one(power, "1")
it, d = item(power), json.loads(item(power)["data"])
ok(it["name"] == "Посох силы" and d["magic_bonus"] == 2 and d["attuned"] and not d["ac_bonus"] and not d["save_bonus"] and "spell_atk" not in d and "charges_max" not in d,
   "посох силы на 1: остаётся только +2 к атаке и урону")
healing = staff("Посох лечения", charges=1)
pl.post(f"/item/{healing}/charge", data={"csrf_token": pl.t, "d": "-1"})
ask = next(p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "itemp")
pl.post(ask["url"], data={"csrf_token": pl.t, "value": "1"})
ok("исчезает во вспышке света" in ask["text"] and item(healing) is None, "посох лечения на 1 пропадает, как и раньше")

print("ALL OK")
