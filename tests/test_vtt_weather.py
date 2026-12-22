"""Поле, фаза 11: погода на поле (вид, сила, сильный ветер), подсказки правил Мастеру и в прицеле, «Погода без частиц»,
тонировка дня и ночи у полей «по календарю», права."""
import sys

from vtt_util import *
import seed  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import vtt_weather as VW  # noqa: E402

ok(VW.clean({"k": "rain"}) == {"k": "rain", "p": 2, "wind": False} and VW.clean({"k": ""}) is None and VW.clean({"k": "", "wind": True})["wind"] and VW.clean({"k": "lava"}) is None and VW.clean(None) is None,
   "погода из настроек: сила по умолчанию — обычная; «ясно» без ветра — погоды нет; неизвестный вид не принимается")
ok(VW.title_of(VW.clean({"k": "storm", "wind": True})) == "Ливень, сильный ветер" and VW.title_of(VW.clean({"k": "", "wind": True})) == "Сильный ветер" and VW.title_of(None) == "Ясно", "название погоды")
ok(len(VW.rules_of(VW.clean({"k": "storm", "wind": True}))) == 2 and VW.rules_of(VW.clean({"k": "rain"})) == [] and VW.rules_of(None) == [], "правила: ливень и ветер — две подсказки, дождь — ни одной")
ok([VW.tint_of("calendar", h * 60) for h in (4, 5, 12, 18, 21, 23)] == ["night", "dawn", "", "dusk", "night", "night"] and VW.tint_of("bright", 0) == "" and VW.tint_of("calendar", None) == "",
   "тонировка — только у света «По календарю»: рассвет, день, вечер, ночь")

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Перевал", w=1400, h=980, name="Перевал 20x14.png", publish=True)
W = f"/map/{mid}/weather"
tv = tv_client(gm)
P(gm, f"/map/{mid}/tv", action="show")


def wx(c):
    return state(c, mid).get_json()["field"].get("weather")


ok(wx(gm) is None and wx(pl) is None, "по умолчанию погоды нет")
j = J(gm, W, kind="storm", power="3")
ok(j["ok"] and wx(gm)["k"] == "storm" and wx(gm)["p"] == 3 and wx(gm)["wind"] is False and wx(gm)["title"] == "Ливень" and len(wx(gm)["rules"]) == 1 and "слегка заслонено" in wx(gm)["rules"][0],
   "Мастер включил ливень: вид, сила и подсказка правил")
ok(wx(pl)["k"] == "storm" and wx(tv)["p"] == 3 and "rules" not in wx(pl) and "rules" not in wx(tv), "игроки и телевизор видят погоду; подсказки правил — только Мастеру")
ok(J(gm, W, kind="blizzard")["ok"] and wx(gm)["wind"] is True and wx(gm)["p"] == 2 and len(wx(gm)["rules"]) == 2, "метель приходит с сильным ветром — две подсказки")
ok(J(gm, W, kind="blizzard", wind="0")["ok"] and wx(gm)["wind"] is False, "ветер у метели можно выключить")
ok(P(gm, W, kind="lava").status_code == 400 and P(pl, W, kind="rain").status_code in (302, 403) and P(tv, W, kind="rain").status_code in (302, 403), "неизвестной погоды нет; игрок и телевизор погоду не меняют")
ok(q("SELECT COUNT(*) AS n FROM vtt_ops WHERE map_id = ? AND kind = 'field' AND label LIKE 'Погода: метель%'", (mid,))[0]["n"] == 2, "каждая смена погоды — операция поля: экраны узнают о ней при опросе")

# ---------- сильный ветер в подсказках атаки ----------
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
(gob,) = add(gm, mid, [["mon", "srd:goblin", 1]], x=595, y=175)
a0 = gm.get(f"/map/{mid}/aim", query_string={"from": hero, "to": gob}).get_json()
J(gm, W, kind="", wind="1")
a1 = gm.get(f"/map/{mid}/aim", query_string={"from": hero, "to": gob}).get_json()
ok(not any(x["k"] == "wind" for x in a0["hints"]) and any(x["k"] == "wind" and x["sign"] == "dis" and x.get("ranged") for x in a1["hints"]) and wx(gm)["title"] == "Сильный ветер",
   "один только сильный ветер: в прицеле — помеха дальнобойным атакам оружием")

# ---------- «Погода без частиц» и «ясно» ----------
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"quiet": True}), cid))
J(gm, W, kind="snow")
ok(wx(pl).get("quiet") is True and wx(tv).get("quiet") is True, "«Погода без частиц»: экраны получают пометку — частицы не рисуются")
x("UPDATE campaigns SET vtt = '{}' WHERE id = ?", (cid,))
ok("quiet" not in wx(pl), "«Погода без частиц» выключена — пометки нет")
ok("Погода без частиц" in gm.get(f"/campaign/{cid}/edit").get_data(as_text=True), "выключатель «Погода без частиц» — в настройках кампании")
ok(J(gm, W, kind="", wind="0")["ok"] and wx(gm) is None and wx(pl) is None, "«Ясно»: погоды снова нет")

# ---------- день и ночь ----------
J(gm, f"/map/{mid}/light", action="global", ambient="calendar")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (23 * 60, cid))
ok(wx(pl) == {"k": "", "p": 0, "wind": False, "tint": "night"} and wx(tv)["tint"] == "night", "поле «по календарю» ночью: синяя тонировка у игроков и на телевизоре")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (12 * 60, cid))
ok(wx(pl) is None, "днём тонировки нет")
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (19 * 60, cid))
J(gm, W, kind="rain")
ok(wx(pl)["tint"] == "dusk" and wx(pl)["k"] == "rain", "вечер и дождь вместе")
h = gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True)
ok('data-vtt-menu="weather"' in h and "vtt-weather.js" in h and "vtt-weather.js" in tv.get("/tv").get_data(as_text=True), "«Погода» — в меню поля; модуль погоды загружается и на телевизоре")
print("ALL OK")
