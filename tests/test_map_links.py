"""Связанные карты: регион, другое время, другой слой. Запуск: python tests/test_map_links.py"""
import json

from vtt_util import *
import seed
from world_util import head, pic, send, world
from turntables import world_data as WD

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
db = lambda sql, *a: q(sql, a)
spots = [{"id": -1, "x": .3, "y": .4, "title": "Харомар", "kind": "city"}, {"id": -2, "x": .6, "y": .5, "title": "Логово", "kind": "dungeon", "hidden": 1}]
mid = send(gm, f"/campaign/{cid}/world", world(), title="Остивик", places=spots, miles="640").get_json()["mid"]
last = lambda: db("SELECT * FROM map_worlds ORDER BY map_id DESC LIMIT 1")[0]
page = lambda c, m: c.get(f"/campaign/{cid}/map?m={m}").get_data(as_text=True)
link = lambda c, m, **f: c.post(f"/map/{m}/link", data={"csrf_token": c.t, **f})
publish = lambda m: gm.post(f"/map/{m}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})


def cfg(url):
    t = gm.get(url).get_data(as_text=True)
    return json.loads(t.split("data-wm-cfg>")[1].split("</script>")[0])


print("— регион —")
c = cfg(f"/campaign/{cid}/world/new?region={mid}&box=0.2,0.2,0.6,0.6")
ok(c["from"]["how"] == "region" and c["from"]["world"] == f"/map/{mid}/world" and c["link"]["parent"] == mid, "редактор знает, какой кусок и какой карты увеличить")
ok("from" not in cfg(f"/campaign/{cid}/world/new?region={mid}&box=0.6,0.2,0.2,0.6"), "негодная рамка — обычная новая карта")
reg = send(gm, f"/campaign/{cid}/world", world(), title="Харомар и окрестности", miles="256", **{k: str(v) for k, v in c["link"].items()}).get_json()["mid"]
w = last()
ok(w["parent"] == mid and w["rel"] == "region" and w["box"].startswith("0.2"), "связь записана")
t = page(gm, mid)
ok('class="cm-reg"' in t and "width: 40.0%" in t, "на карте мира — рамка региона")
ok('class="chips cm-maps"' not in t, "регион не занимает отдельную вкладку")
ok("← Остивик" in page(gm, reg), "с региона есть путь назад")
publish(mid)
ok("Харомар и окрестности" not in page(pl, mid), "закрытого региона игрок не видит")
publish(reg)
ok("Харомар и окрестности" in page(pl, mid) and "data-cm-region" not in page(pl, mid), "открытый видит, создавать карты не может")

print("— другое время —")
r = link(gm, mid, rel="epoch", name="До войны", when="before", **{f"n_{mid}": "После войны"})
old = last()
ok(r.status_code == 302 and r.headers["Location"].endswith(f"/map/{old['map_id']}/draw"), "копия открывается в редакторе")
ok(old["parent"] == mid and old["rel"] == "epoch" and old["rel_name"] == "До войны", "копия знает своё время")
ok({p["t"] for p in head(gm, f"/map/{old['map_id']}/world")[0]["places"]} == {"Харомар", "Логово"}, "места переехали")
t = page(gm, mid)
bar = t.split('aria-label="Время"')[1].split("</nav>")[0]
ok(bar.index("До войны") < bar.index("После войны"), "раньше — слева, у первой карты своё название")
ok("data-cm-cmp" in t, "времена можно сравнить")
ok("До войны" not in page(pl, mid) and "data-cm-cmp" not in page(pl, mid), "неоткрытое прошлое игрокам не выдаётся")
link(gm, old["map_id"], rel="epoch", name="Через сто лет", when="after")
far = last()
ok(far["parent"] == mid, "третье время встаёт в тот же ряд, даже если создать его из второго")
bar = page(gm, far["map_id"]).split('aria-label="Время"')[1].split("</nav>")[0]
ok(bar.index("До войны") < bar.index("После войны") < bar.index("Через сто лет"), "три времени по порядку")
link(gm, mid, rel="epoch", name="", **{f"n_{old['map_id']}": "Золотой век"})
ok(db("SELECT rel_name FROM map_worlds WHERE map_id = ?", old["map_id"])[0]["rel_name"] == "Золотой век" and last()["map_id"] == far["map_id"], "без имени новой карты меняются только названия")
ok(link(pl, mid, rel="epoch", name="Моё").status_code == 403, "игрок времён не заводит")

print("— другой слой —")
r = link(gm, mid, rel="plane", how="under", name="Подземье", **{f"n_{mid}": "Наверху"})
c = cfg(r.headers["Location"])
ok(c["from"]["how"] == "under" and c["style"] == "under" and c["name"] == "Подземье" and c["link"]["rel"] == "plane", "пещеры копает редактор: стиль, имя, связь")
deep = send(gm, f"/campaign/{cid}/world", world(look={"deep": 1}), title="Подземье", style="under", miles="640", **{k: str(v) for k, v in c["link"].items()}).get_json()["mid"]
bar = page(gm, deep).split('aria-label="Слой"')[1].split("</nav>")[0]
ok("Наверху" in bar and "Подземье" in bar, "переключатель слоёв")
ok(cfg(f"/map/{deep}/draw")["above"] == f"/map/{mid}/world", "у готовых пещер известна карта над ними")
link(gm, mid, rel="plane", how="same", name="Царство Теней", style="dark")
ok(last()["style"] == "dark" and last()["rel"] == "plane", "та же земля в другом облике")
with A.app.app_context():
    wd = A.world_of(deep)
    ok(wd.terrain_at(.5, .5) == "under" and wd.terrain_at(.02, .02) == "under", "под землёй местность — Подземье, скала — не море")
    lay = bytearray(wd.layers)
wd.layers = bytes(lay)
import numpy as np
h = np.frombuffer(wd.layers[:WD.N * 2], "<i2").copy()
h[WD.GW * 125 + 200] = int(-.07 * WD.HK)
wd.layers = h.tobytes() + wd.layers[WD.N * 2:]
ok(wd.terrain_at(.5011, .501) == "sea", "мелкая вода под землёй — озеро")

print("— удаление первой карты —")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "delete"})
rows = {r["map_id"]: r for r in db("SELECT * FROM map_worlds")}
ok(rows[old["map_id"]]["parent"] is None and rows[far["map_id"]]["parent"] == old["map_id"], "времена держатся вместе: первой стала следующая")
ok("Золотой век" in page(gm, far["map_id"]).split('aria-label="Время"')[1].split("</nav>")[0], "и названия остались")
ok(gm.get(f"/campaign/{cid}/map?m={reg}").status_code == 200, "регион живёт сам по себе")
print("ALL OK")
