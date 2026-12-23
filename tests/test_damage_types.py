"""Раздел 23: несколько видов урона и сопротивления каждой цели (1.10), «Оглушить, а не убить» (1.30)."""
import json
import os

from common import *
import seed  # noqa: F401

from turntables import combat_rules as CR

calc = {"fx": {"resist": ["яд (Дварф)", "в ярости — дробящий, колющий, рубящий (Ярость)", "одна стихия по выбору (камень преобразования)"]}}
d = CR.pc_defenses(calc)
ok(d["res"]["all"] == {"poison"}, "сопротивления героя: из расы; «в ярости» и «по выбору» — не постоянно")
ok(CR.pc_defenses(calc, raging=True)["res"]["all"] == {"poison", "slash", "pierce", "bludg"}, "в «Ярости» — дробящий, колющий, рубящий")
ok(CR.pc_defenses({}, {"petrified"})["res"]["all"] == set(CR.DTYPE_RU), "окаменение — сопротивление всему")

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"},
                                                                {"enemy_pick": "Умертвие", "enemy_count": "1", "hp_mode": "std"}])})
E = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
ok(set(E) == {"Гоблин", "Скелет", "Умертвие"}, "в бою гоблин, скелет и умертвие")
hp = lambda n: q("SELECT hp FROM combatants WHERE id=?", (E[n],))[0]["hp"]
last = lambda: q("SELECT text FROM log_entries WHERE kind='action' ORDER BY id DESC")[0]["text"]
gm_last = lambda: next(r["text"] for r in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC") if "Расчёт урона" in r["text"])


def act(c, actor, target, **kw):
    d = {"csrf_token": c.t, "actor": actor, "type": "attack", "econ": "free", "effect": "damage", "target": target}
    d.update(kw)
    return c.post(f"/campaign/{cid}/action", data=d)


h0 = hp("Гоблин")
act(pl, f"pc:{torin}", f"en:{E['Гоблин']}", amount="2", dtype="рубящий", part_n="3", part_dt="излучение")
ok(hp("Гоблин") == h0 - 5 and "рубящий, излучение" in last(), "урон из двух частей складывается; в логе оба вида")
h0 = hp("Скелет")
act(gm, f"pc:{torin}", f"en:{E['Скелет']}", amount="4", dtype="дробящий", part_n="6", part_dt="яд")
ok(hp("Скелет") == h0 - 8, "скелет: дробящий ×2 (уязвимость), яд — иммунитет")
ok("4 дробящего ×2 = 8 + 6 ядом иммунитет = 0 = 8" in gm_last(), f"Мастер видит расчёт по цели: {gm_last()}")
h0 = hp("Умертвие")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", amount="9", dtype="рубящий")
ok(hp("Умертвие") == h0 - 4, "умертвие: рубящий от немагического оружия — сопротивление (½ вниз)")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", type="spell", amount="7", dtype="некротический")
ok(hp("Умертвие") == h0 - 4 - 3, "некротический — сопротивление")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", amount="9", dtype="рубящий", hitmod="n")
ok(hp("Умертвие") == h0 - 7 - 9, "«без защит» — число не пересчитывается")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", amount="3", dtype="рубящий", hitmod="r")
ok(hp("Умертвие") == h0 - 19, "защита выбрана вручную — как раньше: число вписано уже с её учётом")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", amount="9", dtype="рубящий", **{f"amt_en:{E['Умертвие']}": "2"})
ok(hp("Умертвие") == h0 - 21, "число у цели — поправка Мастера, без пересчёта")

# магическое оружие проходит «немагическую» защиту
blade = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Меч +1', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "damage": "1к8", "dtype": "рубящий", "magic": True, "magic_bonus": 1}, ensure_ascii=False), A.now()))
h0 = hp("Умертвие")
act(gm, f"pc:{torin}", f"en:{E['Умертвие']}", amount="6", dtype="рубящий", src_sel=f"src-weapon={blade}")
ok(hp("Умертвие") == h0 - 6, "магическое оружие: полный урон")

# герой-дварф: сопротивление яду; Мастер видит предпросмотр
h0 = q("SELECT data FROM character_state WHERE character_id=?", (torin,))
j = gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "actor": f"en:{E['Гоблин']}", "type": "attack", "amount": "10",
                                                      "dtype": "яд", "target": [f"pc:{torin}", f"pc:{elara}"]}).get_json()
ok(j["rows"][f"pc:{torin}"]["total"] == 5 and j["rows"][f"pc:{torin}"]["changed"] and j["rows"][f"pc:{elara}"]["total"] == 10,
   "предпросмотр: дварфу яд вдвое меньше, эльфийке — полностью")
ok(pl.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": pl.t, "amount": "1", "target": f"pc:{torin}"}).status_code in (302, 403),
   "предпросмотр защит — только Мастеру")
j = gm.post(f"/campaign/{cid}/damage/preview", data={"csrf_token": gm.t, "type": "other", "amount": "10", "dtype": "огонь, яд", "target": f"pc:{torin}"}).get_json()
ok("разделите урон" in j["rows"][f"pc:{torin}"]["text"], "одно число на два вида с разной защитой — подсказка разделить")

# «Оглушить, а не убить»
gob = E["Гоблин"]
act(pl, f"pc:{torin}", f"en:{gob}", amount="50", dtype="дробящий", ko="1")
row = q("SELECT * FROM combatants WHERE id=?", (gob,))[0]
st = json.loads(row["state"])
ok(row["hp"] == 0 and json.loads(row["defeated"])["k"] == "ko" and any(c["key"] == "unconscious" for c in st["conditions"]),
   "гоблин оглушён: 0 хитов, без сознания, финал — «оглушён»")
recent = [r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT 6")]
ok("Гоблин оглушён" in recent and "Гоблин повержен" not in recent, "в логе — «оглушён»")
html = gm.get(f"/campaign/{cid}/combat").get_data(as_text=True)
ok(re.search(r'class="ko-mark"[^>]*><svg[^>]*><use href="[^"]*#u-ko"></use></svg> оглушён', pl.get(f"/campaign/{cid}/combat").get_data(as_text=True)), "в таблице боя у игроков — «оглушён» со значком")
# оглушённый — свой вид строки: приглушена, без перечёркивания (класс knocked); у Мастера пометка у имени, на ТВ — «оглушён» вместо черепа
gob_tr = lambda h: re.search(r'<tr class="([^"]*)"[^>]*>\s*<td class="turn-mark">(?:(?!</td>).)*</td>\s*<td class="who"[^>]*>(?:<a[^>]*>)?Гоблин', h, re.S)
m = gob_tr(html)
ok(m and "knocked" in m.group(1), f"у Мастера строка оглушённого — со своим видом (knocked): {m and m.group(1)}")
ok(re.search(r'Гоблин(?:</a>)?\s*<span class="kind-tag">враг</span>\s*<span class="ko-mark"', html), "у Мастера «оглушён» — рядом с именем")
m = gob_tr(pl.get(f"/campaign/{cid}/combat").get_data(as_text=True))
ok(m and "knocked" in m.group(1), f"у игроков строка оглушённого — со своим видом (knocked): {m and m.group(1)}")
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    tvr = {r_["name"]: r_ for r_ in A.tv_combat(cid)["rows"]}
ok(tvr["Гоблин"]["knocked"] and not tvr["Скелет"]["knocked"], "телевизору: гоблин оглушён, скелет — нет")
tvb = open(os.path.join(os.path.dirname(A.__file__), "templates", "_tv_body.html"), encoding="utf-8").read()
ok("{% if r.knocked %}<span class=\"ko-mark\"" in tvb and "{{ ' knocked' if r.knocked }}" in tvb, "на ТВ у оглушённого — «оглушён» вместо черепа и свой вид строки")
css = open(os.path.join(os.path.dirname(A.__file__), "static", "fx-final.css"), encoding="utf-8").read()
ok(".fallen.knocked .who, .fallen.knocked .tv-cb-name { text-decoration: none; }" in css and "background-image: none" in css, "оглушённый не перечёркнут и без штриховки")
act(gm, f"en:{E['Скелет']}", f"pc:{elara}", amount="500", dtype="колющий", ko="1")
st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (elara,))[0]["data"])
ok(st["hp"] == 0 and st["death"] == {"s": 3, "f": 0} and any(c["key"] == "unconscious" for c in st["conditions"]),
   "героиня оглушена: без сознания и стабильна (без спасбросков от смерти)")
act(gm, f"en:{E['Скелет']}", f"pc:{torin}", amount="500", dtype="колющий", ko="1", thrown="1")
st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(st["hp"] == 0 and st["death"]["s"] == 0, "метнул — дальнобойная атака: оглушить нельзя, обычные спасброски от смерти")
ok(st["death"]["f"] == 3 and q("SELECT status FROM characters WHERE id=?", (torin,))[0]["status"] == "dead",
   "500 урона без «оглушить» — мгновенная смерть, герой погиб")
x("UPDATE characters SET status='alive' WHERE id=?", (torin,))
html = gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True)
ok("Оглушить, а не убить" in html and "dmg-part-add" in html and "damage.js" in html, "в форме — «оглушить» и «+ ещё вид урона»")

# «Оглушить» — только рукопашный удар до 0 хитов (1.30): у дальнобойного оружия сервер не оглушает и без окна броска;
# форма знает хиты целей, видимых этому человеку (игрок — героев, Мастер — всех), и признак дальнобойного оружия
bow = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Короткий лук', 'weapon', 1, 2, ?, 0, ?)",
        (elara, json.dumps({"equipped": True, "damage": "1к6", "dtype": "колющий", "ranged": True, "range": "80/320"}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "add_ref", "ref": f"pc:{torin}"})
st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
st.update(hp=5, death={"s": 0, "f": 0}, conditions=[])
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(st), torin))
act(gm, f"pc:{elara}", f"pc:{torin}", amount="40", dtype="колющий", ko="1", src_sel=f"src-weapon={bow}")
st = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (torin,))[0]["data"])
ok(st["hp"] == 0 and st["death"]["s"] == 0, "выстрел из лука: оглушить нельзя, даже без окна броска атаки")
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps({"hp": None}), elara))      # Элару подняли
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok(f'data-ranged="1"' in html and 'id="ko-row"' in html and "Если этот удар доведёт до 0 хитов" in html, "в форме — признак лука и пояснение, когда это сработает")
kohp = json.loads(re.search(r"var HP = (\{.*?\}), atk", html).group(1))
ok(f"pc:{torin}" in kohp and f"en:{gob}" not in kohp, f"игрок знает хиты героя, но не врага: {kohp}")
kohp = json.loads(re.search(r"var HP = (\{.*?\}), atk", gm.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)).group(1))
ok(f"en:{E['Умертвие']}" in kohp, "Мастер знает хиты всех")
print("ALL OK")
