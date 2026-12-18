"""Поле, фаза 9: телевизор на столе — вид «На столе», калибровка (подгонка по линейке, ширина картинки, поля, поворот),
профили калибровки, сдвиг поля только целыми клетками со стрелкой, плашки по двум краям, права и утечки."""
from vtt_util import *
import seed  # noqa: F401

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
mid = new_field(gm, cid, "Зал", w=2800, h=2100, name="Зал 40x30.png", publish=True)
TV = f"/map/{mid}/tv"
tv = tv_client(gm)


def tvs(c=None, **kw):
    return state(c or gm, mid, **kw).get_json()["tv"]


# ---------- без поля на ТВ ----------
ok(P(gm, TV, action="mode", mode="table").status_code == 409 and P(gm, TV, action="calib_adj", mm="1").status_code == 409, "пока поля нет на ТВ, вид и калибровка не меняются")
ok(tvs()["calib"] == {"profiles": ["Телевизор"], "cur": "Телевизор"} and "table" not in tvs(), "у Мастера — список калибровок; профиль по умолчанию один")
P(gm, TV, action="show")
ok("table" not in tvs(tv) and tvs(tv)["view"].get("mode") is None, "поле на ТВ: по умолчанию вид «На стене»")

# ---------- вид «На столе» ----------
j = J(gm, TV, action="mode", mode="table")
t = j["tv"]
ok(j["ok"] and t["view"]["mode"] == "table" and t["view"]["ox"] == 0 and t["view"]["oy"] == 0 and t["table"]["ppi"] == 40.0 and t["table"]["done"] is False and t["table"]["known"] is False,
   "«На столе»: клетка — дюйм по калибровке (пока не откалиброван — 40 px), поле с левого верхнего угла")
ok(t["table"]["cols"] == 48.0 and t["table"]["rows"] == 27.0, "размер экрана неизвестен — считаем 1920 × 1080: 48 × 27 клеток")
s = state(tv, mid, sw="1920", sh="1080", ww="1920", wh="1080").get_json()["tv"]
ok(s["table"]["ppi"] == 40.0 and s["view"]["mode"] == "table" and "calib" not in s and "aspect" not in s, "телевизор получает дюйм в пикселях; список калибровок ему не нужен")
ok("table" not in tvs(pl) and "calib" not in tvs(pl), "игроку калибровка не уходит")
ok(tvs()["table"]["known"] is True, "телевизор сообщил размер окна")
ok(P(gm, TV, action="mode", mode="floor").status_code == 400 and P(pl, TV, action="mode", mode="wall").status_code in (302, 403) and P(tv, TV, action="mode", mode="wall").status_code in (302, 403),
   "неизвестный вид не принимается; игрок и телевизор вид не меняют")

# ---------- калибровка ----------
ok(J(gm, TV, action="calib_show", on="1")["tv"]["view"]["calibrate"] is True and tvs(tv)["view"]["calibrate"] is True, "экран калибровки включён — телевизор об этом знает")
ok(J(gm, TV, action="calib_adj", mm="5")["tv"]["table"]["ppi"] == 41.0 and J(gm, TV, action="calib_adj", mm="-1")["tv"]["table"]["ppi"] == 40.8 and tvs()["table"]["done"] is True,
   "подгонка: +5 мм на 20 см — 41 px, затем −1 мм — 40,8 px; профиль отмечен откалиброванным")
ok(P(gm, TV, action="calib_adj", mm="3").status_code == 400 and P(gm, TV, action="calib_ppi", ppi="5").status_code == 400 and P(gm, TV, action="calib_width", cm="3").status_code == 400,
   "подгонка только на 1 и 5 мм; нелепые числа не принимаются")
j = J(gm, TV, action="calib_width", cm="121,8")
ok(abs(j["tv"]["table"]["ppi"] - 1920 / (121.8 / 2.54)) < .01 and abs(j["tv"]["table"]["cols"] - 47.95) < .05, "ширина картинки 121,8 см (55″) при 1920 px — около 40 px на дюйм")
ok(J(gm, TV, action="calib_ppi", ppi="80")["tv"]["table"] | {} and tvs()["table"]["cols"] == 24.0 and tvs()["table"]["rows"] == 13.5, "своё число: 80 px на дюйм — 24 × 13,5 клетки")
j = J(gm, TV, action="calib_margin", t="20", r="40", b="20", l="40")
ok(j["tv"]["table"]["m"] == [20, 40, 20, 40] and j["tv"]["table"]["cols"] == 23.0 and j["tv"]["table"]["rows"] == 13.0, "поля по краям уменьшают видимую часть: 23 × 13 клеток")
ok(P(gm, TV, action="calib_margin", t="-5").status_code == 400 and P(gm, TV, action="calib_margin", t="999").status_code == 400, "поля — от 0 до 300 пикселей")
j = J(gm, TV, action="calib_rot", rot="90")
ok(j["tv"]["table"]["rot"] == 90 and j["tv"]["table"]["cols"] == 13.0 and j["tv"]["table"]["rows"] == 23.0 and P(gm, TV, action="calib_rot", rot="45").status_code == 400,
   "поворот на 90°: столбцы и ряды меняются местами; косой поворот не принимается")
J(gm, TV, action="calib_rot", rot="0"); J(gm, TV, action="calib_margin")

# ---------- профили ----------
j = J(gm, TV, action="calib_save", name="Гостиная, 55″")
ok(j["tv"]["calib"] == {"profiles": ["Телевизор", "Гостиная, 55″"], "cur": "Гостиная, 55″"} and j["tv"]["table"]["name"] == "Гостиная, 55″" and j["tv"]["table"]["ppi"] == 80.0,
   "«Сохранить как…»: новая калибровка выбрана и повторяет текущую")
J(gm, TV, action="calib_ppi", ppi="51")
ok(J(gm, TV, action="calib_pick", name="Телевизор")["tv"]["table"]["ppi"] == 80.0 and J(gm, TV, action="calib_pick", name="Гостиная, 55″")["tv"]["table"]["ppi"] == 51.0,
   "калибровки независимы: у каждой — свой дюйм")
ok(P(gm, TV, action="calib_pick", name="Дача").status_code == 400 and P(gm, TV, action="calib_save", name="  ").status_code == 400, "несуществующая калибровка не выбирается, безымянная не сохраняется")
j = J(gm, TV, action="calib_del", name="Гостиная, 55″")
ok(j["tv"]["calib"] == {"profiles": ["Телевизор"], "cur": "Телевизор"} and J(gm, TV, action="calib_del", name="Телевизор")["tv"]["table"]["ppi"] == 40.0,
   "калибровка удаляется; удалили последнюю — остаётся неоткалиброванная по умолчанию")
ok("calibrate" not in J(gm, TV, action="calib_show", on="0")["tv"]["view"], "экран калибровки выключен")

# ---------- сдвиг целыми клетками ----------
j = J(gm, TV, action="shift", dx="5", dy="0")
ok(j["tv"]["view"]["ox"] == 5 and j["tv"]["view"]["shift"] == {"dx": 5, "dy": 0, "n": 1}, "сдвиг на 5 клеток вправо: телевизор покажет стрелку")
j = J(gm, TV, action="shift", dx="-2", dy="3")
ok((j["tv"]["view"]["ox"], j["tv"]["view"]["oy"]) == (3, 3) and j["tv"]["view"]["shift"] == {"dx": -2, "dy": 3, "n": 2} and tvs(tv)["view"]["shift"]["n"] == 2, "второй сдвиг — новая стрелка (номер растёт)")
ok(P(gm, TV, action="shift", dx="2.5", dy="0").status_code == 400 and P(gm, TV, action="shift", dx="0", dy="0").status_code == 400 and P(gm, TV, action="shift", dx="99", dy="0").status_code == 400,
   "дробный, нулевой и огромный сдвиг не принимаются")
j = J(gm, TV, action="shift", dx="50", dy="0")
ok(j["tv"]["view"]["ox"] == 39 and j["tv"]["view"]["shift"]["dx"] == 36, "сдвиг упирается в край поля (40 столбцов): на экране остаётся хотя бы один")
ok(P(gm, TV, action="shift", dx="1", dy="0").status_code == 400, "дальше края поле не сдвигается")
j = J(gm, TV, action="center")
ok((j["tv"]["view"]["ox"], j["tv"]["view"]["oy"]) == (-4, 2) and P(gm, TV, action="center").status_code == 400, "«По центру»: поле 40 × 30 на экране 48 × 27 клеток")
ok(J(gm, TV, action="edges", n="2")["tv"]["view"]["edges"] == 2 and J(gm, TV, action="edges", n="1")["tv"]["view"]["edges"] == 1, "плашки хода — по одному краю или по двум")
J(gm, TV, action="edges", n="2")

# ---------- вид сохраняется и сбрасывается ----------
j = J(gm, TV, action="view", cx="350", cy="245", w="700", h="490")
ok(j["tv"]["view"]["mode"] == "table" and j["tv"]["view"]["ox"] == -4, "«Показать мою область» вид «На столе» не сбивает")
P(gm, TV, action="off"); j = J(gm, TV, action="show")
ok(j["tv"]["view"].get("mode") == "table" and j["tv"]["view"].get("edges") == 2 and "ox" not in j["tv"]["view"] and "shift" not in j["tv"]["view"], "поле показали заново: вид «На столе» и края помнятся, сдвиг — с начала")
j = J(gm, TV, action="mode", mode="wall")
ok(j["tv"]["view"]["mode"] == "wall" and "table" not in j["tv"] and P(gm, TV, action="shift", dx="1", dy="0").status_code == 400, "«На стене»: калибровка телевизору не уходит, сдвиг клетками недоступен")
print("ALL OK")
