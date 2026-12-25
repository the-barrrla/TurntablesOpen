"""Герой без сознания (F-010): у игрока кнопка «Действие» погашена и подписана, отказ окна «Действие» объясняет причину,
а полоса хода не обещает ни действий, ни реакций, ни движения. Мастеру за героя действовать можно, как и было."""
import json
import re

from common import *
import seed  # noqa: F401

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_name": "Гоблин", "enemy_count": 1, "enemy_hp": 7}])})
LINK = f'href="/campaign/{cid}/action?actor=pc:{torin}"'
page = lambda c, url: c.get(url).get_data(as_text=True)      # noqa: E731
panel = lambda c, who=torin: c.get(f"/campaign/{cid}/turn/panel?actor=pc:{who}").get_json()      # noqa: E731


def hp(n):
    with A.app.test_request_context():
        st = A.load_char_state(torin)
        st["hp"] = n
        A.save_char_state(torin, st)
        A.bump(cid)
        A.get_db().commit()


ok(LINK in page(pl, f"/campaign/{cid}/party") and panel(pl)["econ"]["action"]["left"] == 1 and not panel(pl)["down"], "на ногах: кнопка «Действие» ведёт в окно, в полосе хода действие есть")

hp(0)
html = page(pl, f"/campaign/{cid}/party")
ok(LINK not in html and "Без сознания: действий нет" in html and re.search(r'<button type="button" class="btn" disabled>[^<]*<svg[^>]*>.*?</svg>\s*Действие</button>', html, re.S),
   "без сознания: кнопка «Действие» погашена и подписана, ссылки в окно нет")
r = pl.get(f"/campaign/{cid}/action?actor=pc:{torin}")
ok(r.status_code == 403 and "Персонаж без сознания и не может действовать." in r.get_data(as_text=True) and "Сюда вам нельзя" not in r.get_data(as_text=True),
   "прямой адрес окна: отказ с причиной, а не «Сюда вам нельзя»")
p = panel(pl)
e = p["econ"]
ok(p["down"] and (e["action"]["left"], e["bonus"]["left"], e["reaction"]["left"]) == (0, 0, 0) and e["reaction"]["why"] == "Без сознания",
   f"полоса хода: действий, бонусных и реакций нет: {e['action']} {e['bonus']} {e['reaction']}")
items = [i for g in p["groups"].values() for i in g]
ok(items and all(not i["ok"] and i["why"] == "без сознания" for i in items), "всё в списках серое с причиной «без сознания»")
ok(e["move"]["ft"] == 0 and e["move"]["why"] == "Без сознания", f"и идти нельзя: {e['move']['ft']} {e['move']['why']}")
g = panel(gm)
ok(not g["down"] and g["econ"]["action"]["left"] == 1 and gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").status_code == 200, "Мастер за героя без сознания действует, как раньше")
ok(f'href="/campaign/{cid}/action?actor=pc:{elara}"' in page(pl2, f"/campaign/{cid}/party") and not panel(pl2, elara)["down"], "у героя на ногах рядом ничего не изменилось")
r = pl.get(f"/campaign/{cid}/edit")
ok(r.status_code == 403 and "Сюда вам нельзя." in r.get_data(as_text=True), "обычный отказ без пояснения остался прежним")

hp(5)
ok(LINK in page(pl, f"/campaign/{cid}/party") and not panel(pl)["down"] and panel(pl)["econ"]["action"]["left"] == 1, "вернулись хиты — кнопка и действие на месте")
print("ALL OK")
