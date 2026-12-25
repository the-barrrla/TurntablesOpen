"""Поле: бой — «Начать бой» с поля, связь фишек с участниками, скрытые участники (в порядке ходов, в логе, на ТВ),
отмена действия боя не двигает фишки, конец боя, «Поставить бой на поле», телевизор остаётся на поле."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))   # проверяется ход по одному (общий ход героев — test_turn_panel)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
mid = new_field(gm, cid, "Склеп", name="Склеп 10x7.png", publish=True)
h1, h2 = add(gm, mid, [["pc", torin], ["pc", elara]], x=140, y=175)
g1, g2 = add(gm, mid, [["mon", "srd:goblin", 2]], x=420, y=280)
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="1")        # засада
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")
tv.get("/tv/state")

# ---------- начало боя с поля ----------
ok(P(gm, f"/map/{mid}/combat", action="start", ids="[]").status_code == 400, "без выделенных фишек бой не начинается")
j = J(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1, h2, g1, g2]), turn_limit="60")
cb = q("SELECT * FROM combats")[0]
rows = {r["name"]: r for r in q("SELECT * FROM combatants ORDER BY position")}
ok(j["ok"] and cb["map_id"] == mid and cb["turn_limit"] == 60 and list(rows) == ["Торин", "Элара", "Гоблин 1", "Гоблин 2"],
   "бой начат с поля: участники — выделенные фишки, бой привязан к полю")
ok((rows["Гоблин 1"]["kind"], rows["Гоблин 1"]["hp"], rows["Гоблин 1"]["monster"], rows["Гоблин 1"]["ac"]) == ("enemy", 7, "srd:goblin", 15),
   "враг вступил со своими хитами, статблоком и КД")
link = {r["id"]: r["actor"] for r in q("SELECT id, actor FROM vtt_tokens")}
ok(link[g1] == f"en:{rows['Гоблин 1']['id']}" and link[g2] == f"en:{rows['Гоблин 2']['id']}", "фишки врагов связаны с участниками боя")
ok(P(gm, f"/map/{mid}/combat", action="start", ids=json.dumps([h1])).status_code == 409, "второй бой в кампании начать нельзя")
log = " | ".join(e["text"] for e in q("SELECT text FROM log_entries WHERE gm_only = 0"))
ok("Бой начат: Торин, Элара" in log and "Гоблин 1" in log and "Гоблин 2" not in log, "в общем логе нет спрятанного участника")
gst = state(gm, mid).get_json()
ok(gst["combat"]["map"] == mid and [o["name"] for o in gst["combat"]["order"]] == ["Торин", "Элара", "Гоблин 1", "Гоблин 2"]
   and gst["combat"]["order"][3].get("hidden"), "Мастер видит весь порядок; спрятанный участник отмечен")
tok_g = {t["id"]: t for t in gst["tokens"]}
ok(tok_g[g1]["kind"] == "en" and tok_g[g1]["cb"] == rows["Гоблин 1"]["id"] and tok_g[g1]["live"]["hp"] == 7, "фишка врага показывает хиты участника боя")

# ---------- телевизор остаётся на поле ----------
s = tv.get("/tv/state").get_json()
ok(s["screen"]["page"] == "map" and s["screen"]["arg"] == str(mid) and s["combat_start"], "начало боя на поле, показанном на ТВ, не уводит ТВ на «Отряд»")

# ---------- скрытый участник ----------
pst = state(pl, mid).get_json()
ok([o["name"] for o in pst["combat"]["order"]] == ["Торин", "Элара", "Гоблин 1"] and g2 not in {t["id"] for t in pst["tokens"]},
   "игрок не видит спрятанного гоблина ни фишкой, ни в порядке ходов")
ok("Гоблин 2" not in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True) and "Гоблин 2" in gm.get(f"/campaign/{cid}/combat").get_data(as_text=True),
   "в блоке боя на «Отряде» спрятанного видит только Мастер")
ok("Гоблин 2" not in text_of(tv.get("/tv/state")) and "Гоблин 2" not in text_of(state(tv, mid)) and "Гоблин 1" in text_of(state(tv, mid))
   and "Гоблин 2" not in tv.get("/tv/frame").get_json()["html"], "и телевизор — тоже")
ini = {"Торин": 18, "Элара": 15, "Гоблин 1": 12, "Гоблин 2": 9}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{rows[n]['id']}": str(v) for n, v in ini.items()}, csrf_token=gm.t))
for _ in range(3):
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok(q("SELECT turn FROM combats")[0]["turn"] == 3, "ход дошёл до спрятанного гоблина")
pst = state(pl, mid).get_json()
ok(pst["combat"]["turn"] is None and state(gm, mid).get_json()["combat"]["turn"] == f"en:{rows['Гоблин 2']['id']}",
   "в ход спрятанного у игроков никто не обведён как ходящий")
last = q("SELECT text FROM log_entries WHERE gm_only = 0 AND text LIKE '%Ход:%' ORDER BY id DESC LIMIT 1")[0]["text"]
ok("Кто-то" in last and "Гоблин 2" not in last, "в логе ход спрятанного подписан «Кто-то»")
lv = pst["lv"]
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([g2]), hidden="0")
pst = state(pl, mid, **dict(poll(pst), lv=lv)).get_json()
ok([o["name"] for o in pst["combat"]["order"]] == ["Торин", "Элара", "Гоблин 1", "Гоблин 2"] and [t["id"] for t in pst["tokens"]] == [g2],
   "Мастер показал фишку — участник появился в порядке ходов на своём месте")

# ---------- отмена действия боя не двигает фишки ----------
gid = rows["Гоблин 1"]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{gid}": "12", f"hpmax_{gid}": "7", f"hp_{gid}": "-4"})
home = tokens(gm, mid)[g1]
ok(home["live"]["hp"] == 3, "урон в бою виден на фишке")
J(gm, f"/map/{mid}/token", action="move", ids=json.dumps([g1]), to=json.dumps({g1: [35, 455]}))
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
t = tokens(gm, mid)[g1]
ok((t["x"], t["y"]) == (35, 455) and t["live"]["hp"] == 7 and t["kind"] == "en" and t["cb"] == gid,
   "отмена урона в логе вернула хиты, но не сдвинула фишку и не порвала её связь с участником")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{gid}": "12", f"hpmax_{gid}": "7", f"hp_{gid}": "-4"})
J(gm, f"/map/{mid}/undo")
t = tokens(gm, mid)[g1]
ok((t["x"], t["y"]) == (home["x"], home["y"]), "отмена поля возвращает фишку на место")
ok(t["live"]["hp"] == 3, "…и не трогает хиты")

# ---------- конец боя ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"defeat:{rows['Гоблин 2']['id']}"})
ok(tokens(pl, mid)[g2]["live"].get("dead"), "павший враг — тело на поле")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ts = tokens(gm, mid)
ok(not q("SELECT 1 FROM combats") and ts[g1]["kind"] == "mon" and {k: ts[g1]["live"][k] for k in ("dead", "hp", "max")} == {"dead": False, "hp": 3, "max": 7} and ts[g1]["name"] == "Гоблин 1",
   "после боя живой враг остаётся фишкой существа со своими хитами")
ok(ts[g2]["live"]["dead"] and state(gm, mid).get_json()["combat"] is None, "павший остаётся телом; боя на поле больше нет")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
t = tokens(gm, mid)[g1]
ok(q("SELECT map_id FROM combats")[0]["map_id"] == mid and t["kind"] == "en" and t["cb"] == gid, "отмена конца боя возвращает бой на поле, связь фишек цела")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- бой, начатый на «Отряде», ставится на поле ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [str(torin)],
                                         "enemies": json.dumps([{"enemy_pick": "Волк", "enemy_count": "2", "hp_mode": "std"}])})
ok(q("SELECT map_id FROM combats")[0]["map_id"] is None and state(gm, mid).get_json()["combat"]["map"] is None, "бой с «Отряда» идёт без поля")
x("UPDATE tv_screen SET page = 'party', arg = ''")
other = new_field(gm, cid, "Поляна", name="Поляна 10x7.png")
j = J(gm, f"/map/{other}/combat", action="place", x="350", y="245")
names = sorted(t["name"] for t in j["data"]["tokens"])
ok(q("SELECT map_id FROM combats")[0]["map_id"] == other and names == ["Волк 1", "Волк 2", "Торин"], "«Поставить бой на поле»: у участников появились фишки")
ok(not q("SELECT 1 FROM vtt_tokens WHERE map_id = ? AND actor = ?", (mid, f"pc:{torin}")) and all(t["kind"] in ("pc", "en") for t in j["data"]["tokens"]),
   "герой переехал на поле боя; фишки связаны с участниками")
ok(J(gm, f"/map/{other}/combat", action="place")["ok"] and len(q("SELECT 1 FROM vtt_tokens WHERE map_id = ?", (other,))) == 3,
   "повторная постановка не плодит фишки")
ok(q("SELECT page FROM tv_screen")[0]["page"] == "party", "постановка боя на поле сама ТВ не переключает")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «при начале боя — поле на ТВ» ----------
(w,) = [t["id"] for t in state(gm, other).get_json()["tokens"] if t["name"] == "Торин"]
J(gm, f"/map/{other}/combat", action="start", ids=json.dumps([w]))
scr = q("SELECT page, arg FROM tv_screen")[0]
ok((scr["page"], scr["arg"]) == ("map", str(other)), "бой начат с поля — ТВ переходит на это поле (настройка по умолчанию)")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
x("UPDATE tv_screen SET page = 'party', arg = ''")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"tv_on_combat": False}), cid))
J(gm, f"/map/{other}/combat", action="start", ids=json.dumps([w]))
ok(q("SELECT page FROM tv_screen")[0]["page"] == "party", "настройку можно выключить — ТВ остаётся где был")

# ---------- чужой невидимый ход и один счёт футов на поле и в панели «Мой ход» ----------
x("DELETE FROM combats"); x("DELETE FROM combatants")
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
one = new_field(gm, cid, "Счёт футов", name="Склеп 10x7.png", publish=True)
(hero,) = add(gm, one, [["pc", torin]], x=35, y=175)
(gob,) = add(gm, one, [["mon", "srd:goblin", 1]], x=595, y=455)
J(gm, f"/map/{one}/token", action="edit", ids=json.dumps([gob]), hidden="1")
J(gm, f"/map/{one}/combat", action="start", ids=json.dumps([hero, gob]))
cr = {r["kind"]: r for r in q("SELECT * FROM combatants")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cr['pc']['id']}": "18", f"ini_{cr['enemy']['id']}": "9"})
me = f"pc:{torin}"
panel = lambda: pl.get(f"/campaign/{cid}/turn/panel?actor={me}").get_json()["econ"]["move"]  # noqa: E731
spend = lambda **f: J(pl, f"/campaign/{cid}/turn/move", actor=me, **f)["move"]  # noqa: E731
mine = lambda: {t["id"]: t for t in state(pl, one).get_json()["tokens"]}[hero]  # noqa: E731
top = panel()["ft"]
ok(top == mine()["mv"]["max"] and not panel()["moved"], "до шага поле и панель показывают одну скорость")
J(pl, f"/map/{one}/token", action="move", ids=json.dumps([hero]), to=json.dumps({hero: [175, 175]}))
ok(panel()["moved"] == 10 and panel()["ft"] == top - 10, "прошёл по полю 10 футов — панель их вычла")
ok(spend(op="add", ft="5")["moved"] == 15 and mine()["mv"]["left"] == top - 15, "отметил в панели ещё 5 — поле их тоже считает")
ok(spend(op="add", ft="-5")["moved"] == 10 and mine()["mv"]["used"] == 10, "вернул 5 футов — вернулись и на поле")
P(pl, f"/map/{one}/undo")
ok(panel()["moved"] == 0 and mine()["mv"]["left"] == top, "отменил шаг на поле — футы вернулись и в панель")
J(pl, f"/map/{one}/token", action="dash", ids=json.dumps([hero]))
ok(panel()["ft"] == 2 * top, "Рывок с поля виден в панели")
P(gm, f"/map/{one}/undo")
ec = json.loads(q("SELECT econ FROM combatants WHERE kind = 'pc'")[0]["econ"] or "{}")
x("UPDATE combatants SET econ = ? WHERE kind = 'pc'", (json.dumps(dict(ec, dash=1)), ))
x("UPDATE campaigns SET live_version = live_version + 1 WHERE id = ?", (cid,))
ok(mine()["mv"]["max"] == 2 * top, "Рывок из окна «Действие» даёт футы и на поле")
turns = lambda c: [t for t in c.get("/live").get_json()["turns"] if t["cid"] == cid][0]  # noqa: E731
ok(turns(pl)["p_state"] == "turn", "свой ход — панель зовёт ходить")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
t = turns(pl)
ok(t["p_state"] == "done" and not t["mine"] and not t["can_end"] and "Гоблин" not in json.dumps(t, ensure_ascii=False), "ходит спрятанный — у ходившего перед ним «Ход закончен», а не «Ваш ход!»")
ok(state(pl, one).get_json()["combat"]["turn"] is None, "и фишка игрока не обведена как ходящая")
x("DELETE FROM combats"); x("DELETE FROM combatants")
print("ALL OK")
