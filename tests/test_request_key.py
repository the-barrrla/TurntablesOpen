"""Номер запроса (поле rk): повторная отправка того же запроса не применяет изменение дважды.
Два Enter подряд на медленной связи и повтор после потерянного ответа."""
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями)

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
npc = q("SELECT id FROM npcs WHERE name='Гоблин-проводник'")[0]["id"]
FETCH = {"X-Requested-With": "fetch"}


def hp(ch):
    r = q("SELECT data FROM character_state WHERE character_id=?", (ch,))
    return json.loads(r[0]["data"]).get("hp") if r else None


def npc_hp():
    return json.loads(q("SELECT data FROM npc_state WHERE npc_id=?", (npc,))[0]["data"]).get("hp")


def track(c, ch, n, rk=None, op="damage", headers=FETCH):
    data = {"csrf_token": c.t, "op": op, "n": str(n)}
    if rk:
        data["rk"] = rk
    return c.post(f"/character/{ch}/track", data=data, headers=headers)


print("Трекер героя")
track(gm, torin, 20, op="set_hp")
ok(hp(torin) == 20, "исходно 20 хитов")
r1 = track(gm, torin, 5, "key-a")
ok(r1.status_code == 200 and hp(torin) == 15, "урон 5 с номером применён: 15")
r2 = track(gm, torin, 5, "key-a")
ok(r2.status_code == 200 and hp(torin) == 15, "тот же номер ещё раз — хиты прежние: 15")
ok("html" in r2.get_json() and 'class="hp-n">15<' in r2.get_json()["html"], "на повтор трекер отвечает нынешним состоянием (15)")
track(gm, torin, 5, "key-b")
ok(hp(torin) == 10, "новый номер — новый удар: 10")
track(gm, torin, 5)
track(gm, torin, 5)
ok(hp(torin) == 0, "без номера всё как раньше: два запроса — два удара")
ok(len(q("SELECT key FROM request_keys")) == 2, "в базе два номера")

print("Обычная отправка формы трекера (без скриптов)")
track(gm, torin, 20, op="set_hp")
track(gm, torin, 3, "key-form", headers={})
r = track(gm, torin, 3, "key-form", headers={})
ok(r.status_code == 302 and hp(torin) == 17, "повтор — переход на «Отряд», урон один раз: 17")

print("Отказ не занимает номер")
ok(track(pl, torin, 4, "key-c").status_code == 403, "сессия не идёт — игроку 403")
ok(not q("SELECT 1 FROM request_keys WHERE key='key-c'"), "номер отказанного запроса не записан")
track(gm, torin, 4, "key-c")
ok(hp(torin) == 13, "тот же номер после отказа работает: 13")

print("Трекер НПС")
gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "set_hp", "n": "7"})
for _ in range(2):
    r = gm.post(f"/npc/{npc}/track", data={"csrf_token": gm.t, "op": "damage", "n": "2", "rk": "key-npc"}, headers=FETCH)
ok(r.status_code == 200 and npc_hp() == 5, "НПС: два запроса с одним номером — урон один раз: 5")

print("Окно «Действие»")
track(gm, elara, 15, op="set_hp")
form = {"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Проверка", "effect": "damage", "amount": "4",
        "target": f"pc:{elara}", "next": f"/campaign/{cid}/party#combat", "rk": "key-act"}
r1 = gm.post(f"/campaign/{cid}/action", data=form)
ok(r1.status_code == 302 and hp(elara) == 11, "действие с уроном 4 записано: 11")
log1 = len(q("SELECT id FROM log_entries WHERE campaign_id=?", (cid,)))
r2 = gm.post(f"/campaign/{cid}/action", data=form)
ok(r2.status_code == 302 and r2.headers["Location"].endswith("/party#combat"), "повтор ведёт туда же — на «Отряд»")
ok(hp(elara) == 11 and len(q("SELECT id FROM log_entries WHERE campaign_id=?", (cid,))) == log1, "повтор: хиты и лог не изменились")
r3 = gm.post(f"/campaign/{cid}/action", data=form, headers=FETCH)
ok(r3.get_json() == {"ok": True, "dup": True} and hp(elara) == 11, "запросу из скрипта на повтор — ответ «уже записано»")
gm.post(f"/campaign/{cid}/action", data=dict(form, rk="key-act-2"))
ok(hp(elara) == 7, "новый номер — действие применено снова: 7")

print("Старые номера убираются")
x("UPDATE request_keys SET created_at='2020-01-01 00:00:00' WHERE key='key-a'")
track(gm, torin, 1, "key-new")
ok(not q("SELECT 1 FROM request_keys WHERE key='key-a'"), "номер старше суток удалён")

print("ALL OK")
