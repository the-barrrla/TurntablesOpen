"""Поле, фаза 10: сложность встречи (Руководство Мастера 2014, гл. 3) — множитель по числу врагов и героев, пороги отряда,
приёмка ТЗ (четыре героя 3 уровня против четырёх гоблинов — «Лёгкий»), расчёт по фишкам поля, настройка кампании, права."""
import sys

from vtt_util import *
import seed  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from turntables import vtt_prep as VP  # noqa: E402

# ---------- сам расчёт ----------
d = VP.difficulty([50] * 4, [3] * 4)
ok(d["total"] == 200 and d["mult"] == 2 and d["adjusted"] == 400 and d["thresholds"] == [300, 600, 900, 1600] and d["word"] == "Лёгкий",
   "приёмка ТЗ: четыре героя 3 уровня против 4 гоблинов — 200 × 2 = 400, «Лёгкий»")
ok([VP.multiplier(n, 4) for n in (1, 2, 3, 6, 7, 10, 11, 14, 15, 30)] == [1, 1.5, 2, 2, 2.5, 2.5, 3, 3, 4, 4], "множитель по числу врагов")
ok(VP.multiplier(1, 2) == 1.5 and VP.multiplier(15, 2) == 5 and VP.multiplier(1, 6) == .5 and VP.multiplier(4, 6) == 1.5, "маленький отряд — ступень выше, большой — ниже")
ok(VP.difficulty([10], [5] * 4)["word"] == "Пустяковый" and VP.difficulty([5000], [1])["word"] == "Смертельный" and VP.difficulty([450, 450], [3] * 4)["word"] == "Сложный",
   "от пустякового до смертельного")
ok(VP.difficulty([], [3])["word"] == "" and VP.difficulty([100], [])["word"] == "" and VP.difficulty([100], [0, 99])["thresholds"] == [25 + 2800, 50 + 5700, 75 + 8500, 100 + 12700],
   "без врагов или героев слова нет; уровни вне 1–20 прижимаются")
at = lambda xps: (lambda s: (s["rank"], s["at"]))(VP.scale(VP.difficulty(xps, [3] * 4), [3] * 4))
ok(at([150]) == (0, .5) and at([300]) == (1, 0) and at([2400]) == (4, .5) and at([90000]) == (4, 1), "отметка на шкале: середина ступени, её начало, край «Смертельного»")

# ---------- на поле ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
mid = new_field(gm, cid, "Мост", w=1400, h=980, name="m.png", publish=True)
E = f"/map/{mid}/encounter"


def enc(ids=None):
    return gm.get(E, query_string={"ids": json.dumps(ids)} if ids else {}).get_json()


j = enc()
ok(j["ok"] and j["count"] == 0 and "считать нечего" in j["text"], "врагов на поле нет")
gobs = add(gm, mid, [["mon", "srd:goblin", 4]], x=420, y=280)
(wolf,) = add(gm, mid, [["mon", "srd:wolf", 1]], x=700, y=280)
alive = q("SELECT COUNT(*) AS n FROM characters WHERE campaign_id = ? AND status = 'alive'", (cid,))[0]["n"]
j = enc()
ok(j["count"] == 5 and j["total"] == 250 and j["heroes"] == alive and j["on_field"] is False and {e["name"]: e["n"] for e in j["enemies"]} == {"Гоблин": 4, "Волк": 1},
   f"все враги поля: 4 гоблина и волк — 250 опыта; героев на поле нет — считаем героев кампании ({alive})")
ok(j["adjusted"] == int(round(250 * VP.multiplier(5, alive))) and j["word"] in VP.LEVELS and j["word"] in j["text"] and "× " in j["text"], "множитель и слово сложности — в ответе и в строке")
(hero,) = add(gm, mid, [["pc", torin]], x=175, y=175)
j = enc(list(gobs))
ok(j["count"] == 4 and j["total"] == 200 and j["heroes"] == 1 and j["on_field"] is True and j["mult"] == 2.5, "выбраны 4 гоблина; герой на поле один — множитель на ступень выше (×2,5)")
ok("2,5" in j["text"], "дробный множитель — с запятой")
fight = lambda ids: gm.get(E, query_string={"fight": "1", "ids": json.dumps(ids)}).get_json()["scale"]
s = fight([hero, *gobs])
ok(len(s["levels"]) == 1 and s["total"] == "200" and s["mult"] == "2,5" and s["word"], "окно «Начать бой на поле»: отмеченный герой против отмеченных врагов")
ok(fight(gobs)["levels"] == [] and fight(gobs)["word"] == "" and fight([hero]) is None and fight([]) is None, "героя сняли — сравнивать не с кем; врагов сняли — шкалы нет")
ok("data-vtt-fight-diff" in gm.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True), "место для шкалы — в окне начала боя на поле")
J(gm, f"/map/{mid}/token", action="edit", ids=json.dumps([wolf]), side="ally")
ok(enc()["count"] == 4 and enc([hero, wolf])["count"] == 0 and "нет врагов" in enc([hero, wolf])["text"], "союзный волк и герой врагами не считаются")
c = gm.get(f"/map/{mid}/check").get_json()
ok(c["encounter"]["count"] == 4 and c["encounter"]["text"], "«Проверить поле» показывает сложность встречи")
ok(pl.get(E).status_code in (302, 403), "сложность встречи — только Мастеру")
x("UPDATE campaigns SET vtt = ? WHERE id = ?", (json.dumps({"encounter": False}), cid))
ok(enc() == {"ok": True, "off": True, "text": ""} and "encounter" not in gm.get(f"/map/{mid}/check").get_json(), "настройка кампании выключает подсказку")
h = gm.get(f"/campaign/{cid}/edit").get_data(as_text=True)
ok("Подсказка сложности встречи" in h, "выключатель — в настройках кампании")
print("ALL OK")
