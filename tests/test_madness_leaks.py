"""Тайна безумия: другие игроки и телевизор видят только «Не в себе», о причуде и об отказе её играть — ничего; откуда безумие,
не видит и хозяин героя."""
import json

from common import *
import seed  # noqa: F401
from leak_roads import Roads

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # герой игрока pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # герой игрока pl2
F = {"X-Requested-With": "fetch"}
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * 1440 + 20 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    r = c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
    assert r.status_code == 200, (url, r.status_code, r.get_data(as_text=True)[:300])
    return r


def seen(c):
    for p in c.get("/live").get_json()["prompts"]:
        if p["type"] == "affnote":
            post(c, p["url"])


SRC, SEE, NAME = "Идол Ларошей", "Отец стоит среди живых", "Подозрения"
QUIRK, TAIL = "Крысы шепчут мне правду", "Стоит только прислушаться"
last = lambda: q("SELECT id FROM afflictions ORDER BY id DESC")[0]["id"]
R = Roads(cid, (torin, elara),
          [f"/campaign/{cid}/action?actor=pc:{torin}", f"/campaign/{cid}/action?actor=pc:{elara}&target=pc:{torin}", "/search?q=Крысы", f"/campaign/{cid}/log?q=Отец",
           f"/campaign/{cid}/party?tab=log", f"/campaign/{cid}/party?tab=table", f"/campaign/{cid}/party?tab=fight", f"/campaign/{cid}/afflictions?view=mad", f"/campaign/{cid}/rolls"],
          who=(("хозяин", pl), ("другой игрок", pl2), ("телевизор", tv)))
OTHERS = (("другой игрок", pl2), ("телевизор", tv))

# ---------- ужас ----------
rid = post(gm, f"/campaign/{cid}/horror", hero=[torin, elara], dc="29", note="Крышка сдвинулась.").get_json()["aff"].split(":")[1]
R.nobody("ужас: спасбросок ждёт", "Сл 29", '"dc": 29', "Невыносимо")
said = json.dumps(post(pl, pl.get("/live").get_json()["rolls"][0]["url"], die1="3").get_json(), ensure_ascii=False)
post(pl2, pl2.get("/live").get_json()["rolls"][0]["url"], die1="4")
ok("провал" not in said.lower() and "29" not in said, f"ответ на бросок не говорит, провал ли это: {said}")
R.nobody("ужас: бросили", "Сл 29", '"dc": 29', "провал на")
post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply", **{f"do_{torin}": "long", f"do_{elara}": "none", "how": "self"})
R.nobody("Мастер впишет сам: у игроков ничего", "Свести с ума", "Торин: долгое безумие", "Долгое безумие", "madroll")

# ---------- долгое безумие ----------
hid = q("SELECT id FROM gm_hints WHERE kind = 'madroll' AND status = 'open'")[0]["id"]
post(gm, f"/campaign/{cid}/afflictions/madness", kind="long", hero=torin, hid=str(hid), src=SRC, row_long="21", dur_long="7", words_long=SEE + ".")
R.nobody("безумие: откуда и сколько, не знает и хозяин", SRC, "70 часов", "2 дня 22 ч", "42000", "4200")
R.nobody("безумие: другие видят только «Не в себе»", NAME, SEE, "Долгое безумие", "Торин: долгое безумие", "Не верьте никому", "Не хочу это играть", who=OTHERS)
ok(R.scan(pl, SEE) and R.scan(pl2, "Не в себе") and R.scan(tv, "Не в себе"), "хозяин читает, что с ним; остальные видят «Не в себе»")
seen(pl)
raw = json.dumps([dict(r) for r in q("SELECT data FROM character_state WHERE character_id = ?", (torin,))], ensure_ascii=False)
ok(SRC not in raw and SEE not in raw, "в состоянии героя тайны нет")

# ---------- бой ----------
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [str(torin), str(elara)],
                                         "enemies": json.dumps([{"enemy_pick": "Капитан бандитов", "enemy_count": "1", "hp_mode": "std"}])})
R.nobody("в бою", SRC, "70 часов")
R.nobody("в бою другие видят только «Не в себе»", NAME, SEE, "Не верьте никому", who=OTHERS)
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})

# ---------- «Не хочу это играть» ----------
post(pl, f"/affliction/{last()}/refuse")
R.nobody("отказ: другие ничего не знают", NAME, SEE, "Не хочу это играть", "Не в себе", who=OTHERS)
post(gm, f"/affliction/{last()}/answer", what="none")
R.nobody("безумия не будет: другие не узнали", NAME, SEE, "безумия не будет", "Этого не будет", who=OTHERS)
seen(pl)

# ---------- причуда ----------
post(gm, f"/campaign/{cid}/afflictions/madness", kind="forever", hero=torin, src=SRC, row_forever="71", words_forever=f"{QUIRK}. {TAIL}.")
R.nobody("причуда: откуда, не знает и хозяин", SRC)
R.nobody("причуда: её видят только игрок и Мастер", QUIRK, TAIL, "ессрочное безумие", "Новая слабость", "безумие, видите вы", who=OTHERS)
ok(any(p == f"/character/{torin}" for p, _ in R.scan(pl, QUIRK)), "у хозяина — в листе")
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{last()}", tv="1")
R.nobody("причуда прошла: другие ничего не заметили", QUIRK, TAIL, "Слабость ушла", "Отпустило", "отпустило", who=OTHERS)
print("ALL OK")
