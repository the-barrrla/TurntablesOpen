"""«Мастер просит бросок»: «Страх» (turntables/fear.py) и «Скрыть, что именно бросают»."""
import json

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
F = {"X-Requested-With": "fetch"}
x("UPDATE characters SET data = json_set(data, '$.race', 'halfling') WHERE id = ?", (elara,))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
rolls = lambda c: c.get("/live").get_json()["rolls"]
state = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
conds = lambda ch: {c["key"]: c for c in state(ch).get("conditions") or []}

panel = gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True)
ok("<span>Страшно</span> <b>13</b>" in panel and "преимущество: Храбрость" in panel and "Скрыть, что именно бросают" in panel, "окно «Бросок»: вкладка «Страх», у полурослика «Храбрость», тумблер «Скрыть»")
ok(pl.post(f"/campaign/{cid}/fear", data={"csrf_token": pl.t, "hero": torin, "dc": "13"}).status_code == 403, "просит только Мастер")
ok(gm.post(f"/campaign/{cid}/fear", data={"csrf_token": gm.t, "dc": "13"}, headers=F).status_code == 400, "никого не отметили — подсказка")
r = gm.post(f"/campaign/{cid}/fear", data={"csrf_token": gm.t, "hero": [torin, elara], "dc": "13", "note": "Великан выходит из леса.", "fail": "auto"}, headers=F)
ok(r.get_json()["ok"], "просьба ушла")
rt, re_ = rolls(pl)[0], rolls(pl2)[0]
ok(rt["label"] == "Спасбросок: Мудрость" and rt["adv"] == "" and re_["adv"] == "adv" and "Храбрость" in re_["why"], f"Торин бросает одну кость, у полурослика преимущество: {re_}")
ok("dc" not in rt and "13" not in json.dumps(rt), "Сл игроку не передаётся")
r = pl.post(rt["url"], data={"csrf_token": pl.t, "die1": "3"}, headers=F)
c = conds(torin).get("frightened")
ok(r.status_code == 200 and c and c["rounds"] == 10 and c["save"] == {"ab": "wis", "dc": 13, "when": "end"}, f"провал: испуг на минуту, спасбросок в конце хода: {c}")
n = [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "affnote"]
ok(n and n[0]["title"] == "Испуг" and n[0]["text"] == "Великан выходит из леса.", f"игроку — карточка «Испуг»: {n}")
ok(q("SELECT text, gm_only FROM log_entries ORDER BY id DESC")[0] == {"text": "Страх: Торин — испуг на минуту", "gm_only": 0}, "в общем логе — без склонений имени")
r = pl2.post(re_["url"], data={"csrf_token": pl2.t, "die1": "2", "die2": "19", "mode": "adv"}, headers=F)
ok(r.status_code == 200 and "frightened" not in conds(elara), "вторая кость спасла: испуга нет")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok("frightened" not in conds(torin) and not [p for p in pl.get("/live").get_json()["prompts"] if p["type"] == "affnote"], "«Отменить» снимает испуг и карточку")

# «Решу по итогам»: кнопка у имени
gm.post(f"/campaign/{cid}/fear", data={"csrf_token": gm.t, "hero": torin, "dc": "17", "fail": "later"}, headers=F)
pl.post(rolls(pl)[0]["url"], data={"csrf_token": pl.t, "die1": "5"}, headers=F)
ok("frightened" not in conds(torin), "«Решу по итогам»: сам сайт не пугает")
live = gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True)
ok("Испуг на минуту" in live, "в итогах — кнопка")
rid = q("SELECT id FROM roll_requests ORDER BY id DESC")[0]["id"]
gm.post(f"/roll/{rid}/{torin}/frighten", data={"csrf_token": gm.t}, headers=F)
ok("frightened" in conds(torin) and "Испуг на минуту" not in gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True), "нажали — испуг, кнопка ушла")

# «Пир героев»: окна нет, причина в итогах
st = state(torin)
st["marks"], st["conditions"] = [{"id": "hf1", "k": "other", "t": "Пир героев: иммунитет", "ci": "poisoned,frightened", "src": "spell:heroes-feast"}], []
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(st, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/fear", data={"csrf_token": gm.t, "hero": [torin, elara], "dc": "10"}, headers=F)
ok(not rolls(pl) and rolls(pl2), "у Торина окна нет")
ok("не действует" in gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True) and "страх не действует: Пир героев" in gm.get(f"/campaign/{cid}/rolls?panel=1").get_data(as_text=True), "Мастер видит почему")
gm.post(f"/roll/{q('SELECT id FROM roll_requests ORDER BY id DESC')[0]['id']}/close", data={"csrf_token": gm.t})

# ---------- «Скрыть, что именно бросают» ----------
gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "check": ["save:con", "skill:perception"], "dc": "12", "hero": torin, "adv": "adv", "hide": "1"}, headers=F)
got = rolls(pl)
raw = json.dumps(got, ensure_ascii=False)
ok([r_["label"] for r_ in got] == ["Спасбросок", "Проверка"] and all(r_["hidden"] and r_["bonus"] == "" and r_["adv"] == "adv" for r_ in got), f"просто «Спасбросок» и «Проверка», две кости: {got}")
ok(not any(w in raw for w in ("Телослож", "Восприят", "\"12\"", "parts\": [[")), "ни характеристики, ни навыка, ни бонуса")
ok(pl.post(got[0]["url"], data={"csrf_token": pl.t, "die1": "9", "mode": ""}, headers=F).status_code == 400, "режим игрок не меняет: нужны обе кости")
ok(pl.post(got[0]["url"], data={"csrf_token": pl.t, "die1": "9", "die2": "14"}, headers=F).status_code == 200, "две кости приняты")
log = pl.get(f"/campaign/{cid}/log").get_data(as_text=True)
ok("Телосложение" not in log and "Просьба о броске" not in log, "в логе игрока ничего")
ok("скрыто" in gm.get(f"/campaign/{cid}/rolls?part=live").get_data(as_text=True), "у Мастера просьба помечена «скрыто»")
print("ALL OK")
