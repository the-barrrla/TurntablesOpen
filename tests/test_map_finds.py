"""Тайна у места на карте мира (static/worldmap/finds.js, map_places.secret): хранится, видна только Мастеру, переживает правку и копию."""
from vtt_util import *
from world_util import *
import seed

gm, cid = client("gm", admin=True, create=False), seed.cid
pl = client("pl", create=False)
SPOT = {"id": -1, "x": .4, "y": .5, "title": "Круг камней", "kind": "temple", "hidden": 1, "note": "", "secret": "Один камень тёплый."}
j = send(gm, f"/campaign/{cid}/world", world(), title="Край", miles="400", places=[SPOT]).get_json()
mid = j["mid"]
DATA = f"/map/{mid}/data"
spot = lambda c: next((p for p in c.get(DATA).get_json()["places"] if p["title"] == "Круг камней"), None)      # noqa: E731
text = lambda c, url: json.dumps(c.get(url).get_json(), ensure_ascii=False)      # noqa: E731
p = spot(gm)
ok(p and p["secret"] == "Один камень тёплый." and p["hidden"], "находка сохранилась с тайной, от игроков скрыта")
ok(head(gm, f"/map/{mid}/world")[0]["places"][0]["secret"] == "Один камень тёплый.", "редактор получает тайну обратно")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
gm.post(f"/map/{mid}/path", data={"csrf_token": gm.t, "x": ".4", "y": ".5", "label": ""}, headers=FETCH)
ok(spot(pl) is None and "тёплый" not in text(pl, DATA), "игрок рядом с находкой её не видит")
E = f"/map/{mid}/place"
J(gm, E, action="edit", id=p["id"], title="Круг камней", kind="temple", note="Семь камней на холме")
ok(spot(gm)["secret"] == "Один камень тёплый." and not spot(gm)["hidden"], "правка без поля «Тайна» её не стирает")
seen = spot(pl)
ok(seen and seen["note"] == "Семь камней на холме" and "secret" not in seen and "тёплый" not in text(pl, DATA), "открыли — игрок видит место и заметку, тайны нет")
ok("тёплый" not in pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), "на странице игрока тайны тоже нет")
P(gm, f"/map/{mid}/copy", cid=cid)
rows = q("SELECT secret FROM map_places WHERE title = 'Круг камней' ORDER BY id")
ok([r["secret"] for r in rows] == ["Один камень тёплый."] * 2, "копия карты несёт тайну с собой")
J(gm, E, action="edit", id=p["id"], title="Круг камней", kind="temple", secret="")
ok("secret" not in spot(gm), "пустое поле «Тайна» её убирает")
print("ALL OK")
