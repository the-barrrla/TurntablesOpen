"""Тайна яда: пока Мастер не раскрыл его, названия, источника, сложности и срока нет ни на одной дороге игроков и телевизора."""
import json

from common import *
import seed  # noqa: F401
from leak_roads import Roads

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]          # герой игрока pl
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]          # герой игрока pl2
F = {"X-Requested-With": "fetch"}
DAY = 1440
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY + 20 * 60, cid))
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


SECRET = ("лёзы вдовы", "Кубок у камина", "Сл 28", "9к8")
FEEL = "Язык немеет, свет режет глаза."
post(gm, f"/campaign/{cid}/afflictions/own-poison", name="Слёзы вдовы", kind="ingested", ab="con", dc="28", dice="9к8", half="1", conds=["poisoned", "blinded"], n="3", unit="2", feel=FEEL)
own = f"own-{q('SELECT id FROM affliction_own WHERE name = ?', ('Слёзы вдовы',))[0]['id']}"
R = Roads(cid, (torin, elara),
          [f"/campaign/{cid}/action?actor=pc:{torin}", f"/campaign/{cid}/action?actor=pc:{elara}&target=pc:{torin}", "/search?q=вдовы", f"/campaign/{cid}/log?q=вдовы",
           f"/campaign/{cid}/party?tab=log", f"/campaign/{cid}/party?tab=table", f"/campaign/{cid}/afflictions?view=list:psn", f"/campaign/{cid}/afflictions?view=psn",
           f"/campaign/{cid}/afflictions?view=reveal:1"],
          who=(("хозяин", pl), ("другой игрок", pl2), ("телевизор", tv)))
R.nobody("до отравления", *SECRET, FEEL)

post(gm, f"/campaign/{cid}/afflictions/poison", psn=own, at="midnight", hero=[torin], src="Кубок у камина")
aid = q("SELECT id FROM afflictions ORDER BY id DESC")[0]["id"]
R.nobody("яд ждёт полуночи", *SECRET, FEEL, "яд подействовал")
ok(R.scan(gm, "лёзы вдовы"), "а Мастер его видит")
raw = json.dumps([dict(r) for r in q("SELECT data FROM character_state WHERE character_id = ?", (torin,))], ensure_ascii=False)
ok("вдовы" not in raw, "в состоянии героя тайны нет")

post(gm, f"/campaign/{cid}/time", action="add", minutes=str(4 * 60))
R.nobody("полночь, Мастеру пришла полоса", *SECRET, FEEL, "яд подействовал")
go = post(gm, f"/campaign/{cid}/afflictions/dose", ids=str(aid)).get_json()["go"]
R.nobody("спасбросок ждёт", *SECRET, FEEL)
row = pl.get("/live").get_json()["rolls"][0]
said = json.dumps(post(pl, row["url"], die1="2", die2="2").get_json(), ensure_ascii=False)
ok(not any(w in said for w in SECRET) and "провал" not in said.lower(), "ответ на бросок не говорит, провал ли это")
post(gm, f"/campaign/{cid}/afflictions/save/{go.split(':')[1]}", do="apply", **{f"a{torin}": "5"}, feel=FEEL)
R.nobody("яд действует", *SECRET, "дн.)", "3 дня")
R.nobody("самочувствие — только хозяину", FEEL, who=(("другой игрок", pl2), ("телевизор", tv)))
ok(FEEL in R.text(pl, f"/character/{torin}")[1], "хозяин читает, что чувствует")
seen(pl)
R.nobody("карточка прочитана", *SECRET)

seen(pl)
post(gm, f"/affliction/{aid}/reveal", who=[torin], tell_name="1", words="На дне кубка осадок.")
ok(R.scan(pl, "лёзы вдовы"), "хозяин теперь знает название")
R.nobody("источник и сложность не рассказали", *SECRET[1:])
R.nobody("чужим не рассказали", *SECRET, "На дне кубка", who=(("другой игрок", pl2), ("телевизор", tv)))

# ---------- флакон: неопознанный яд не выдаёт себя ни в сумке, ни в выгрузке ----------
post(gm, f"/campaign/{cid}/afflictions/cure", item=f"aff:{aid}")
ok(R.scan(pl, "лёзы вдовы"), "яд прошёл, а название осталось в «Известных ядах» хозяина")
x("UPDATE afflictions SET stage = 'past', data = json_remove(data, '$.told')"), x("DELETE FROM hero_notices"), x("DELETE FROM log_entries")
post(gm, f"/campaign/{cid}/afflictions/flask", psn=own, to=elara, qty="1", shut="1", shown="Мутный флакон")
it = q("SELECT id FROM items WHERE owner_id = ? AND name = 'Мутный флакон'", (elara,))[0]["id"]
R.all.append(f"/item/{it}/edit")
R.nobody("флакон в сумке", *SECRET, "true_", "Проглатываем", "Подсыпать", "яд и противоядие")
post(pl2, f"/item/{it}/identify", how="sip")
R.nobody("глоток сделан", *SECRET, "глоток из флакона")
print("ALL OK")
