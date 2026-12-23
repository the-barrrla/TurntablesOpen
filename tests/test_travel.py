"""Путешествие по карте мира: расчёт перехода (темп, дни, форсированный марш, труднопроходимая местность, высокогорье),
масштаб карты (ширина или расстояние между местами), расчёт от места отряда, «Отряд сюда» с переводом времени мира, права."""
import sys

from vtt_util import *
import seed  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import travel as T  # noqa: E402

# ---------- сам расчёт ----------
p = T.plan(72)
ok(p["days"] == 3 and p["time"] == 24 and p["minutes"] == 2 * 1440 + 480 and p["nights"] == 2 and p["saves"] == [] and "72 мили, обычный темп: 3 дня" in T.summary(p),
   "приёмка ТЗ: 72 мили обычным темпом — 3 дня; прибытие — через двое суток и 8 часов")
p = T.plan(60, hours=10)
ok(p["days"] == 2 and p["saves"] == [{"hour": 9, "dc": 11}, {"hour": 10, "dc": 12}] and any("Сл 11 после 9-го часа, Сл 12 после 10-го часа" in s for s in T.notes(p)),
   "приёмка ТЗ: 10 часов марша в день — два спасброска: Сл 11 после 9-го часа и Сл 12 после 10-го")
ok(T.plan(30, "fast")["time"] == 7.5 and T.plan(30, "fast")["days"] == 1 and T.plan(18, "slow")["time"] == 9 and T.plan(18, "slow")["days"] == 2, "быстрый темп — 4 мили в час, медленный — 2")
ok(T.plan(24, difficult=True)["days"] == 2 and T.plan(24, high=True)["days"] == 2 and T.plan(24, difficult=True, high=True)["days"] == 4, "труднопроходимая местность и высокогорье — вдвое дольше каждое")
ok(T.plan(0)["days"] == 0 and T.summary(T.plan(0)) == "Отряд уже здесь." and "2 ч 30 мин" in T.summary(T.plan(7.5)) and T.plan(7.5)["minutes"] == 150, "ноль миль и короткий переход — в часах и минутах")
ok(T.plan(27, hours=9)["days"] == 1 and any("после 9-го часа" in s for s in T.notes(T.plan(27, hours=9))) and not any("марш" in s for s in T.notes(T.plan(12, hours=12))),
   "форсированный марш подсказывается, только когда в день и правда идут больше восьми часов")
ok(T.miles_text(1) == "1 миля" and T.miles_text(72) == "72 мили" and T.miles_text(100) == "100 миль" and T.miles_text(7.5) == "7,5 мили", "мили по-русски")
ok(any("−5 к пассивному Восприятию" in s for s in T.notes(T.plan(30, "fast"))) and any("скрытно" in s for s in T.notes(T.plan(30, "slow"))) and any("2 ночи" in s for s in T.notes(T.plan(72))),
   "подсказки: темп, ночёвки, навигация")
p = T.plan(600, "fast", hours=24, difficult=True, high=True, speed=30)
ok(p["time"] == 20 and p["days"] == 1 and p["saves"] == [] and p["mode"] == "vehicle" and not p["difficult"] and not p["high"]
   and "600 миль, на транспорте (30 миль в час): 20 ч" in T.summary(p), "транспорт: своя скорость, местность и высокогорье не удлиняют путь — " + T.summary(p))
n = T.notes(p)
ok(any("не идёт пешком" in s for s in n) and not any(s.startswith(("Форсированный марш:", "Быстрый темп", "Труднопроходимая местность:", "Высокогорье (")) for s in n),
   "транспорт: нет штрафов пешего пути — темпа, форсированного марша и местности")
ok(T.plan(48, hours=24, speed=2)["days"] == 1 and T.plan(96, hours=8, speed=2)["days"] == 6 and "7,5 мили в час" in T.summary(T.plan(30, speed=7.5)),
   "парусник 2 мили в час: 48 миль за сутки, при 8 часах в день 96 миль — 6 дней; дробная скорость по-русски")
ok(T.speed_of("7,5") == 7.5 and T.speed_of(" 30 ") == 30 and T.speed_of("") is None and T.speed_of("0") is None and T.speed_of("быстро") is None and T.speed_of("5000") is None,
   "скорость транспорта: запятая, пустое, ноль и чушь")

# ---------- на карте ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
gm.post(f"/campaign/{cid}/map/upload", data={"csrf_token": gm.t, "title": "Побережье", "file": (png(), "m.png")}, content_type="multipart/form-data")
mid = q("SELECT id FROM campaign_maps WHERE kind = 'world'")[0]["id"]
START = 100 * 1440 + 8 * 60                       # восемь утра
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (START, cid))


def tr(c=None, **kw):
    return (c or gm).get(f"/map/{mid}/travel", query_string=kw)


def step(**kw):
    return gm.post(f"/map/{mid}/path", data=dict(kw, csrf_token=gm.t), headers=FETCH).get_json()


j = tr(x="0.5", y="0.5").get_json()
ok(j["ok"] and j["scale"] is False and "Масштаб карты не задан" in j["text"], "без масштаба сайт просит его задать")
ok(tr(pl, x="0.5", y="0.5").status_code in (302, 403) and pl.post(f"/map/{mid}/scale", data={"csrf_token": pl.t, "width": "700"}).status_code in (302, 403), "расчёт и масштаб — только Мастеру")
r = gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "700"}, headers=FETCH).get_json()
ok(r["ok"] and abs(r["mpp"] - 1) < 1e-9 and "700 миль" in r["text"], "масштаб по ширине карты: 700 миль на 700 пикселей")
ok(gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "ноль"}, headers=FETCH).status_code == 400, "нелепая ширина не принимается")
j = tr(x="0.5", y="0.5").get_json()
ok(j["scale"] is True and j.get("first") is True, "отряда на карте ещё нет — считать не от чего")
ok(step(x="0.1", y="0.5", label="Ривервью")["ok"] and q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == START, "первый шаг пути время мира не трогает")
x1 = 0.1 + 72 / 700
j = tr(x=str(x1), y="0.5").get_json()
ok(abs(j["miles"] - 72) < .05 and j["days"] == 3 and j["minutes"] == 2 * 1440 + 480 and "3 дня" in j["text"] and "прибытие" in j["text"] and ", к 16:00" in j["arrival"],
   f"72 мили от Ривервью: {j['text']}")
j = tr(x=str(x1), y="0.5", pace="fast", hours="10", difficult="1").get_json()
ok(j["time"] == 36 and j["days"] == 4 and len(j["saves"]) == 2 and any("Труднопроходимая" in s for s in j["notes"]), "быстрый темп по труднопроходимой местности, 10 часов в день")
j = tr(x=str(x1), y="0.5", mode="vehicle", speed="24", hours="24", pace="fast", difficult="1").get_json()
ok(j["ok"] and j["minutes"] == 180 and j["saves"] == [] and "на транспорте (24 мили в час): 3 ч" in j["text"] and not any("Труднопроходимая" in s for s in j["notes"]),
   "транспорт 24 мили в час: 72 мили за 3 часа, без штрафов пешего пути")
j = tr(x=str(x1), y="0.5", mode="vehicle", speed="").get_json()
ok(j["ok"] and j["minutes"] == 0 and "Впишите скорость транспорта" in j["text"], "транспорт без скорости — сайт просит её вписать")

# ---------- «Отряд сюда» с переводом времени ----------
wand = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', (SELECT MIN(id) FROM characters WHERE campaign_id = ?), 'Жезл молний', 'magic', 1, ?, '')",
         (cid, json.dumps({"charges": 1, "charges_max": 7, "recharge": "1к6+1", "recharge_when": "dawn"})))
r = step(x=str(x1), y="0.5", label="Старая шахта", travel="1", pace="normal", hours="8")
ok(len(q("SELECT 1 FROM item_prompts WHERE item_id = ? AND kind = 'recharge'", (wand,))) == 1, "рассвет в пути — окно зарядов «на рассвете»")
x("DELETE FROM item_prompts")
wt = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
last = q("SELECT * FROM map_path WHERE map_id = ? ORDER BY id DESC LIMIT 1", (mid,))[0]
ok(r["ok"] and wt == START + 2 * 1440 + 480 and last["world_time"] == wt and last["label"] == "Старая шахта", "«В путь»: время мира ушло на двое суток и 8 часов, шаг пути отмечен временем прибытия")
ok("16:00" in r["data"]["path"][-1]["when"], "в пути отряда — дата и время прибытия")
log = q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT 4", (cid,))
ok(any("Старая шахта" in e["text"] and "72 мили" in e["text"] and "3 дня" in e["text"] for e in log), "переход записан в лог")
r = step(x="0.9", y="0.5", label="Маяк")
ok(r["ok"] and q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == wt, "шаг без отметки «перевести время» часы мира не двигает")
r = step(x="0.8", y="0.5", label="Бухта", travel="1", mode="vehicle", speed="35", hours="24")             # 70 миль назад к западу
wt2 = q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"]
log = q("SELECT text FROM log_entries WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (cid,))
ok(r["ok"] and wt2 == wt + 120 and "на транспорте (35 миль в час)" in log[0]["text"], "«Отряд сюда» на транспорте: 70 миль за 2 часа, в логе — способ и скорость")
ok(not q("SELECT 1 FROM item_prompts WHERE item_id = ?", (wand,)), "два часа днём — рассвета не было, окна нет")
r = step(x="0.7", y="0.5", label="Мыс", travel="1", mode="vehicle", speed="")
ok(r["ok"] and q("SELECT world_time FROM campaigns WHERE id = ?", (cid,))[0]["world_time"] == wt2, "транспорт без скорости часы мира не двигает")

# ---------- масштаб по двум местам ----------
for title, px in (("Порт", 0.2), ("Форт", 0.4)):
    gm.post(f"/map/{mid}/place", data={"csrf_token": gm.t, "action": "add", "x": str(px), "y": "0.5", "title": title}, headers=FETCH)
ids = [r["id"] for r in q("SELECT id FROM map_places WHERE map_id = ? ORDER BY id", (mid,))]
r = gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "mode": "places", "a": ids[0], "b": ids[1], "miles": "28"}, headers=FETCH).get_json() if len(ids) == 2 else {"ok": False}
ok(r["ok"] and abs(r["mpp"] - 28 / 140) < 1e-9, "масштаб по двум местам: 140 пикселей — 28 миль")
ok(gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "mode": "places", "a": ids[0], "b": ids[0], "miles": "5"}, headers=FETCH).status_code == 400, "одно и то же место дважды — не масштаб")
h = gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("travel.js" in h and "Масштаб" in h and "data-cm-travel" in h and "140 миль" in h, "на странице карты — масштаб (140 миль в ширину) и блок перехода")
ok("data-cm-ruler" in h and 'id="cm-ruler"' in h and f"/map/{mid}/scale" in h, "у Мастера — линейка масштаба: кнопка, окно миль и адрес для неё")
gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "publish", "on": "1"})
hp = pl.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True)
ok("Побережье" in hp and "data-cm-travel" not in hp and "travel.js" not in hp and "/scale" not in hp and '"mpp": null' in hp, "игрок видит карту без масштаба и расчёта перехода")
ok("data-cm-ruler" not in hp and 'id="cm-ruler"' not in hp, "у игрока линейки масштаба нет")

# ---------- линейка: два конца шкалы, отмеченные на карте ----------
def line(c=None, **kw):
    return (c or gm).post(f"/map/{mid}/scale", data=dict(kw, csrf_token=(c or gm).t, mode="line"), headers=FETCH)


L = {"x1": "0.1", "y1": "0.1", "x2": repr(0.1 + 300 / 700), "y2": repr(0.1 + 400 / 490)}    # 300 и 400 пикселей — 500 по прямой
r = line(miles="50", **L).get_json()
ok(r["ok"] and abs(r["mpp"] - 0.1) < 1e-9 and "70 миль" in r["text"], f"линейка наискосок: 500 пикселей — 50 миль, вся карта 70 миль ({r.get('text')})")
ok(line(miles="7,5", x1="0.2", y1="0.5", x2="0.5", y2="0.5").get_json()["mpp"] == 7.5 / 210, "мили с запятой: 7,5 мили на 210 пикселей")
r = line(miles="10", x1="0.3", y1="0.3", x2="0.3", y2="0.3")
ok(r.status_code == 400 and "совпали" in r.get_json()["error"], "точки совпали — не масштаб")
ok(line(miles="", **L).status_code == 400 and line(miles="10", x1="0.1", y1="0.1").status_code == 400, "без миль или без второго конца — не принимается")
ok(line(miles="10", x1="1.5", y1="0.1", x2="0.2", y2="0.1").status_code == 400, "конец за краем карты не принимается")
ok(pl.post(f"/map/{mid}/scale", data={"csrf_token": pl.t, "mode": "line", "miles": "50", **L}).status_code in (302, 403), "линейка — только Мастеру")
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "clear": "1"}, headers=FETCH)
ok(tr(x="0.5", y="0.5").get_json()["scale"] is False, "масштаб можно убрать")
# ---------- своя навигация с ширмы ----------
gm.post(f"/map/{mid}/scale", data={"csrf_token": gm.t, "width": "700"}, headers=FETCH)
step(x="0.2", y="0.2")
nav = lambda: [n for n in tr(x="0.5", y="0.5").get_json()["notes"] if n.startswith("Навигация")]
ok(len(nav()) == 1 and "Сл 5" in nav()[0], "навигация по книге")
gm.post("/screen/text", data={"csrf_token": gm.t, "c": cid, "data": json.dumps([{"key": "travel/nav", "text": "**Следопыт** ведёт без проверки.", "rev": 0}])})
ok(nav() == ["Навигация. Следопыт ведёт без проверки."], "Мастер поправил ширму — новый текст и в окне «Отряд сюда»")
print("ALL OK")
