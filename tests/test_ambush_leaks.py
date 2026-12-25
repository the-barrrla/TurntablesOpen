"""Засада: враги, чьи фишки Мастер спрятал на поле, не должны доставаться игрокам и телевизору окольными путями.
Таблицу боя и поле проверяет test_vtt_combat.py; здесь — соседние места из охоты за багами: окно «Действие» и его данные
в приложении игрока, окно «Превращение» (LK-02); бой в приложении игрока (LK-03); строка лога «Инициатива: …» (LK-04)."""
import re
from vtt_util import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
if not q("SELECT players_act FROM campaigns WHERE id = ?", (cid,))[0]["players_act"]:
    gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
h1, h2 = add(gm, mid, [["pc", torin], ["pc", elara]], x=140, y=175)
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=280)
(o1,) = add(gm, mid, [["mon", "srd:ogre", 1]], x=490, y=350)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2, o1]), hidden="1")        # засада: Гоблин 2 и Огр спрятаны
ok(J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2, o1]))["ok"], "бой начат с поля: двое героев, гоблин на виду, гоблин и огр в засаде")
rows = {r["name"]: r for r in q("SELECT * FROM combatants ORDER BY position")}
SEEN, HID = f"en:{rows['Гоблин 1']['id']}", (f"en:{rows['Гоблин 2']['id']}", f"en:{rows['Огр']['id']}")
NAMES = ("Гоблин 2", "Огр")
page = lambda c, url: c.get(url).get_data(as_text=True)      # noqa: E731


def named(text):
    return [n for n in NAMES if n in text]


def keys(text):
    return [k for k in HID if re.search(rf'"{k}"', text)]


ok(not named(page(pl2, f"/campaign/{cid}/combat")) and len(named(page(gm, f"/campaign/{cid}/combat"))) == 2,
   "в таблице боя спрятанных видит только Мастер — это и есть образец")

# ---------- LK-02: окно «Действие», его данные в приложении игрока, окно «Превращение» ----------
win = page(pl2, f"/campaign/{cid}/action?actor=pc:{elara}")
ok("Гоблин 1" in win and SEEN in win, "окно «Действие» у игрока: гоблин на виду есть в целях")
ok(not named(win) and not keys(win), f"спрятанных в окне нет ни именем, ни ключом: {named(win)} {keys(win)}")
api = pl2.get(f"/api/player/characters/{elara}/actions")
got = {t["key"]: t["name"] for t in api.get_json()["targets"]}
ok(SEEN in got and not set(HID) & set(got) and not named(text_of(api)), f"приложение игрока: в целях действия спрятанных нет: {sorted(got)}")
shape = page(pl2, f"/character/{elara}/shape?mode=poly")
ok("Гоблин 1" in shape and not named(shape) and not keys(shape), "окно «Превращение»: в списке «Кого превращаете» спрятанных нет")
gwin = page(gm, f"/campaign/{cid}/action?actor=pc:{elara}")
ok(len(named(gwin)) == 2 and all(k in gwin for k in HID), "Мастер в том же окне видит всех")
hp = lambda name: q("SELECT hp FROM combatants WHERE id = ?", (rows[name]["id"],))[0]["hp"]      # noqa: E731
before = (hp("Огр"), hp("Гоблин 1"))
r = pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "other", "desc": "Наугад", "econ": "action",
                                              "effect": "damage", "target": [HID[1], SEEN], "amount": "3"})
ok((hp("Огр"), hp("Гоблин 1")) == (before[0], before[1] - 3), "подставленный в запрос ключ спрятанного не срабатывает: урон получил только видимый")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="0")
win = page(pl2, f"/campaign/{cid}/action?actor=pc:{elara}")
ok("Гоблин 2" in win and HID[0] in win and "Огр" not in win, "Мастер показал фишку — гоблин появился в целях; огр по-прежнему в засаде")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="1")

# ---------- LK-03: бой в приложении игрока ----------
api = pl2.get(f"/api/player/campaigns/{cid}/combat")
got = [e["name"] for e in api.get_json()["combat"]["entries"]]
ok(got == ["Торин", "Элара", "Гоблин 1"] and not named(text_of(api)), f"приложение игрока: в бою только те, кого видно за столом: {got}")
guest = client("гость")                 # вошёл, но в кампании не состоит и героя в ней не имеет
ok(guest.get(f"/api/player/campaigns/{cid}/combat").status_code == 403 and guest.get(f"/api/player/campaigns/{cid}/handouts").status_code == 403,
   "не участнику кампании приложение бой и листки не отдаёт")
ok(pl2.get(f"/api/player/campaigns/{cid}/handouts").status_code == 200, "участнику листки открыты, как и были")
# функции сайта приложение берёт в момент вызова: модуль, подключённый позже, меняет их и для приложения
real_state, real_toast = A.combat_state, A.toast_dismiss
try:
    A.combat_state = lambda cid_: None
    A.toast_dismiss = lambda tid: {"ok": True, "stub": tid}
    ok(pl2.get(f"/api/player/campaigns/{cid}/combat").get_json() == {"combat": None}, "бой приложению отдаёт нынешняя combat_state, а не запомненная при запуске")
    r = pl2.post("/api/player/command", data={"csrf_token": pl2.t, "target": "/toast/7/dismiss"})
    ok(r.get_json() == {"ok": True, "stub": 7}, "и команды приложения идут в нынешние обработчики сайта")
finally:
    A.combat_state, A.toast_dismiss = real_state, real_toast

# ---------- LK-04: строка «Инициатива: …» в общем логе и на телевизоре ----------
tv = tv_client(gm)
P(gm, "/tv/remote", action="page", page="party", arg="")
x("UPDATE campaigns SET log_public = 1 WHERE id = ?", (cid,))          # Мастер открыл лог игрокам
INI = {"Торин": 18, "Элара": 15, "Гоблин 1": 12, "Гоблин 2": 9, "Огр": 5}
ini = lambda: {n: q("SELECT initiative FROM combatants WHERE id = ?", (rows[n]["id"],))[0]["initiative"] for n in INI}      # noqa: E731
log = lambda only: [e["text"] for e in q("SELECT text FROM log_entries WHERE gm_only = ? AND text LIKE 'Инициатива%' AND undone = 0 ORDER BY id", (only,))]      # noqa: E731
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in INI.items()}, csrf_token=gm.t))
ok(ini() == INI, "Мастер вписал инициативу всем пятерым")
ok(log(0) == ["Инициатива: Торин 18, Элара 15, Гоблин 1 12"], f"в общей строке лога — только те, кого видно: {log(0)}")
ok(log(1) == ["Инициатива спрятанных: Гоблин 2 9, Огр 5"], f"спрятанные — отдельной строкой только Мастеру: {log(1)}")
ok(not named(tv.get("/tv/frame").get_json()["html"]) and "Гоблин 1 12" in tv.get("/tv/frame").get_json()["html"], "на телевизоре в логе сессии спрятанных нет")
ok(not named(page(pl2, f"/campaign/{cid}/party")) and "Гоблин 1 12" in page(pl2, f"/campaign/{cid}/party"), "и в открытом логе «Отряда» у игрока — тоже")
ok("Гоблин 2 9, Огр 5" in page(gm, f"/campaign/{cid}/party"), "Мастер свою строку видит")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(set(ini().values()) == {None}, "«Отменить» возвращает инициативу всем, и спрятанным тоже")
gm.post(f"/campaign/{cid}/combat/initiative", data={f"ini_{rows['Огр']['id']}": "7", "csrf_token": gm.t})
ok(log(0) == [] and log(1)[-1] == "Инициатива спрятанных: Огр 7", "вписана инициатива одного спрятанного: общей строки нет вовсе")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
last = q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]
ok(ini()["Огр"] is None and last == {"text": "↶ Отменено: Инициатива спрятанных: Огр 7", "gm_only": 1}, "её тоже можно отменить, и строка об отмене — только Мастеру")
print("ALL OK")
