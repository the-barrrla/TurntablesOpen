"""Свои числа героя: вписанное поверх расчёта, «по правилам» рядом,
у игрока — «не по правилам» Мастеру, у Мастера — уже решено; лист, проверки, объяснения, редактор."""
import json

from common import *
import seed  # noqa: F401
seed.free_sheets()        # здесь проверяют другое: игрок правит своего героя сам

from turntables import dnd_data as D

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
ok(q("SELECT owner_id FROM characters WHERE id=?", (torin,))[0]["owner_id"], "у Торина есть игрок")
sheet = lambda chid: json.loads(q("SELECT data FROM characters WHERE id=?", (chid,))[0]["data"])  # noqa: E731
pend = lambda: q("SELECT * FROM rulings WHERE status='pending' ORDER BY id")  # noqa: E731


owner = q("SELECT owner_id FROM characters WHERE id=?", (torin,))[0]["owner_id"]


def save(c, chid, name, data, **kw):
    return c.post(f"/character/{chid}/edit", data=dict({"csrf_token": c.t, "name": name, "campaign_id": cid, "owner_id": owner,
                                                        "data": json.dumps(data, ensure_ascii=False)}, **kw))


# ---- расчёт
base = {"race": "human", "class": "wizard", "level": 3,
        "abilities_base": {"str": 8, "dex": 14, "con": 12, "int": 16, "wis": 13, "cha": 10}}
c0 = D.compute(base)
ok(c0["own"] == {} and c0["speed"] == 30 and c0["initiative"] == "+2", "без своих чисел — всё по правилам")
c1 = D.compute(dict(base, own_nums={"speed": "35", "init": "+5", "sk:perception": "+7", "sv:con": "+4", "dv": "60 фт.",
                                    "spell_dc": "15", "spell_atk": "−1", "passive": "", "junk": 3, "sk:nope": 1}))
ok(c1["speed"] == 35 and c1["initiative"] == "+5" and c1["darkvision"] == 60 and c1["spell"]["dc"] == 15
   and c1["spell"]["attack"] == D.fmt_mod(-1), f"свои числа поверх расчёта ({c1['speed']}, {c1['initiative']}, {c1['spell']})")
ok(c1["passive"] == 17, "пассивное Восприятие идёт за своим навыком Восприятия (10 + 7)")
ok(next(s for s in c1["saves"] if s["id"] == "con")["bonus_n"] == 4 and c1["con_save_n"] == 4, "спасбросок Телосложения и концентрация — своё")
ok(set(c1["own"]) == {"speed", "init", "sk:perception", "sv:con", "dv", "spell_dc", "spell_atk"}, f"мусор отброшен ({set(c1['own'])})")
ok(c1["own"]["speed"]["auto_text"] == "30 фт." and c1["own"]["dv"]["auto_text"] == "нет" and c1["own"]["init"]["auto"] == 2,
   "«по правилам» сохранено рядом")
ok(D.clean_own_nums({"speed": "999", "init": "-50"}) == {"speed": 200, "init": -10}, "числа в своих границах")
fighter = D.compute({"race": "human", "class": "fighter", "level": 1, "own_nums": {"spell_dc": 14}})
ok(fighter["spell"] is None and "spell_dc" not in fighter["own"], "у незаклинателя своё Сл не к чему приложить")

# ---- числа «по правилам» для редактора
j = gm.post("/character/own-auto", data={"csrf_token": gm.t, "data": json.dumps(dict(base, own_nums={"speed": 40}))}).get_json()
ok(j["auto"]["speed"] == "30 фт." and j["auto"]["init"] == "+2" and j["auto"]["sk:perception"] == "+1" and j["caster"],
   f"редактор: числа по правилам без своих ({j['auto']['speed']})")
ok(gm.post("/character/own-auto", data={"csrf_token": gm.t, "data": json.dumps({"class": "fighter"})}).get_json()["caster"] is False,
   "у незаклинателя поля заклинаний выключены")

# ---- Мастер вписал — решено, в листе помечено
t0 = sheet(torin)
r = save(gm, torin, "Торин", dict(t0, own_nums={"speed": "35", "sk:athletics": "+9"}))
ok(r.status_code == 302 and sheet(torin)["own_nums"] == {"speed": 35, "sk:athletics": 9}, "Мастер: свои числа сохранены числами")
allow = q("SELECT text FROM rule_allowances WHERE character_id=?", (torin,))
ok(len(allow) == 1 and allow[0]["text"].startswith("Свои числа вместо расчёта: ") and "Скорость 35 фт." in allow[0]["text"],
   "вписанное Мастером — разрешение героя (хоумрул)")
ok(not pend(), "вопроса Мастеру нет")
view = gm.get(f"/character/{torin}").get_data(as_text=True)
ok("xv-own" in view and "Вписано в лист" in view, "в листе своё число помечено, объяснение «вписано / по правилам»")
i = view.find("Свои числа вместо расчёта")
ok(view.count("Свои числа вместо расчёта") == 1 and "Разрешено Мастером" in view[max(0, i - 600):i],
   "в листе — только среди «Разрешено Мастером» (можно отозвать), в чеке готовности нет")
ok("Своё число +9 вместо" in view, "навык: строка-поправка в разборе проверки")
pv = pl.get(f"/character/{torin}").get_data(as_text=True)
i = pv.find("Свои числа вместо расчёта")
ok(pv.count("Свои числа вместо расчёта") == 1 and "Разрешено Мастером" in pv[max(0, i - 600):i],
   "игрок видит числа Мастера среди разрешённого, а не как «не по правилам»")
save(gm, torin, "Торин", dict(t0, own_nums={"speed": "40"}))
allow = q("SELECT text FROM rule_allowances WHERE character_id=?", (torin,))
ok(len(allow) == 1 and "Скорость 40 фт." in allow[0]["text"] and "Атлетика" not in allow[0]["text"], "новое решение Мастера заменило прежнее")

# ---- игрок вписал — вопрос Мастеру
t1 = sheet(torin)
r = save(pl, torin, "Торин", dict(t1, own_nums={"speed": "40", "init": "+6"}))
page = r.get_data(as_text=True)
ok(r.status_code == 200 and "Инициатива +6" in page and 'name="rules_ack"' in page, "игрок: своё число — плашка «Не по правилам»")
r = save(pl, torin, "Торин", dict(t1, own_nums={"speed": "40", "init": "+6"}), rules_ack="1")
p = pend()
ok(r.status_code == 302 and len(p) == 1 and "Инициатива +6" in p[0]["items"], "отправлено Мастеру")
r = save(pl, torin, "Торин", dict(sheet(torin), own_nums={"speed": "40", "init": "+6"}))
ok(r.status_code == 302, "та же правка снова — не спрашивается")
r = save(pl, torin, "Торин", dict(sheet(torin), own_nums={"speed": "40"}))
ok(r.status_code == 302 and sheet(torin)["own_nums"] == {"speed": 40}, "«↺ по правилам» (пустое поле) — без вопросов")

# ---- редактор
ed = gm.get(f"/character/{torin}/edit").get_data(as_text=True)
ok('id="sec-own"' in ed and "Свои числа" in ed and "own-auto" in ed and "Вписанное Мастером считается решённым" in ed,
   "в редакторе раздел «Свои числа»")
ok("Вписанное игроком Мастер подтверждает" in pl.get(f"/character/{torin}/edit").get_data(as_text=True), "у игрока — своя подсказка")

# ---- загрузка из LSS: скорость не как у сайта — своим числом (как хиты и КД)
from turntables import lss_import as L  # noqa: E402

lss = json.dumps({"tags": [], "jsonType": "character", "version": "2", "data": json.dumps({
    "name": {"value": "Бег"}, "info": {"charClass": {"value": "Воин"}, "level": {"value": 1}, "race": {"value": "Человек"}},
    "stats": {a: {"score": 12} for a in ("str", "dex", "con", "int", "wis", "cha")}, "skills": {},
    "vitality": {"speed": {"value": "40 фт."}}, "text": {}}, ensure_ascii=False)}, ensure_ascii=False)
res = L.build(L.read_file(lss)[0], A.clean_character_data)
ok(res["data"].get("own_nums") == {"speed": 40} and D.compute(A.clean_character_data(res["data"]))["speed"] == 40,
   f"LSS: скорость 40 при расчёте 30 — своё число героя ({res['data'].get('own_nums')})")
ok(any("записано 40 своим числом" in t for t in res["report"]["differs"]), "в отчёте загрузки — «записано своим числом»")

print("ALL OK")
