"""Свои таблицы осложнений в погоне (turntables/chase_tables.py): пометка «Для погони», выбор местности при старте и по ходу,
своя кость, бросок из действия строки (окно у игрока, урон и состояние — по «Применить»), кнопка действия Мастеру; погоня помнит
таблицу, с которой началась; то же на поле; игрокам — только название и текст."""
import json
import sqlite3

from vtt_util import *
import seed  # noqa: F401
from turntables import chase_tables as CT, chase_rules as CR, random_tables as RT, random_tables_data as RD, vtt_chase as VC

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
T = {"csrf_token": gm.t}
last = lambda t: q(f"SELECT * FROM {t} ORDER BY id DESC LIMIT 1")[0]


def hero(i):
    with A.app.test_request_context():
        return A.load_char_state(i)


def save(rows, tid=None, **kw):
    lo, hi, text, act, param = map(list, zip(*rows))
    data = dict(T, name="Осложнения погони: порт", die="12", cat="", note="", chase="1", lo=lo, hi=hi, text=text, act=act, param=param,
                pcond=["prone"] * len(lo), pact=["other"] * len(lo))
    data.update(kw)
    r = gm.post(f"/campaign/{cid}/tables/" + (f"{tid}/edit" if tid else "new"), data={k: v for k, v in data.items() if v is not None}, follow_redirects=True)
    return tid or last("random_tables")["id"], r.get_data(as_text=True)


# ---------- столбец у прежних баз: копии встроенных таблиц погони сразу «Для погони» ----------
old = sqlite3.connect(":memory:"); old.row_factory = sqlite3.Row
old.execute("CREATE TABLE random_tables (id INTEGER PRIMARY KEY, name TEXT, die INTEGER, cat TEXT, note TEXT, rows TEXT, src TEXT, created_at TEXT, updated_at TEXT)")
old.executemany("INSERT INTO random_tables (name, die, src) VALUES (?, 20, ?)", [("Город (своя)", "chase-city"), ("Слухи", "")])
RT.upgrade(old); RT.upgrade(old)
ok([r["chase"] for r in old.execute("SELECT chase FROM random_tables ORDER BY id")] == [1, 0], "прежняя копия «Осложнений погони» сразу в выборе местности, остальные — нет")
ok([CT.title(n) for n in ("Осложнения погони: порт", "Погоня — крыши", "Подземелье", "Погоня")] == ["Порт", "Крыши", "Подземелье", "Погоня"], "название местности — без «Осложнения погони»")

# ---------- встроенные таблицы: бросок из действия, а не из слов ----------
ok(all(len(RD.CHASE_ACTS[k]) == len(VC.COMPLICATIONS[k]) and len(set(v)) == len(v) for k, v in VC.COMPLICATIONS.items()), "у каждой строки своё действие")
g = CT.row({"terrain": "city"}, 5)
ok(g["act"]["ab"] == "dex" and g["at"] == 5 and CT.row({"terrain": "city"}, 11) is None and CT.die({"terrain": "city"}) == 20, "город: 5 — спасбросок Ловкости, 11 — без осложнений")
ok(CT.row({"terrain": "wild", "nums": {"chase_comp": 20}}, 20)["at"] == 10, "своё число «осложнение на к20» — строки поделены поровну, кнопка знает строку таблицы")

# ---------- пометка в редакторе ----------
ROWS = [("1", "2", "Рыбья чешуя под ногами, легко растянуться.", "save", "Ловкость 25; 2к6 дробящий; сбитый с ног"),
        ("3", "", "Грузчики тащат ящики.", "check", "Сила (Атлетика) или Ловкость (Акробатика); Сл 13"),
        ("4", "", "Чайки лезут в лицо.", "attack", "+3; 1к4 колющий"),
        ("5", "", "Доска прогнулась: спасбросок Ловкости Сл 11.", "", ""),
        ("6", "", "Без осложнений: повезло.", "", ""),
        ("7", "", "С крюка сорвался бочонок с монетами.", "loot", "5 зм")]
ok('name="chase" value="1" checked' in gm.get(f"/campaign/{cid}/tables/new?chase=1").get_data(as_text=True)
   and 'name="chase" value="1">' in gm.get(f"/campaign/{cid}/tables/new").get_data(as_text=True), "«Своя таблица осложнений» — пометка уже стоит, у обычной новой — нет")
tid, h = save(ROWS)
K = f"t:{tid}"
ok(last("random_tables")["chase"] == 1 and "Без осложнений: 8–12." in h and "Ни в одну строку" not in h and "Для погони" in h, "таблица «Для погони»: числа без строки — без осложнений, это не ошибка")
usual, h = save([("1", "", "Слух", "", "")], name="Слухи", chase=None)
ok(last("random_tables")["chase"] == 0 and "Ни в одну строку не попадают" in h, "у обычной таблицы — прежняя подсказка")
gm.post(f"/campaign/{cid}/tables/chase-city/copy", data=T)
ok(last("random_tables")["chase"] == 1, "копия «Осложнений погони» — сразу для погони")
gm.post(f"/campaign/{cid}/tables/{last('random_tables')['id']}/delete", data=T)
ok(", для погони" in gm.get(f"/campaign/{cid}/tables").get_data(as_text=True), "в списке таблиц пометка видна")
R_ = gm.get("/ref/rules/chase?frag=1").get_data(as_text=True)
ok("Таблицы осложнений" in R_ and f"/tables/{tid}" in R_ and "Таблицы осложнений" not in pl.get("/ref/rules/chase?frag=1").get_data(as_text=True), "на ширме, в «Погоне», — ссылки на таблицы, только Мастеру")

# ---------- погоня без поля ----------
chase = lambda: next((json.loads(r["data"]) for r in q("SELECT data FROM chases WHERE campaign_id=?", (cid,))), None)
go = lambda act, **f: gm.post(f"/campaign/{cid}/chase", data=dict(T, action=act, **f), follow_redirects=True).get_data(as_text=True)
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
START = {"pc": [str(torin), str(elara)], f"side_pc_{torin}": "pursuer", f"side_pc_{elara}": "pursuer", "foe_name": ["Гоблин"], "foe_ref": [""],
         "foe_count": ["1"], "foe_side": ["quarry"], "foe_pos": [""], "gap": "60"}
h = party()
ok(f'<option value="{K}">Порт (к12)</option>' in h and f'value="t:{usual}"' not in h, "в «Местности» — таблица «Для погони» с её костью, обычной нет")
ok("больше нет" in go("start", terrain="t:9999", **START) and chase() is None, "таблицу удалили, пока окно было открыто, — отказ с объяснением")
go("start", terrain=K, **START)
t_, e_, g_ = (next(r["id"] for r in chase()["runners"] if r["name"] == n) for n in ("Торин", "Элара", "Гоблин"))
ok(chase()["terrain"] == K and chase()["table"]["die"] == 12 and "раунд 1 · Порт" in party() and "раунд 1 · Порт" in party(pl), "погоня началась в порту")
ok('max="12"' in party() and "по таблице «Порт»" in party() and "по таблице «Порт»" not in party(pl), "у Мастера — к12 и подсказка про таблицу")
ok("от 1 до 12" in go("comp", id=str(g_), roll="13") and chase()["last"] is None, "13 на к12 — отказ")

go("trouble", id=str(t_), roll="2")
L, gs = chase()["last"], json.loads(last("group_saves")["data"])
ok(L["asked"] == "спасбросок Ловкости" and L["die"] == 12 and L["gs"] == last("group_saves")["id"] and "do" not in L, "в тексте нет слова «спасбросок», а окно открылось: бросок — из действия строки")
ok((gs["ab"], gs["dc"], gs["cond"], gs["parts"], gs["need"]) == ("dex", 25, "prone", [], [{"dice": "2к6", "dt": "bludg"}]), "в спасброске — Сл, состояние и урон, который ещё не бросали")
ok(any(p["type"] == "gsave" for p in pl.get("/live").get_json()["prompts"]), "у игрока — окно спасброска")
h = party()
ok("Дробящий урон, 2к6" in h and 'name="need_0"' in h and "к12: 2" in h, "поле урона — рядом с «Применить»")
G = f"/gsave/{L['gs']}/"
pl.post(G + "roll", data={"csrf_token": pl.t, "row": f"pc:{torin}", "d1": "3"})
r = gm.post(G + "gm", data=dict(T, action="apply"), follow_redirects=True).get_data(as_text=True)
ok("впишите выпавший урон" in r and last("group_saves")["status"] == "open" and json.loads(last("group_saves")["data"])["need"], "провал без вписанного урона — «Применить» просит число, спасбросок открыт")
hp0 = hero(torin).get("hp")
gm.post(G + "gm", data=dict(T, action="apply", need_0="7"))
st = hero(torin)
ok(last("group_saves")["status"] == "applied" and any(c["key"] == "prone" for c in st["conditions"]) and "7" in q("SELECT text FROM log_entries WHERE text LIKE '%Осложнение погони: Торин — спасбросок%' ORDER BY id DESC LIMIT 1")[0]["text"], "«Применить» — урон и «сбит с ног» разом")
ok(st.get("hp") != hp0, f"хиты: было {hp0}, стало {st.get('hp')}")
go("trouble", id=str(t_), roll="1")
G = f"/gsave/{chase()['last']['gs']}/"
gm.post(G + "gm", data=dict(T, action="ok", row=f"pc:{torin}")); gm.post(G + "gm", data=dict(T, action="apply"))
ok(last("group_saves")["status"] == "applied" and hero(torin).get("hp") == st.get("hp"), "все устояли — урон вписывать не нужно")

go("trouble", id=str(e_), roll="3")
rq = last("roll_requests")
ok(rq["dc"] == 13 and rq["label"] in ("Атлетика", "Акробатика") and chase()["last"]["asked"] == rq["label"], "проверка из действия — лучший навык героини")
go("trouble", id=str(e_), roll="4")
L = chase()["last"]
ok("asked" not in L and L["do"] == {"key": str(tid), "at": 4, "who": f"pc:{elara}", "text": "Атака +3, урон 1к4 колющий"}, "атака — кнопкой у Мастера, сразу на строке и с целью")
ok(f'data-rtable="{tid}" data-roll="4" data-who="pc:{elara}"' in party() and "Атака +3" not in party(pl) and "data-rtable" not in party(pl).split('id="chase"')[1].split("chase-last")[1][:600], "игроку — только текст")
go("trouble", id=str(g_), roll="4")
ok("do" not in chase()["last"], "у существа без карточки цели нет — и кнопки нет")
go("trouble", id=str(g_), roll="7")
ok(chase()["last"]["do"]["text"].startswith("В добычу"), "«в добычу» цели не нужно — кнопка есть")
n = last("group_saves")["id"]
go("trouble", id=str(t_), roll="5")
ok(chase()["last"]["asked"] == "спасбросок Ловкости" and json.loads(last("group_saves")["data"])["dc"] == 11 and last("group_saves")["id"] > n, "строка без действия — бросок по-прежнему ищется в тексте")
go("trouble", id=str(t_), roll="6"); six = chase()["last"]["text"]
go("trouble", id=str(t_), roll="12")
ok(six == chase()["last"]["text"] == CR.NONE, "«Без осложнений…» и число без строки — осложнения нет")

# ---------- таблицу правят и удаляют посреди погони ----------
save([("1", "12", "Всё новое.", "", "")], tid, name="Осложнения погони: верфь")
go("trouble", id=str(e_), roll="4")
ok(chase()["last"]["text"].startswith("Чайки") and "do" not in chase()["last"] and "· Порт" in party(), "идущая погоня помнит свою таблицу; кнопки нет: в таблице на этом месте уже другое")
go("terrain", terrain="wild")
ok(chase()["terrain"] == "wild" and not chase()["table"] and "раунд 1 · Дикая местность" in party(), "местность сменилась на встроенную")
go("terrain", terrain=K)
ok(chase()["table"]["name"] == "Верфь" and chase()["table"]["rows"][0]["text"] == "Всё новое.", "сменили обратно — взята новая таблица")
gm.post(f"/campaign/{cid}/tables/{tid}/delete", data=T)
ok(f'<option value="{K}" selected>Верфь (к12)</option>' in party() and "Всё новое" in (go("trouble", id=str(e_), roll="4") and chase()["last"]["text"]), "таблицу удалили — погоня идёт дальше")
ok("больше нет" in go("terrain", terrain="t:9999") and chase()["terrain"] == K, "сменить на несуществующую нельзя")
go("end")
ok(K not in party(), "после погони удалённой таблицы в списке нет")

# ---------- поле ----------
tid, _ = save(ROWS); K = f"t:{tid}"
mid = new_field(gm, cid, "Причал", w=1400, h=980, name="Причал 20x14.png", publish=True)
C = f"/map/{mid}/chase"
(ht,) = add(gm, mid, [["pc", torin]], x=175, y=175); (gt,) = add(gm, mid, [["mon", "srd:goblin", 1]], x=420, y=175)
F = lambda c=gm: state(c, mid).get_json()["field"]
ok([t["name"] for t in F()["chase_own"]] == ["Порт"] and "chase_own" not in F(pl), "поле: свои таблицы — в списке у Мастера, игрокам не уходят")
ok(P(gm, C, action="start", ids=json.dumps([ht, gt]), quarry=json.dumps([gt]), terrain="t:9999").status_code == 409, "поле: несуществующая таблица — отказ")
J(gm, C, action="start", ids=json.dumps([ht, gt]), quarry=json.dumps([gt]), terrain=K)
ok(F()["chase"]["terrain_name"] == "Порт" and F()["chase"]["die"] == 12 and F(pl)["chase"]["terrain_name"] == "Порт", "поле: погоня в порту")
j = J(gm, C, action="comp", id="2", to="1", roll="2")
ok("У игрока окно: спасбросок Ловкости" in j["note"] and F()["chase"]["last"]["gs"] == last("group_saves")["id"] and P(gm, C, action="comp", id="2", to="1", roll="13").status_code == 400, "поле: спасбросок с уроном и состоянием, к12")
J(gm, C, action="comp", id="2", to="1", roll="4")
raw = text_of(state(pl, mid))
ok(F()["chase"]["last"]["do"]["who"] == f"pc:{torin}" and set(F(pl)["chase"]["last"]) == {"who", "text", "n"} and "Грузчики" not in raw and "1к4" not in raw, "поле: кнопка — Мастеру; строки таблицы игрокам не уходят")
J(gm, C, action="terrain", terrain="city")
ok(F()["chase"]["terrain_name"] == "Город" and F()["chase"]["die"] == 20 and P(gm, C, action="terrain", terrain="лес").status_code == 409, "поле: обратно в город")
J(gm, C, action="end")
print("ALL OK")
