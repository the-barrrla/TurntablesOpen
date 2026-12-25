"""F-095: отряд для генераторов Мастера и для «Что построить» — только живые герои.
В счёт шли все, кроме погибших: герой 20 уровня со статусом «Покинул отряд» (и «Пропал без вести») поднимал пороги встречи,
делил клад и заселял подземелье врагами не по силам. Теперь отряд тот же, что в окне «Начать бой на поле».
Числа, которые Мастер сам задал в окне построения, остаются за планом: по ним встают и враги, добавленные позже, и
бродячие чудовища."""
import re

from vtt_util import *
import seed  # noqa: F401
from plan_util import make, send
from turntables import plan_stock as PS, vtt_prep as VP

gm, cid = client("gm", admin=True, create=False), seed.cid
NEW = f"/campaign/{cid}/plan"
page = lambda url: re.sub(r"\s+", " ", gm.get(url).get_data(as_text=True))          # noqa: E731
qq = lambda sql, *a: q(sql, a)          # noqa: E731

# в кампании два живых героя 3 уровня (Торин и Элара); добавляем ушедшего и пропавшего героев 20 уровня
tor = q("SELECT * FROM characters WHERE name = 'Торин'")[0]
for name, status in (("Аррис", "left"), ("Сгинувший", "missing")):
    x("INSERT INTO characters (campaign_id, owner_id, name, data, status, approval, created_at, updated_at) VALUES (?, ?, ?, json_set(?, '$.level', 20), ?, 'approved', ?, ?)",
      (cid, tor["owner_id"], name, tor["data"], status, A.now(), A.now()))
with A.app.test_request_context():
    A.session["user_id"] = q("SELECT id FROM users WHERE username = 'gm'")[0]["id"]
    alive = [(ch["name"], ch["calc"]["level"]) for ch in A.load_characters("c.campaign_id = ?", (cid,)) if ch["status"] == "alive"]
ok(sorted(alive) == [("Торин", 3), ("Элара", 3)], f"живых героев двое, оба 3 уровня: {alive}")
want = VP.difficulty([], [3, 3])["thresholds"]

# ---------------- «Случайная встреча» ----------------
html = page(f"/campaign/{cid}/generators/encounter")
line = re.search(r"В отряде кампании: ([^<]*)", html).group(1)
ok("Торин (3)" in line and "Элара (3)" in line and "Аррис" not in line and "Сгинувший" not in line, f"встреча: в отряде только живые: {line.strip()}")
ok(re.search(r'name="heroes"[^>]*value="2"', html) and re.search(r'name="level"[^>]*value="3"', html), "встреча: героев 2, уровень 3")
nums = [int(v.replace("\xa0", "").replace(" ", "")) for v in re.findall(r"(?:лёгкий|средний|сложный|смертельный)[^0-9<]{1,12}([0-9][0-9\xa0 ]*)", html)][:4]
ok(nums == want == [150, 300, 450, 800], f"встреча: пороги — как у двух героев 3 уровня: {nums} / {want}")

# ---------------- «Клад» ----------------
html = page(f"/campaign/{cid}/generators/hoard")
line = re.search(r"в кампании (\d+): ([^<]*)", html)
ok(line and line.group(1) == "2" and "Аррис" not in line.group(2) and "Сгинувший" not in line.group(2), f"клад: делится на двоих живых: {line and line.group(0)[:120]}")

# ---------------- «Что построить» ----------------
html = page(f"{NEW}/new")
ok(re.search(r'data-pm-heroes value="2"', html) and re.search(r'data-pm-level value="3"', html), "что построить: героев 2, уровень 3")
plan, F = make("PLAN.dungeon({seed: 11, theme: 'crypt', size: 'medium', floors: 1})")


def foes(mid):
    """Опыт врагов поля по комнатам не считаем — берём самого опасного и сумму."""
    with A.app.app_context():
        xs = [PS.G.mon_xp(m) or 0 for m in (PS.bestiary.get(t["monster"], A.get_db()) for t in qq("SELECT monster FROM vtt_tokens WHERE map_id = ? AND side = 'enemy'", mid)) if m]
    return max(xs or [0]), sum(xs)


def built(**form):
    j = send(gm, NEW, plan, F, title="Старые залы", foes="1", **form).get_json()
    assert j["ok"], j
    row = qq("SELECT * FROM map_plans WHERE id = ?", j["pid"])[0]
    return row, qq("SELECT map_id FROM map_plan_floors WHERE plan_id = ?", j["pid"])[0]["map_id"]


row, mid = built(heroes="2", level="3")          # числа окна не трогали: это и есть отряд кампании
top, total = foes(mid)
deadly = want[3]
ok(row["party"] == "" and 0 < top <= deadly, f"подземелье под живых героев: самый опасный враг {top} опыта при смертельном пороге {deadly}; план отряд не запоминает")
was_top = top

# Мастер сам задал отряд сильнее: числа остаются за планом
row2, mid2 = built(heroes="5", level="12")
top2, _ = foes(mid2)
ok(row2["party"] == "5 12" and top2 > was_top, f"свой отряд (5 героев 12 уровня) запомнен, враги опаснее: {top2} против {was_top}")
html = page(f"/plan/{row2['id']}")
ok(re.search(r'data-pm-heroes value="5"', html) and re.search(r'data-pm-level value="12"', html), "редактор этого плана показывает его отряд: 5 героев 12 уровня")

# правка плана позже: окно построения уже закрыто, числа отряда в запросе не идут — враги встают под отряд плана
spots = [s["i"] for s in F[0]["spots"]]
x("UPDATE map_plan_floors SET placed = '[]' WHERE plan_id = ?", (row2["id"],))
x("DELETE FROM vtt_tokens WHERE map_id = ?", (mid2,))
r = send(gm, f"/plan/{row2['id']}", plan, F, pics=(), title="Старые залы", rev=str(row2["rev"]), settle="1", foes="1").get_json()
top3, _ = foes(mid2)
ok(r["ok"] and qq("SELECT party FROM map_plans WHERE id = ?", row2["id"])[0]["party"] == "5 12", f"правка без чисел: отряд плана на месте: {r}")
ok(top3 > was_top, f"новые враги — под отряд плана, а не под героев кампании: {top3} против {was_top}")

# бродячие чудовища: тоже под отряд плана; у плана без своего отряда — под живых героев
PS_w, seen = PS.wander, {}          # крупному зверю в узком ходе сайт подбирает замену — вызовов на одно поле бывает несколько
for m in (mid, mid2):
    PS.wander = lambda theme, levels, m=m: (seen.setdefault(m, set()).add(tuple(levels)), PS_w(theme, levels))[1]
    J(gm, f"/map/{m}/roam", force="1")
PS.wander = PS_w
ok(seen == {mid: {(3, 3)}, mid2: {(12,) * 5}}, f"бродячие чудовища: у первого плана — двое живых 3 уровня, у второго — его отряд: {seen}")
print("ALL OK")
