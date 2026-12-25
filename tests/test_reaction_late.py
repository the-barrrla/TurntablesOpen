"""F-036: Мастер записал удар, не дождавшись ответа «Использовать реакцию?». Вопрос закрывается, как по кнопке
«Не ждать»: окно у игрока исчезает, опоздавший ответ не тратит ни реакцию, ни ячейку и объясняет, почему.
Вопросы, которых Мастер не ждёт (ответ на промах), от записи удара не закрываются."""
import json
import time

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"level": 5, "spell_ids": ["shield"], "prepared_ids": ["shield"]})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
d = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
d.update({"class": "rogue", "level": 5})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), torin))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
gob = q("SELECT id FROM combatants WHERE kind='enemy'")[0]["id"]
GOB = f"en:{gob}"
FETCH = {"X-Requested-With": "fetch"}


def st(ch):
    return A.tracker.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"]))


def hp(ch):
    with A.app.test_request_context():
        return A.tracker.current_hp(st(ch), A.char_ctx(A.get_character(ch)))


def spent(ch):
    return bool(json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (ch,))[0]["econ"] or "{}").get("reaction"))


def roll(target, d1):
    return gm.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": gm.t, "actor": GOB, "target": f"pc:{target}", "src": "src-monster=1",
                                                         "d1": str(d1)}).get_json()


def record(j, amount):
    return gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": GOB, "type": "attack", "econ": "action", "effect": "damage",
                                                    "amount": str(amount), "atk_id": str(j["id"])})


def asks(c):
    return [p for p in c.get("/live").get_json()["prompts"] if p["type"] == "reaction"]


def last_log(n=4):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


for ch in (torin, elara):          # состояние героя появляется с первой записью
    gm.post(f"/character/{ch}/track", data={"csrf_token": gm.t, "op": "inspiration"}, headers=FETCH)
    gm.post(f"/character/{ch}/track", data={"csrf_token": gm.t, "op": "inspiration"}, headers=FETCH)

# ---------------- «Невероятное уклонение»: Мастер записал урон, игрок ответил потом ----------------
j = roll(torin, 18)
P = asks(pl)
ok(j["hit"] and j["wait"] and len(P) == 1 and [o["id"] for o in P[0]["offers"]] == ["uncanny"], "гоблин попал по Торину: у игрока окно с «Невероятным уклонением»")
h0 = hp(torin)
ok(record(j, 6).status_code == 302 and hp(torin) == h0 - 6, f"Мастер записал 6 урона, не дожидаясь ответа: {h0} → {hp(torin)}")
row = q("SELECT status, data FROM reaction_asks WHERE roll_id=?", (j["id"],))[0]
ok(row["status"] == "skipped" and json.loads(row["data"]).get("late") == 1, f"вопрос закрыт вместе с записью удара: {row['status']}")
ok(not asks(pl), "окно у игрока исчезло")
ok(gm.get(j["wait"]["url"]).get_json()["status"] == "skipped", "у Мастера ожидание кончилось")
n_log = q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id=?", (cid,))[0]["n"]
r = pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "uncanny"}, headers=FETCH)
ok(r.status_code == 409 and "Мастер уже записал этот удар" in r.get_json()["error"] and "не потрачена" in r.get_json()["error"],
   f"опоздавший ответ отклонён с объяснением: {r.status_code} {r.get_json()}")
ok(not spent(torin), "реакция Торина не потрачена")
ok(hp(torin) == h0 - 6 and q("SELECT COUNT(*) n FROM log_entries WHERE campaign_id=?", (cid,))[0]["n"] == n_log, "хиты те же, в логе нет записи о реакции")
r = pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "no"}, headers=FETCH)
ok(r.status_code == 409, "«Нет» по закрытому вопросу — тоже отказ, как раньше")

# ---------------- «Щит»: ячейка не уходит ----------------
eac = gm.get(f"/campaign/{cid}/attack/info?actor={GOB}&target=pc:{elara}&src=src-monster=1").get_json()["ac"]
j = roll(elara, eac - 4)
P = asks(pl2)
ok(j["hit"] and j["wait"] and P and P[0]["offers"][0]["id"] == "shield", "гоблин попал по Эларе: у игрока окно со «Щитом»")
h0 = hp(elara)
record(j, 5)
r = pl2.post(P[0]["url"], data={"csrf_token": pl2.t, "choice": "shield"}, headers=FETCH)
se = st(elara)
ok(r.status_code == 409 and "Мастер уже записал" in r.get_json()["error"], "«Щит» после записи удара отклонён")
ok(not se["slots_used"].get("1") and not any(e["key"] == "shield" for e in se["ac_effects"]) and not spent(elara),
   f"ячейка 1 круга цела, +5 к КД нет, реакция не потрачена: {se['slots_used']}")
ok(hp(elara) == h0 - 5, "урон остался записанным")

# ---------------- вопрос остался открытым, а бросок уже использован: ответ всё равно не проходит ----------------
x("UPDATE combatants SET econ='{}'")
j = roll(torin, 18)
P = asks(pl)
ok(len(P) == 1, "новый удар по Торину: окно открыто")
x("UPDATE attack_rolls SET used = 1 WHERE id = ?", (j["id"],))
r = pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "uncanny"}, headers=FETCH)
ok(r.status_code == 409 and "Мастер уже записал" in r.get_json()["error"] and not spent(torin), "бросок использован — ответ отклонён, реакция цела")
ok(q("SELECT status FROM reaction_asks WHERE roll_id=?", (j["id"],))[0]["status"] == "skipped" and not asks(pl), "и вопрос после этого закрыт")

# ---------------- ответ вовремя работает как раньше; в логе название реакции не повторяется ----------------
x("UPDATE combatants SET econ='{}'")
j = roll(torin, 18)
P = asks(pl)
r = pl.post(P[0]["url"], data={"csrf_token": pl.t, "choice": "uncanny"}, headers=FETCH)
ok(r.status_code == 200 and r.get_json()["ok"] and spent(torin), "ответ до записи удара принят, реакция потрачена")
ok("Невероятное уклонение: урон вдвое меньше" in gm.get(j["wait"]["url"]).get_json()["note"], "Мастер в окне ожидания видит, что сделала реакция")
line = q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT 1", (cid,))[0]["text"]
ok(line == "Торин: реакция «Невероятное уклонение», урон вдвое меньше", f"строка лога без повтора названия: {line}")
h0 = hp(torin)
record(j, 8)
ok(hp(torin) == h0 - 4, f"урон вдвое меньше: {h0} → {hp(torin)}")

# ---------------- вопрос, которого Мастер не ждёт (ответ на промах), запись удара не закрывает ----------------
x("UPDATE combatants SET econ='{}'")
j = roll(torin, 2)
ok(j["hit"] is False, "гоблин промахнулся по Торину")
owner = q("SELECT owner_id FROM characters WHERE id=?", (torin,))[0]["owner_id"]
data = {"offers": [{"id": "fx:none", "name": "Ответ на промах", "text": ""}], "text": "Гоблин промахивается по вам. Использовать реакцию?",
        "attacker": "Гоблин", "name": "Торин", "at": time.time(), "before": [1, 0]}
aid = x("INSERT INTO reaction_asks (campaign_id, target, owner_id, roll_id, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (cid, f"pc:{torin}", owner, j["id"], json.dumps(data, ensure_ascii=False), A.now()))
record(j, 0)
ok(q("SELECT status FROM reaction_asks WHERE id=?", (aid,))[0]["status"] == "wait" and len(asks(pl)) == 1, "ответ на промах остался открытым после записи действия")
print("ALL OK")
