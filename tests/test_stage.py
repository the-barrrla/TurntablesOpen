"""«Сцены за столом» (turntables/stage.py): показ на телевизоре, сроки, отсчёт, часы беды, павшие, титры, облики чудовищ."""
from common import *  # noqa
import seed  # noqa
import json
import os
import re
import time

from turntables import bestiary, foe_looks, stage

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status = 'current'")[0]["id"]
U, FETCH = f"/campaign/{cid}/stage", {"X-Requested-With": "fetch"}


def post(c=gm, u=U, **d):
    r = c.post(u, data=dict(d, csrf_token=c.t), headers=FETCH)
    return r.status_code, r.get_json(silent=True) or {}


def tv():
    return gm.get("/tv/state").get_json().get("stage")


def shift(sec):
    x("UPDATE tv_stage SET started = started - ?", (sec,))


# ---- страница
for k, name, _ in stage.KINDS:
    r = gm.get(f"{U}?scene={k}")
    ok(r.status_code == 200 and name in r.get_data(as_text=True), f"страница сцены «{name}»")
ok(pl.get(U).status_code in (302, 403) and post(pl, action="off")[0] in (302, 403), "игроку страница закрыта")
ok(tv() is None, "пока ничего не показано")

# ---- враг
s, j = post(action="show", kind="foe", who="Взрослый красный дракон", title="Пепел трёх королевств")
st = tv()
ok(s == 200 and st["kind"] == "foe" and st["data"]["look"] == "dragon" and st["data"]["name"] == "Взрослый красный дракон", "дракон на экране, облик из бестиария")
ok(post(action="show", kind="foe")[0] == 400 and tv()["key"] == st["key"], "без имени не показывается, прежняя сцена на месте")
shift(stage.HOLD["foe"] + 1)
ok(tv() is None, "сцена уходит сама")
post(action="show", kind="foe", who="Взрослый красный дракон", hold="1")
shift(500)
ok(tv() is not None, "«держать»: не уходит")
post(action="off")
ok(tv() is None, "«убрать с экрана»")
m = next(m for m in bestiary.SRD_BY_ID.values() if m["name"] == "Лич")
ref = bestiary.ref_of(m)
post(action="show", kind="foe", ref=ref, who="Лич", hue="blood")
got = gm.get(f"{U}/foe?who={ref}").get_json()["foe"]
ok(got["look"]["hue"] == "blood" and got["look"]["own"], "выбранный свет запомнился за существом")
base = foe_looks.look_of(m)
post(action="show", kind="foe", ref=ref, who="Лич", hue=base["hue"], place=base["place"], eye=base["eye"])
ok(not q("SELECT 1 FROM stage_looks"), "вернули как в бестиарии — запись забыта")
s, j = post(action="show", kind="foe", name="Незнакомец в плаще")
ok(s == 200 and tv()["data"]["name"] == "Незнакомец в плаще", "враг не из бестиария: по имени")
ok(stage.bare("Гоблин 2") == "Гоблин" and stage.bare("★ Страж") == "Страж", "номер и звёздочка на экран не выходят")

# ---- прибытие
ok(post(action="show", kind="arrive")[0] == 400, "прибытие без названия не показать")
post(action="show", kind="arrive", name="Порт Лласт", sub="Север")
ok(tv()["data"]["view"] == "arr-port", "вид подобран по названию")
for label, view in (("Лесная крепость", "castle"), ("Серебристый лес", "arr-woods"), ("Город Невервинтер", "arr-city"), ("Хрустальные пещеры", "arr-dungeon"), ("Болото ящеров", "arr-swamp"), ("Фандалин", "arr-village")):
    ok(stage.guess_place(label) == view, f"«{label}» → {view} (вышло {stage.guess_place(label)})")

# ---- отсчёт
post(action="show", kind="timer", minutes="2", title="Куда бежать?", view="tm-glass")
st = tv()
ok(st["total"] == 120 and 118 < st["left"] <= 120 and st["data"]["over"] == "Песок кончился", "отсчёт на две минуты")
post(action="plus")
ok(148 < tv()["left"] <= 150, "+30 секунд")
post(action="pause")
shift(60)
ok(148 < tv()["left"] <= 150 and tv()["paused"], "на паузе время стоит")
post(action="resume")
shift(100)
ok(47 < tv()["left"] <= 50, "после паузы идёт дальше")
shift(52)
ok(tv() is not None and tv()["left"] < 0, "время вышло: видна развязка")
ok(post(action="pause")[0] == 400, "вышедшее время не остановить")
shift(stage.OVER + 2)
ok(tv() is None, "потом отсчёт уходит")
ok(post(action="show", kind="timer", minutes="0")[0] == 400 and post(action="show", kind="timer", minutes="чуть")[0] == 400, "пустое время не принимается")
ok(post(action="show", kind="timer", minutes="0,5")[0] == 200 and tv()["total"] == 30, "полминуты с запятой")

# ---- часы беды
post(action="clock_new", title="Ритуал культа", what="Тиамат войдёт в мир", size="4")
k = q("SELECT * FROM doom_clocks")[0]
post(action="clock_plus", id=k["id"])
ok(tv()["kind"] == "timer", "деление молча: экран не тронут")
post(action="clock_tick", id=k["id"])
d = tv()["data"]
ok((d["filled"], d["was"], d["size"]) == (2, 1, 4), "деление на ТВ: видно, что прибавилось")
for _ in range(5):
    post(action="clock_plus", id=k["id"])
ok(q("SELECT filled FROM doom_clocks")[0]["filled"] == 4, "больше полного круга не бывает")
post(action="clock_del", id=k["id"])
ok(not q("SELECT 1 FROM doom_clocks") and post(action="clock_tick", id=k["id"])[0] == 400, "часы удалены")

# ---- голос и павшие
post(action="show", kind="voice", text="Один из вас\n\nуже обещан мне", tone="hell")
ok(tv()["data"]["text"] == "Один из вас\nуже обещан мне" and tv()["data"]["tone"] == "hell", "голос: строки сохранены")
ok(post(action="show", kind="fallen")[0] == 400, "пустое небо не показать")
post(action="fallen_add", name="Сельма", note="Жрица")
hero = q("SELECT id, name FROM characters WHERE campaign_id = ? ORDER BY id LIMIT 1", (cid,))[0]
was = q("SELECT status FROM characters WHERE id = ?", (hero["id"],))[0]["status"]
x("UPDATE characters SET status = 'dead' WHERE id = ?", (hero["id"],))
post(action="show", kind="fallen")
ok([h["name"] for h in tv()["data"]["heroes"]] == [hero["name"], "Сельма"], "на небе погибший герой и вписанный Мастером")
x("UPDATE characters SET status = ? WHERE id = ?", (was, hero["id"]))

# ---- титры
x("INSERT INTO sessions (campaign_id, number, title, date, status, updated_at) VALUES (?, 55, 'Гробница', '', 'finished', '2026-01-01T00:00:00')", (cid,))
x("INSERT INTO combat_reports (campaign_id, combat_id, session_number, rounds, parts) VALUES (?, 7755, 55, 6, ?)",
  (cid, json.dumps([{"key": f"e{i}", "name": f"Адская гончая {i}", "side": "enemy", "hp_max": 9} for i in (1, 2)]
                   + [{"key": "e3", "name": "Скрытень-Убийца", "side": "enemy", "hp_max": 30, "veiled": True}], ensure_ascii=False)))
s, j = post(action="show", kind="credits", session="55")
d = tv()["data"]
heads = {b["h"]: b["rows"] for b in d["blocks"]}
ok(d["title"] == "Гробница" and hero["name"] in [r[0] for r in heads["Герои"]], "титры: название и герои")
ok(heads["Враги"] == [["Адская гончая × 2", ""]], "враги без номеров, вместе; кто весь бой простоял спрятанным, в титры не попал (NS-07)")
ok(d["secs"] > d["roll"] > 10, "титры висят, пока не проедут")
ok(post(action="show", kind="credits", session="999")[0] == 400, "несыгранную сессию в титры не взять")

# ---- окошко Мастера ничего не показывает и не запоминает
post(action="off")
s, j = post(u=U + "/preview", kind="foe", who="Лич", hue="blood")
ok(j["ok"] and j["data"]["hue"] == "blood" and tv() is None and not q("SELECT 1 FROM stage_looks"), "предпросмотр не трогает экран и базу")

# ---- учебная кампания на телевизор не выводится
x("UPDATE campaigns SET sandbox_user = 1 WHERE id = ?", (cid,))
ok(post(action="show", kind="voice", text="Эй")[0] == 400, "учебную кампанию на экран не вывести")
x("UPDATE campaigns SET sandbox_user = NULL WHERE id = ?", (cid,))

# ---- у каждого существа бестиария есть облик, который умеет рисовать сайт
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
js = "".join(open(os.path.join(root, "static", f), encoding="utf-8").read() for f in ("foes-art.js", "foes-art-2.js", "foes-art-3.js"))
looks = {row[0] for _, rows in foe_looks.LOOKS for row in rows}
monsters = list(bestiary.SRD_BY_ID.values())
bad = [m["name"] for m in monsters if foe_looks.look_of(m)["look"] not in looks and not re.search(rf"\b{re.escape(foe_looks.look_of(m)['look'])}\b", js)]
ok(not bad, f"облик есть у всех существ бестиария ({len(monsters)}) {bad[:5]}")
ok(all(re.search(rf"\b{re.escape(k)}\b", js) for k in looks), "все облики из списка нарисованы")
places, hues, eyes = dict(foe_looks.PLACES), dict(foe_looks.HUES), dict(foe_looks.EYES)
bad = [m["name"] for m in monsters if (lambda k: k["place"] not in places or k["hue"] not in hues or k["eye"] not in eyes)(foe_looks.look_of(m))]
ok(not bad, f"место, свет и глаза — из списков {bad[:5]}")

# ---- картинки и рисунки сцен
draw = "".join(open(os.path.join(root, "static", f), encoding="utf-8").read() for f in ("scenes-savers.js", "scenes-arrive.js", "scenes-table.js"))
for sid, name in [*stage.PLACES, *[t[:2] for t in stage.TIMERS]]:
    ok(f"'{sid}'" in draw, f"сцена «{name}» нарисована")
for sid in [k[0] for k in stage.KINDS] + [p[0] for p in stage.PLACES] + [t[0] for t in stage.TIMERS]:
    ok(os.path.exists(os.path.join(root, "static", "img", "stage", sid + ".webp")), f"картинка {sid}")
page = gm.get("/tv").get_data(as_text=True)
ok("tv-stage.js" in page and "tv-stage.css" in page and page.index("scene-kit.js") < page.index("scenes-foe.js") < page.index("foes-art.js") < page.index("tv-stage.js"), "телевизор подключает сцены по порядку")

# ---- титул под именем согласован с видом существа
want = {("Средний", "нежить"): "Средняя нежить", ("Громадный", "чудовище"): "Громадное чудовище", ("Большой", "слизь"): "Большая слизь", ("Средний", "исчадие (демон), злое"): "Среднее исчадие",
        ("Огромный", "дракон"): "Огромный дракон", ("Средний", "рой Крошечных зверей"): "Средний рой крошечных зверей"}
bad = {k: stage.titled({"size": k[0], "type": k[1]}) for k, v in want.items() if stage.titled({"size": k[0], "type": k[1]}) != v}
ok(not bad, f"титул существа по-русски {bad}")

# ---- звуки: у каждого голоса врага, тона, отсчёта и сцены есть своя запись
tv, picks = (open(os.path.join(root, "static", f), encoding="utf-8").read() for f in ("tv-stage.js", "fx-picks.js"))
voices = set(re.findall(r"[a-z]+: '([a-z]+)'", tv[tv.index("var VOICE = {"):tv.index("function voiceOf")])) | {"dead", "fiend", "beast"}
want = [f"foe-{v}" for v in voices] + [f"voice-{t[0]}" for t in stage.TONES] + [f"over-{t[0][3:]}" for t in stage.TIMERS] + ["doom", "doom-full", "arrive", "timer", "tick", "fallen", "credits"]
bad = [k for k in want if f"'stage-{k}': ['stage-{k}'" not in picks]
ok(len(voices) == 13 and not bad, f"звук есть у каждой сцены ({len(want)}) {bad}")
print("ALL OK")
