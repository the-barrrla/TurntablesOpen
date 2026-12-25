"""Луны кампании (turntables/moon.py): дробный круг, сдвиг как на fantasy-calendar.com, несколько лун, скрытая луна, чья луна у проклятия."""
import json
import re

from common import *
import seed
from turntables import moon as MN

gm, pl, cid, DAY = client("gm", admin=True, create=False), client("pl", create=False), seed.cid, 1440
hero = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
F = {"X-Requested-With": "fetch"}
post = lambda c, url, **kw: c.post(url, data=dict(kw, csrf_token=c.t), headers=F)
clock = lambda t: x("UPDATE campaigns SET world_time = ? WHERE id = ?", (t, cid))
cal = lambda c, tail="": c.get(f"/campaign/{cid}/calendar{tail}").get_data(as_text=True)
party = lambda: gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
win = lambda v: gm.get(f"/campaign/{cid}/afflictions?view={v}").get_data(as_text=True)
raw = lambda: json.loads(q("SELECT moon FROM campaigns WHERE id = ?", (cid,))[0]["moon"] or "{}")
moons = lambda: raw().get("moons", [])
moon = lambda **kw: dict({"id": 1, "name": "Луна", "cycle": 30.0, "full": 0.0, "nights": 1, "warn": 3, "color": "", "shade": "", "gm": 0}, **kw)

# ---------- счёт ----------
m = moon(cycle=29.5)
full = [d for d in range(0, 300) if MN.is_full(m, d)]
gaps = {b - a_ for a_, b in zip(full, full[1:])}
ok(gaps == {29, 30} and len(full) == 11, f"круг 29,5: полнолуния через 29 и 30 дней: {full}")
for m in (moon(), moon(cycle=23.3, full=-7.9), moon(cycle=35.0, full=4.5, nights=3), moon(cycle=4.0, full=.5, nights=3), moon(cycle=365.25, full=12.25)):
    days = [d for d in range(-800, 1600) if MN.is_full(m, d)]
    for d in range(-300, 900, 7):
        ok(MN.next_full(m, d * DAY + 600) == min(n for n in days if n >= d), f"следующее полнолуние: {m['cycle']}, день {d}")
        ok(MN.last_full(m, d * DAY + 600) == max(n for n in days if n < d), f"прошлое полнолуние: {m['cycle']}, день {d}")
        ok(0 <= MN.phase(m, d) < 8 and (MN.phase(m, d) == 0) == MN.is_full(m, d) and 0 <= MN.light(m, d) <= 100, "фаза и свет")
far = moon(cycle=23.3)
ok(abs(MN.next_full(far, 36_000_000 * DAY) - 36_000_000) <= 24, "через сто тысяч лет счёт не ломается")
# их код: место в круге = дробная часть (день − сдвиг) / круг, 0 — новолуние
for cyc, sh in ((35, -13), (23.3, -1.3), (29.5, 7)):
    m = moon(cycle=float(cyc), full=sh + cyc / 2)
    for d in range(0, 400):
        place = ((d - sh) / cyc) % 1
        ok(abs(MN.turn(m, d) - place) < 1e-6 or MN.is_full(m, d) and abs(place - .5) * cyc <= .5 + 1e-6, f"фаза как у fantasy-calendar: {cyc}, {sh}, день {d}")
    ok(MN.shift(m) == sh, f"сдвиг показывается тем же: {MN.shift(m)}")
ok(MN.config('{"name": "Селуна", "cycle": 30, "full": 103, "nights": 1, "warn": 3}')["moons"][0]["full"] == 103 and not MN.config("")["moons"] and not MN.config("[1]")["moons"], "прежняя запись с одной луной читается")

# ---------- настройка ----------
clock(100 * DAY + 12 * 60)
ok(post(pl, f"/campaign/{cid}/moon", cycle="30", left="3").status_code in (302, 403) and not moons(), "луну задаёт Мастер")
for bad in ({"cycle": "3", "left": "1"}, {"cycle": "nan", "left": "1"}, {"cycle": "inf", "left": "1"}, {"cycle": "29,5", "left": "29,5"}, {"cycle": "30", "by": "shift", "shift": "x"}):
    ok(post(gm, f"/campaign/{cid}/moon", **bad).status_code == 400 and not moons(), f"не принято: {bad}")
ok(post(gm, f"/campaign/{cid}/moon", name="Элара", cycle="35", by="shift", shift="-13", color="#FA8C8A", shade="#2b2a4c").status_code == 200, "сдвиг")
ok(post(gm, f"/campaign/{cid}/moon", name="Равион", cycle="23,3", by="shift", shift="-1,3", color="#ffffff", shade="red;}").status_code == 200, "дробный круг через запятую")
ok([(m["cycle"], m["full"], m["shift"]) for m in moons()] == [(35.0, 4.5, -13.0), (23.3, 10.35, -1.3)] and moons()[0]["color"] == "#fa8c8a" and moons()[1]["shade"] == "", "записано, чужой текст в цвет не попал")
ok(all(n in cal(pl) for n in ("Элара", "Равион")) and cal(pl).count('class="moon-now') == 2, "игрок видит обе")
ok("%" in re.search(r'class="moon-sky".*?</ul>', cal(pl), re.S)[0], "доля света")
page = win("moon:1")
ok('value="-13"' in page and 'value="35"' in page and re.search(r'value="shift" checked', page), "форма помнит сдвиг")
ok('value="-1.3"' in win("moon:2") and 'value="23.3"' in win("moon:2"), "дробное в форме")
# сохранить, ничего не меняя, — луна стоит на месте
for _ in range(3):
    left = re.search(r'name="left"[^>]*value="([^"]+)"', win("moon:2"))[1]
    post(gm, f"/campaign/{cid}/moon", id="2", name="Равион", cycle="23.3", by="left", left=left, color="#ffffff")
ok(moons()[1]["full"] == 10.35 and len(moons()) == 2, "повторное сохранение не сдвигает луну")
ok(post(gm, f"/campaign/{cid}/moon", id="77", cycle="30", left="1").status_code == 400, "несуществующую не изменить")

# ---------- скрытая ----------
post(gm, f"/campaign/{cid}/moon", name="Чернолик", cycle="40", left="0", gm="1")
ok("Чернолик" in cal(gm) and "Чернолик" not in cal(pl), "скрытую луну видит только Мастер")
ok("Чернолик" not in pl.get(f"/live?cid={cid}").get_data(as_text=True), "и в живых данных её нет")

# ---------- много лун ----------
for i in range(12):
    ok(post(gm, f"/campaign/{cid}/moon", name=f"Луна {i}", cycle="30", left="5").status_code == 200, "ещё луна")
ok(len(moons()) == 15 and len({m["id"] for m in moons()}) == 15 and cal(gm).count('class="moon-now') == 15, "пятнадцать лун")
ok(re.search(r"<b>\+\d+</b>", cal(gm)), "в клетке не больше трёх, остальные числом")
ok("Полных лун в одну ночь: 12" not in party(), "до совпадения пять дней: рано")
clock(103 * DAY + 12 * 60)
ok("Полных лун в одну ночь: 12" in party() and "полны в одну ночь через 2 дня" in cal(gm) and "полны в одну ночь" not in cal(pl), "о совпадении знает Мастер")
ok(post(gm, f"/campaign/{cid}/moon/met").status_code == 200 and "Полных лун в одну ночь" not in party(), "понятно")
for m in moons()[2:]:
    post(gm, f"/campaign/{cid}/moon", id=str(m["id"]), do="off")
ok([m["name"] for m in moons()] == ["Элара", "Равион"], "лишние убраны, эти на месте")

# ---------- чья луна у проклятия ----------
clock(100 * DAY + 12 * 60)          # полнолуния: Элара 74,5 → 109,5 → ночь 110; Равион 103,55 → ночь 104
ok(MN.next_full(moons()[0], 100 * DAY) == 110 and MN.next_full(moons()[1], 100 * DAY) == 104, "ночи обеих лун")
post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=hero, how="now")
aff = lambda: json.loads(q("SELECT data FROM afflictions WHERE kind='lyc'")[0]["data"])
aid = q("SELECT id FROM afflictions WHERE kind='lyc'")[0]["id"]
ok(aff()["moon"] == 1 and "Чья луна" in win("now"), "по умолчанию первая")
clock(104 * DAY + 20 * 60)
ok("Торин: полнолуние" not in party(), "чужая луна зверя не поднимает")
ok(post(pl, f"/affliction/{aid}/lyc/moon", moon="2").status_code in (302, 403) and aff()["moon"] == 1, "выбирает Мастер")
post(gm, f"/affliction/{aid}/lyc/moon", moon="2")
ok("Торин: полнолуние: Равион" in party(), "его луна поднимает")
post(gm, f"/affliction/{aid}/lyc/form", do="hold")
ok("Торин: полнолуние: " not in party(), "удержался")
post(gm, f"/affliction/{aid}/lyc/moon", moon="any")
clock(108 * DAY + 12 * 60)
ok("Полнолуние через 2 дня: Элара" in party(), "любая: ближайшая из всех")
post(gm, f"/campaign/{cid}/moon/seen", moon="1")
ok("Полнолуние через 2 дня: Элара" not in party(), "понятно по этой луне")
clock(110 * DAY + 20 * 60)
ok("Торин: полнолуние: Элара" in party(), "любая: Элара тоже поднимает")
clock(125 * DAY + 12 * 60)
ok("Полнолуние через 2 дня: Равион" in party(), "о другой луне напоминает отдельно")
post(gm, f"/affliction/{aid}/lyc/moon", moon="2")
post(gm, f"/campaign/{cid}/moon", id="2", do="off")
ok("Торин" in party() and "Чья луна" not in win("now"), "луну убрали — властна оставшаяся, страница цела")
clock(145 * DAY + 20 * 60)
ok("Торин: полнолуние" in party() and "Торин: полнолуние:" not in party(), "луна одна — без имени")
# номер убранной луны новой не достаётся: проклятие не переходит на чужую
ok(aff()["moon"] == 2 and raw()["last"] == 14 + 1, "номера не повторяются")
# рассказ игроку: имя луны — только если она видна
post(gm, f"/campaign/{cid}/moon", name="Равион", cycle="23.3", left="3")
post(gm, f"/campaign/{cid}/moon", name="Чернолик", cycle="40", left="0", gm="1")
post(gm, f"/affliction/{aid}/reveal", who=hero, tell_name="1", tell_moon="1")
sheet = lambda: pl.get(f"/character/{hero}").get_data(as_text=True)
ok("Его луна: Элара" in sheet(), "игрок знает свою луну")
black = moons()[-1]["id"]
post(gm, f"/affliction/{aid}/lyc/moon", moon=str(black))
ok("Чернолик" not in sheet() + cal(pl) + pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "имя скрытой луны не выдано")
print("ALL OK")
