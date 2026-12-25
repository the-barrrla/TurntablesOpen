"""Бой в логове: действие логова открывает окно «Действие» от имени логова (F-008). Раньше и кнопки действий логова, и молния
в его строке вели на «Ошибку 404»: логово не цель и потому не числилось среди участников окна."""
import html
import json
from urllib.parse import parse_qs, urlsplit
from common import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = seed.cid
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
page = lambda c, url: html.unescape(c.get(url).get_data(as_text=True))      # noqa: E731
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "lair": "1",
                                         "lair_text": "Обвал: камни с потолка, 2к6 дробящего урона\nТуман заполняет зал",
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
rows = {r["name"]: r for r in q("SELECT * FROM combatants")}
lair, key = rows["Логово"], f"en:{rows['Логово']['id']}"
ini = {"Торин": 12, "Элара": 9, "Гоблин": 5}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in ini.items()}, csrf_token=gm.t))
table = page(gm, f"/campaign/{cid}/combat")
ok('data-lair="0"' in table and "Обвал" in table, "ход логова (инициатива 20): у Мастера кнопки действий логова")

r = gm.post(f"/campaign/{cid}/combat/lair", data={"csrf_token": gm.t, "cb": lair["id"], "idx": "0"})
where = urlsplit(r.headers["Location"])
r = gm.get(f"{where.path}?{where.query}")
win = html.unescape(r.get_data(as_text=True))
ok(r.status_code == 200, f"действие логова открывает окно «Действие», а не «Ошибку 404»: {r.status_code}")
ok("<h1>Логово</h1>" in win and parse_qs(where.query)["desc"] == ["Обвал: камни с потолка, 2к6 дробящего урона"],
   "окно — от имени логова, текст действия передан в поле «Что делает»")
ok(f'value="{key}"' in win and f'name="target" value="{key}"' not in win, "логово действует, но целью в окне не числится")
ok(f'name="target" value="pc:{torin}"' in win, "цели — участники боя")
ok(gm.get(f"/campaign/{cid}/action?actor={key}").status_code == 200, "молния в строке логова открывает то же окно")

goblin = f"en:{rows['Гоблин']['id']}"
hp = lambda: q("SELECT hp FROM combatants WHERE id = ?", (rows["Гоблин"]["id"],))[0]["hp"]      # noqa: E731
before = hp()
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": key, "type": "other", "desc": "Обвал: камни с потолка", "econ": "free",
                                         "effect": "damage", "target": [f"pc:{torin}", goblin, key], "amount": "5"})
line = q("SELECT text, gm_only FROM log_entries WHERE text LIKE 'Логово%' ORDER BY id DESC LIMIT 1")
ok(line and "Обвал" in line[0]["text"] and "Торин" in line[0]["text"] and not line[0]["gm_only"], f"действие записано в общий лог от имени логова: {line}")
ok(hp() == before - 5, "урон действия логова применён к целям")
ok(line[0]["text"].count("Логово") == 1, "само логово, подставленное в цели запроса, целью не стало")

ok(pl.get(f"/campaign/{cid}/action?actor={key}").status_code == 403, "игроку окно логова закрыто")
ok(gm.get(f"/campaign/{cid}/action?actor=en:999999").status_code == 404, "несуществующий участник — по-прежнему 404")
ok(gm.get(f"/campaign/{cid}/action?actor={goblin}").status_code == 200 and f'name="target" value="{goblin}"' in page(gm, f"/campaign/{cid}/action?actor=pc:{torin}"),
   "обычный враг — и действует, и цель, как раньше")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(gm.get(f"/campaign/{cid}/action?actor={key}").status_code == 404, "бой окончен — логова больше нет")
print("ALL OK")
