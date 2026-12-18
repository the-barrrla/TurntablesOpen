"""Поле: расчёты клиента (static/vtt.js) совпадают с сервером — привязка к клеткам; применение дельт, камера «за ходом» (Node)."""
import pathlib
import shutil
import subprocess

from common import *

ok(shutil.which("node") is not None, "Node.js доступен для проверки клиента поля")
r = subprocess.run(["node", str(pathlib.Path(__file__).with_name("vtt_state.cjs"))], capture_output=True, text=True, encoding="utf-8")
ok(r.returncode == 0 and "vtt_state ok" in r.stdout, "применение дельт, привязка, расстояние и камера: " + (r.stderr.strip().splitlines() or ["ок"])[-1][:200])

# сервер и клиент привязывают фишку одинаково
V = A.vtt
m = {"grid_type": "square", "grid_px": 70.0, "grid_px_y": None, "grid_ox": 0.0, "grid_oy": 0.0}
ok(V.snap(m, 180, 180, "medium") == (175, 175) and V.snap(m, 300, 400, "large") == (280, 420) and V.snap(m, 10, 60, "tiny") == (17.5, 52.5),
   "сервер: Средний — центр клетки, Большой — пересечение, Крошечный — четверть (как в vtt_state.cjs)")
ok(V.snap(dict(m, grid_px=50.0, grid_ox=13.0, grid_oy=7.0), 120, 120, "small") == (138, 132) and V.snap(m, -10, -80, "medium") == (-35, -105),
   "сервер: сдвиг сетки и закулисье — те же числа, что у клиента")
ok(V.parse_speed("40 фт., летая 80 фт.") == {"walk": 40, "fly": 80} and V.parse_speed("10 фт., плавая 40 фт.") == {"walk": 10, "swim": 40}
   and V.parse_speed("0 фт., лазая 20 фт., копая 5 фт.") == {"walk": 0, "climb": 20, "burrow": 5}, "скорости разбираются из строки бестиария")
ok(V.parse_senses("слепое зрение 30 фт., тёмное зрение 120 фт., пассивное Восприятие 20") == {"blindsight": 30, "darkvision": 120}
   and V.parse_senses("истинное зрение 120 фт., чувство вибраций 60 фт.") == {"truesight": 120, "tremorsense": 60}, "чувства разбираются из строки бестиария")
ok([V.size_key(s) for s in ("Крошечный", "Маленький (рост около 3 футов)", "Средний", "Большой", "Огромный", "Громадный", "")]
   == ["tiny", "small", "medium", "large", "huge", "gargantuan", ""], "размеры — из текста расы и бестиария")
ok(V.hp_expr("-7", 10, 12) == 3 and V.hp_expr("−20", 10, 12) == 0 and V.hp_expr("+5", 10, 12) == 12 and V.hp_expr("9", 10, 12) == 9 and V.hp_expr("x", 1, 1) is None,
   "запись хитов: урон, лечение не выше максимума, точное значение")
ok(V.name_grid_hint("Склеп 30x20.png", 2100, 1400) == 70 and V.name_grid_hint("map 30х20.jpg", 2100, 1400) == 70 and V.name_grid_hint("Склеп 30x20.png", 2100, 2100) is None
   and V.name_grid_hint("карта.png", 100, 100) is None, "размер в клетках из названия файла — только если клетки выходят квадратными")
ok(V.formation(1, 100, 100, 70, 70) == [(100, 100)] and len(set(V.formation(7, 0, 0, 70, 70))) == 7, "строй: у каждой фишки своё место")
print("ALL OK")
