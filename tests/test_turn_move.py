"""«Мой ход», движение без поля: /turn/move — чем двигаемся, сколько потрачено, «Встать»; скорости на листе, в печати и в таблице."""
from common import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
uid = {r["username"]: r["id"] for r in q("SELECT id, username FROM users")}
AB = {"str": 10, "dex": 14, "con": 14, "int": 10, "wis": 14, "cha": 10}
bird = seed.char("Аэль", uid["pl"], {"class": "rogue", "level": 3, "race": "aarakocra", "abilities_base": AB})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [bird]})
rows = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (bird,))
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows[0]['id']}": "20"})
KEY = f"pc:{bird}"


def move(c=pl, **kw):
    r = c.post(f"/campaign/{cid}/turn/move", data=dict({"csrf_token": c.t, "actor": KEY}, **kw), headers={"X-Requested-With": "fetch"})
    return r.status_code, r.get_json(silent=True) or {}


def state(mode=None):
    mv = pl.get(f"/campaign/{cid}/turn/panel?actor={KEY}").get_json()["econ"]["move"]
    return mv if mode is None else next(m for m in mv["modes"] if m["k"] == mode)


mv = state()
ok(mv["mode"] == "walk" and mv["ft"] == 25 and state("fly")["left"] == 50 and mv["url"], "панель: ходьба 25, полёт 50, движение можно отметить")
ok(move(op="add", ft=20)[1]["move"]["moved"] == 20 and state("fly")["left"] == 30 and state()["ft"] == 5, "прошли 20 — лететь ещё 30, идти 5")
ok(move(op="mode", mode="fly")[1]["move"]["mode"] == "fly" and state()["ft"] == 30, "выбран полёт — на кнопке 30")
ok(move(op="mode", mode="burrow")[0] == 409, "копать нечем — отказ")
ok(move(op="add", ft=500)[1]["move"]["moved"] == 50 and state()["ft"] == 0, "больше скорости не потратить")
ok(move(op="add", ft=-500)[1]["move"]["moved"] == 0, "и меньше нуля — тоже")
ok(move(op="add", ft="х")[0] == 400 and move(op="?")[0] == 400, "мусор отклонён")
ok(move(pl2, op="add", ft=5)[0] == 403 and move(gm, op="add", ft=5)[0] == 200, "чужой игрок не двигает, Мастер может")
with A.app.test_request_context():
    s = A.load_char_state(bird)
    s["conditions"] = [{"key": "prone", "rounds": None}]
    A.save_char_state(bird, s)
    A.get_db().commit()
mv = state()
ok(mv["stand"] == 12 and state("fly")["left"] == 33, f"сбит с ног: встать — половина ходьбы ({mv['stand']} фт.)")
r = move(op="stand")
ok(r[0] == 200 and r[1]["move"]["stand"] == 0 and r[1]["move"]["moved"] == 17, "«Встать»: состояние снято, движение потрачено")
with A.app.test_request_context():
    ok(not A.load_char_state(bird)["conditions"], "на листе больше не «Сбит с ног»")
ok(move(op="stand")[0] == 409, "второй раз вставать не с чего")
from turntables import turn_panel as TP  # noqa: E402
ok(TP.fresh_econ({"econ": '{"mode": "fly", "moved": 30, "dash": 1}'}) == '{"mode": "fly"}' and TP.fresh_econ({"econ": '{"moved": 30}'}) == "{}", "новый ход: потраченное сброшено, полёт остаётся")

html = pl.get(f"/character/{bird}").get_data(as_text=True)
ok("Скорости, фт." in html and "#u-fly" in html and "#u-footprints" in html, "лист: значок и число у каждой скорости")
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
plain = gm.get(f"/character/{torin}").get_data(as_text=True)
ok("spd-stat" not in plain and " фт." in plain, "у того, кто только ходит, — просто «25 фт.»")
ok("полёт 50" in pl.get(f"/character/{bird}/print").get_data(as_text=True), "печать: полёт под скоростью")
ok("#u-fly" in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "таблица отряда у Мастера")
print("ALL OK")
