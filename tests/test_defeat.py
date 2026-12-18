"""Добивание врагов: метка «повержен», очередь ходов, возврат в бой, окно показа финальной анимации."""
import json
import time
from common import *
import seed  # noqa: F401
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
enemies = json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "2", "hp_mode": "std"}])
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": enemies})
rows = {r_["name"]: r_["id"] for r_ in q("SELECT id, name FROM combatants")}
g1, g2, cb_el, cb_to = rows["Гоблин 1"], rows["Гоблин 2"], rows["Элара"], rows["Торин"]
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{cb_el}": "20", f"ini_{g1}": "12", f"ini_{cb_to}": "10", f"ini_{g2}": "5"})
order = lambda: [r_["name"] for r_ in sorted(q("SELECT * FROM combatants"), key=lambda r_: -(r_["initiative"] or 0))]
ok(order() == ["Элара", "Гоблин 1", "Торин", "Гоблин 2"], "порядок инициативы")
combat = lambda: q("SELECT * FROM combats")[0]
nxt = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
prv = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "prev"})
defeated = lambda i: json.loads(q("SELECT defeated FROM combatants WHERE id=?", (i,))[0]["defeated"] or "null")
strike = lambda target, amount, **kw: gm.post(f"/campaign/{cid}/action", data=dict(csrf_token=gm.t, actor=f"pc:{elara}", type="attack", desc="Удар", effect="damage",
                                                                                  econ="free", target=f"en:{target}", amount=str(amount), dtype="рубящий", **kw))

# враг добит ударом с типом: метка с видом удара и степенью «разнесён» (урон не меньше максимума хитов)
ok(defeated(g1) is None and combat()["auto_defeat"] == 1, "сначала никто не повержен, автоматическое добивание включено")
strike(g1, 100)
d = defeated(g1)
ok(d and d["k"] == "w" and d["s"] == "slash" and d["t"] == "slash" and d["tier"] == 2, "добитый враг помечен: оружие, рубящий, степень «разнесён»")
strike(g2, 3)
ok(defeated(g2) is None, "враг с хитами выше нуля не повержен")

# пока идёт окно показа — у игрока строка помечена для финала; потом — просто павшая
page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok(f'data-fx-final="{d["n"]}.w.slash.slash.0.2"' in page and "dying" in page, "у игрока в окне показа — метка финальной анимации")
ok(f"cb-{g1}" in page, "строка павшего врага остаётся в очереди у игрока")
q_old = d["at"] - 60
x("UPDATE combatants SET defeated = ? WHERE id = ?", (json.dumps(dict(d, at=q_old)), g1))
page = pl.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("data-fx-final" not in page and "fallen" in page and "fallen-skull" in page, "после окна — просто павший: серая строка с черепом, без финала")
x("UPDATE combatants SET defeated = ? WHERE id = ?", (json.dumps(d), g1))

# очередь ходов пропускает павшего вперёд и назад; ход Элары (индекс 0)
ok(combat()["turn"] == 0, "ход Элары")
nxt()
ok(combat()["turn"] == 2, "«Следующий ход» перепрыгнул павшего Гоблина 1 — ходит Торин")
prv()
ok(combat()["turn"] == 0, "«Предыдущий ход» тоже пропускает павшего")

# убили того, чей сейчас ход, — ход переходит дальше сам; раунд сменился
x("UPDATE combats SET turn = 3 WHERE id = ?", (combat()["id"],))
r0 = combat()["round"]
strike(g2, 100)
ok(defeated(g2) is not None and combat()["turn"] in (0, 2) and combat()["round"] == r0 + 1, "добили ходящего — ход ушёл к следующему живому, начался новый раунд")

# все враги павшие, героев двое — ход ходит только между героями
x("UPDATE combats SET turn = 0 WHERE id = ?", (combat()["id"],))
nxt(); t1 = combat()["turn"]; nxt()
ok(t1 == 2 and combat()["turn"] == 0, "ходят только живые: Торин, затем Элара")

# возврат в бой: метка снята, хиты вернулись, игрок снова видит обычную строку
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"revive:{g1}", f"rv_{g1}": "3"})
ok(defeated(g1) is None and q("SELECT hp FROM combatants WHERE id=?", (g1,))[0]["hp"] == 3, "«Вернуть в бой» вернул 3 хита и снял метку")
ok("combat-table" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "страница игрока открывается, таблица боя на месте")
base = pl.get("/").get_data(as_text=True)
ok("fx-finish.js" in base and "fx-final.js" in base and "fx-final.css" in base, "сайт подключает движок финальных анимаций")

# автоматическое добивание можно выключить: тогда метку ставит только кнопка «повержен»
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "auto_defeat"})
ok(combat()["auto_defeat"] == 0, "автоматическое добивание выключено")
strike(g1, 100)
ok(defeated(g1) is None, "при выключенном автодобивании хиты 0 не делают врага павшим")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"defeat:{g1}"})
ok(defeated(g1) is not None and defeated(g1)["k"] == "", "кнопка «повержен» — финал без вида удара (запасные когти)")
ok(pl.post(f"/campaign/{cid}/combat", data={"csrf_token": pl.t, "action": f"revive:{g1}"}).status_code == 403, "игрок вернуть павшего не может")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "auto_defeat", "auto_defeat": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": f"revive:{g1}", f"rv_{g1}": "5"})

# ручной ввод хитов в таблице боя («−100») тоже добивает
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{g1}": "12", f"hpmax_{g1}": "7", f"hp_{g1}": "-100"})
ok(defeated(g1) is not None and defeated(g1)["k"] == "" and defeated(g1)["tier"] == 2, "ручной урон до нуля — павший, финал «когти»")
# хиты поднялись выше нуля вручную — метка снимается сама
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{g1}": "12", f"hpmax_{g1}": "7", f"hp_{g1}": "4"})
ok(defeated(g1) is None, "хиты вручную подняли выше нуля — метка снята")

# телевизор получает те же данные
with A.app.test_request_context("/"):
    A.g.user = q("SELECT * FROM users WHERE username='gm'")[0]
    cs = A.combat_state(cid)
    tv = A.tv_combat(cid)
    ok(any(r_["fallen"] for r_ in tv["rows"]) and all("final" in r_ for r_ in tv["rows"]), "телевизору отдаются павшие и окно финала")
print("ALL OK")
