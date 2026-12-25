"""Тайна ликантропии: ни на одном адресе сайта игрок и телевизор не видят того, чего Мастер не открыл (tests/leak_roads.py)."""
import json
import sys

from common import *
import seed
from leak_roads import Roads

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin, elara = (q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара"))
F = {"X-Requested-With": "fetch"}
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "Экран", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "Экран", "password": "secret12"})
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * 1440 + 20 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})


def post(c, url, **kw):
    r = c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
    assert r.status_code == 200, (url, r.status_code, r.get_data(as_text=True)[:200])
    return r.get_json()


OWN, SRC, GOAL = "Выдра-перевёртыш", "Омут за старой гатью", "Утащи серебряный колокольчик"
ALL = ("ыдра-перев", "старой гатью", "серебряный колокольчик")
BODY = ("Перемены в теле", "нюхает след")
go = post(gm, f"/campaign/{cid}/afflictions/lyc-own", name=OWN, beast="выдра", ab="str", score="18", ac="1", dc="27", walk="35", atk1="Хвост", dice1="1к6", in1="both", immune="1", keen="smell", dark="all", do="curse")["go"]
post(gm, f"/campaign/{cid}/moon", left="0", cycle="30", nights="1", warn="3")
LOOSE = [f"/campaign/{cid}/action?actor=pc:{torin}", f"/campaign/{cid}/action?actor=pc:{elara}&target=pc:{torin}", "/search?q=выдра", "/search?q=гать", f"/campaign/{cid}/log?q=выдра", f"/campaign/{cid}/party?tab=log",
         f"/campaign/{cid}/party?tab=table"] + [f"/campaign/{cid}/afflictions?view={v}" for v in ("list:lyc", "lyc", "lyc-sign:1", "lyc-form:1", "lyc-pact:1", "moon", "own-lyc:1", "now")]
host, other, screen = ("хозяин", pl), ("другой игрок", pl2), ("телевизор", tv)
ROADS = Roads(cid, (torin, elara), LOOSE, who=(host, other, screen))
PART = sys.argv[1] if len(sys.argv) > 1 else ""
post(gm, f"/campaign/{cid}/afflictions/lyc", lyc=go.split(":")[1], hero=torin, how="now", src=SRC)
aid = q("SELECT id FROM afflictions")[0]["id"]
found = lambda c, *w: {b[1] for b in ROADS.scan(c, *w)}

if PART in ("", "hidden"):
    ok(found(gm, *ALL[:2]) == set(ALL[:2]), "Мастер своё видит")
    ROADS.nobody("скрыто, полнолуние", *ALL, *BODY, "СИЛ 18", "полнолуние</b>", "полнолуние. ")
if PART in ("", "night"):
    post(gm, f"/affliction/{aid}/lyc/form", form="beast", see="night", by="moon")
    ROADS.nobody("ночь без памяти", *ALL, *BODY, "без памяти", "Облик: ")
if PART in ("", "signs"):
    post(gm, f"/affliction/{aid}/lyc/signs", sign=["dream", "steel", "power", "sense"], words="Герой нюхает след.")
    ROADS.nobody("знаки", *ALL)
    ROADS.nobody("знаки, чужие", "нюхает след", "Перемены в теле", who=(screen,))
    bad = [b for b in ROADS.scan(pl2, *BODY) if not b[0].startswith(f"/character/{torin}")]
    ok(not bad, f"другому игроку знаков не показывают: {bad[:5]}")
if PART in ("", "form"):
    post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="goal", goal=GOAL, see="all")
    ROADS.nobody("облик на виду", *ALL[:2])
    ok(found(pl, ALL[2]) and not found(gm, "ничего такого"), "цель у хозяина есть")
    ROADS.nobody("цель, чужие", ALL[2], who=(other, screen))
print("ALL OK")
