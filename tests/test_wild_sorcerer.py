"""Чародей дикой магии: «Подчинение удачи» (6 ур.), «Контролируемый хаос» (14 ур.), «Разрушительные заклинания» (18 ур.)."""
import json

from common import *
import seed  # noqa: F401

from turntables import resources_plus as RS

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "sorcerer", "subclass": "wild", "level": 18, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 10, "cha": 18},
          "spell_ids": ["fire-bolt", "magic-missile"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
cb_e = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (elara,))[0]["id"]
st = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
sorc = lambda: next((r["cur"] for r in st(elara).get("resources") or [] if r.get("key") == "sorcery"), 18)
econ_e = lambda: json.loads(q("SELECT econ FROM combatants WHERE id=?", (cb_e,))[0]["econ"] or "{}")
F = {"X-Requested-With": "fetch"}
ac_t = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{torin}&src=src-monster=1").get_json()["ac"]
ac_e = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target=pc:{elara}&src=src-monster=1").get_json()["ac"]


def roll(target, d1):
    return gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": f"en:{gob}", "target": f"pc:{target}", "src": "src-monster=1",
                                                         "d1": str(d1)}).get_json()


def asks(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "reaction"]


# ---------- «Подчинение удачи»: гоблин попал по Торину — окно у Элары ----------
j = roll(torin, ac_t - 3)                    # гоблин +4: итог на 1 выше КД — к4 от 2 делает промах
P = asks(pl2)
ok(j["hit"] and j["wait"] and "Элара" in j["wait"]["name"], f"гоблин попал по Торину — Мастер ждёт ответа Элары: {j['wait']}")
ok(len(P) == 1 and P[0]["offers"][0]["id"] == "bend" and "промах, если выпадет 2 или больше" in P[0]["offers"][0]["text"]
   and P[0]["text"].startswith("Торин под ударом"), f"у Элары окно «Подчинение удачи?»: {P}")
ok(gm.get(j["wait"]["url"]).get_json()["status"] == "wait", "Мастер видит «Ждём ответа…»")
r = pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "bend"}, headers=F).get_json()
ok(r["ok"] is False and "к4" in r["error"], "без к4 — просьба вписать кость")
s0 = sorc()
r = pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "bend", "d4": "3"}, headers=F).get_json()
s = gm.get(j["wait"]["url"]).get_json()
ok(r["ok"] and s["status"] == "answered" and s["hit"] is False and "стало промахом" in s["note"], f"−3: стало промахом, Мастер видит это: {s}")
ok(sorc() == s0 - 2 and econ_e().get("reaction"), "потрачены 2 единицы чародейства и реакция")
ok(roll(torin, ac_t - 3)["wait"] is None, "реакция потрачена — больше не спрашиваем")

x("UPDATE combatants SET econ='{}'")
ok(roll(torin, ac_t)["wait"] is None, "итог на 4 выше КД — к4 не спасёт, не спрашиваем")
ok(roll(torin, 20)["wait"] is None, "критическое попадание — не спрашиваем")
j = roll(torin, ac_t - 4)
ok(j["wait"] and "станет промахом при любом результате" in asks(pl2)[0]["offers"][0]["text"], "итог ровно КД — промах при любом к4")
gm.post(j["wait"]["skip"], data={"csrf_token": gm.t, "choice": "no"})
ok(gm.get(j["wait"]["url"]).get_json()["status"] == "skipped" and not asks(pl2), "«Не ждать» Мастера закрывает окно чародея")

j = roll(elara, ac_e - 3)                    # по самой Эларе — «Подчинение удачи» в её обычном окне реакций
P = asks(pl2)
ok(j["wait"] and len(P) == 1 and "bend" in [o["id"] for o in P[0]["offers"]], f"по самой чародейке — в её окне реакций: {P}")
pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "no"})

# ---------- «Подчинение удачи» из окна «Действие» («Умение»): для спасбросков, проверок, атак союзников ----------
x("UPDATE combatants SET econ='{}'")
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}&ty=feature").get_data(as_text=True)
ok('data-feat="Подчинение удачи"' in html and 'name="d4" form="feat-bend"' in html and f'action="/character/{elara}/bend"' in html,
   "в окне «Действие» → «Умение» — «Подчинение удачи» со своими полями")
ok('data-feat="Источник магии"' in html and 'data-feat="Поток хаоса"' in html and f'action="/character/{elara}/font"' in html
   and f'action="/character/{elara}/tides"' in html, "там же «Источник магии» и «Поток хаоса»")
ok('value="Разрушительные заклинания"' not in html, "«Разрушительные заклинания» — не отдельное умение (галочка в заклинании)")
sheet = pl2.get(f"/character/{elara}").get_data(as_text=True)
ok(all(f"/character/{elara}/{r}" not in sheet for r in ("bend", "font", "tides")), "в листе кнопок этих умений больше нет")
s0 = sorc()
r = pl2.post(f"/character/{elara}/bend", data={"csrf_token": pl2.t, "sign": "+", "d4": "2", "who": "Торин"}, headers=F).get_json()
ok(r["ok"] and sorc() == s0 - 2 and econ_e().get("reaction"), "+2 к броску Торина: 2 единицы и реакция")
ok("Элара: Подчинение удачи — +2 к броску (Торин)" in q("SELECT text FROM log_entries WHERE gm_only = 0 ORDER BY id DESC")[0]["text"], "в общем логе — на сколько")
r = pl2.post(f"/character/{elara}/bend", data={"csrf_token": pl2.t, "sign": "−", "d4": "1"}, headers=F)
ok(r.status_code == 409 and "Реакция" in r.get_json()["error"], "второй раз за раунд — реакция уже потрачена")
x("UPDATE combatants SET econ='{}'")
ok(pl2.post(f"/character/{elara}/bend", data={"csrf_token": pl2.t, "d4": "5"}, headers=F).status_code == 409, "на к4 не бывает 5")
ok(pl.post(f"/character/{elara}/bend", data={"csrf_token": pl.t, "d4": "2"}, headers=F).status_code == 403, "за чужого героя нельзя")
x("UPDATE combatants SET econ='{}'")
r = pl2.post(f"/character/{elara}/bend", data={"csrf_token": pl2.t, "sign": "+", "d4": "1", "next": f"/campaign/{cid}/party"})
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/campaign/{cid}/party"), "из окна «Действие»: записано — обратно на «Отряд»")
back = f"/campaign/{cid}/action?actor=pc:{elara}&ty=feature"
r = pl2.post(f"/character/{elara}/bend", data={"csrf_token": pl2.t, "d4": "2", "next": f"/campaign/{cid}/party", "err_next": back})
ok(r.status_code == 302 and r.headers["Location"].endswith(back), "ошибка (реакция потрачена) — назад в окно на то же умение")
ok("уже потрачена" in pl2.get(back).get_data(as_text=True), "там видно, почему не вышло")

# ---------- «Разрушительные заклинания»: ещё кость урона, раз в ход ----------
x("UPDATE combatants SET econ='{}'")
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('name="bombard"' in html and "раз в ход" in html, "в окне действия — галочка «Разрушительные заклинания»")
ok('name="bombard"' not in pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").get_data(as_text=True), "у Торина её нет")
act = {"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=fire-bolt", "desc": "Огненный снаряд",
       "econ": "action", "effect": "damage", "target": f"en:{gob}", "amount": "10", "dtype": "огонь", "part_n": "6", "part_dt": "огонь", "bombard": "1"}
pl2.post(f"/campaign/{cid}/action", data=act)
cbr = q("SELECT round, turn FROM combats WHERE campaign_id=?", (cid,))[0]
ok("Огненный снаряд + Разрушительные заклинания" in q("SELECT text FROM log_entries WHERE gm_only = 0 AND kind = 'action' ORDER BY id DESC")[0]["text"]
   and econ_e().get("bombard") == f"{cbr['round']}-{cbr['turn']}", "записано: в логе «+ Разрушительные заклинания», отмечено «было в этот ход»")
html = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('id="bombard" disabled' in html and "уже было в этот ход" in html, "второй раз в этот ход — галочка серая")
pl2.post(f"/campaign/{cid}/action", data=dict(act, econ="bonus"))
ok(any("уже были в этот ход" in r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only = 1 ORDER BY id DESC LIMIT 3")),
   "если всё же отметили второй раз — Мастеру пометка проверить урон")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «Контролируемый хаос»: два к100, строку выбирает игрок ----------
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell", "src_sel": "src-spell=magic-missile",
                                          "desc": "Волшебная стрела", "slot": "1", "econ": "action", "effect": "none"})
ws = q("SELECT * FROM wild_surges ORDER BY id DESC")[0]
ok(ws["stage"] == "ask" and json.loads(ws["data"]).get("two") is True, "волна чародея 14+ уровня помнит про два к100")
gm.post(f"/wild/{ws['id']}", data={"csrf_token": gm.t, "action": "ask"})
pl2.post(f"/wild/{ws['id']}", data={"csrf_token": pl2.t, "value": "1", "action": "roll"})
W = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "wild"]
ok(W and W[0]["stage"] == "d100" and W[0]["two"], "к20 = 1: окно «Бросьте два к100»")
ok(pl2.post(f"/wild/{ws['id']}", data={"csrf_token": pl2.t, "value": "37", "action": "roll"}).status_code == 400, "без второго к100 — нельзя")
pl2.post(f"/wild/{ws['id']}", data={"csrf_token": pl2.t, "value": "37", "value2": "82", "action": "roll"})
W = [p for p in pl2.get("/live").get_json()["prompts"] if p["type"] == "wild"]
ok(W and W[0]["stage"] == "pick" and [c_["n"] for c_ in W[0]["choices"]] == [37, 82]
   and W[0]["choices"][1]["text"] == RS.surge_row(82)[1], "37 и 82 — разные строки: игрок выбирает одну")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("Контролируемый хаос: игрок выбирает одну из двух строк" in html and 'value="82"' in html, "у Мастера — обе строки, можно выбрать за игрока")
ok(pl2.post(f"/wild/{ws['id']}", data={"csrf_token": pl2.t, "value": "50", "action": "pick"}).status_code == 400, "чужую строку выбрать нельзя")
pl2.post(f"/wild/{ws['id']}", data={"csrf_token": pl2.t, "value": "82", "action": "pick"})
w = q("SELECT * FROM wild_surges WHERE id=?", (ws["id"],))[0]
wd = json.loads(w["data"])
ok(w["stage"] in ("shown", "dice") and wd["d100"] == 82 and wd["row"] == RS.surge_row(82)[1], "выбрана 82 — строка таблицы как обычно")
ok("к100 = 37 и 82, выбрано 82" in q("SELECT text FROM log_entries WHERE gm_only = 1 ORDER BY id DESC")[0]["text"], "в логе Мастера — оба броска и выбор")
sid = x("INSERT INTO wild_surges (campaign_id, character_id, stage, data, created_at) VALUES (?, ?, 'd100', ?, ?)",
        (cid, elara, json.dumps({"name": "Элара", "two": True}), A.now()))
pl2.post(f"/wild/{sid}", data={"csrf_token": pl2.t, "value": "37", "value2": "38", "action": "roll"})
ok(q("SELECT stage FROM wild_surges WHERE id=?", (sid,))[0]["stage"] != "pick", "оба к100 на одну строку — выбирать нечего")
print("ALL OK")
