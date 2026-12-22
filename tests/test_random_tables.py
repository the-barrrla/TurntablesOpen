"""Таблицы случайностей: разбор списка, диапазоны, встроенные таблицы, бросок «всем / только мне»,
действия строк (добыча, состояние, эффект, хиты до 0), свои таблицы и копии встроенных, доступ только Мастеру."""
import json
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import random_tables as RT
from turntables import random_tables_data as RD

# ---------- без базы ----------
rows = RT.parse_paste("01–05: Сломанное колесо\n06-50 Бродячий торговец\n51. Дождь\n  и туман\n52–00: Ничего", 100)
ok([(r["lo"], r["hi"]) for r in rows] == [(1, 5), (6, 50), (51, 51), (52, 100)] and rows[2]["text"] == "Дождь и туман",
   "список с номерами: «01–05:», «06-50», «51.», продолжение строки, «00» = 100")
ok([(r["lo"], r["hi"]) for r in RT.parse_paste("Волки\nМедведь\nТорговец\nНичего", 20)] == [(1, 5), (6, 10), (11, 15), (16, 20)],
   "без номеров — поровну, если делится")
ok([(r["lo"], r["hi"]) for r in RT.parse_paste("а\nб\nв", 20)] == [(1, 1), (2, 2), (3, 3)], "иначе — по одной")
probs = RT.check_rows([{"lo": 1, "hi": 5}, {"lo": 5, "hi": 8}, {"lo": 12, "hi": 20}], 20)
ok(len(probs) == 2 and "9–11" in probs[0] and "5" in probs[1], "непокрытые и двойные числа видны Мастеру")
ok(RT.label(1, 2, 100) == "01–02" and RT.label(99, 100, 100) == "99–00" and RT.label(7, 7, 20) == "7", "подписи диапазонов")
loot = RT.parse_act("loot", "Зелье лечения, 2 Факел; 2к6×10 зм, 15 см")
ok(loot["items"] == ["Зелье лечения", "2 Факел"] and loot["coins"] == [{"dice": "2к6", "mul": 10, "k": "gp"}, {"dice": "15", "mul": 1, "k": "sp"}],
   "«В добычу»: предметы и монеты с костями и множителем")
fight = RT.parse_act("combat", "1к4+1 Волк, Капитан бандитов")
ok(fight["enemies"] == [{"name": "Волк", "count": "1к4+1"}, {"name": "Капитан бандитов", "count": "1"}], "«Начать бой»: сколько и кто")
ok(RT.parse_act("cond", "stunned")["cond"] == "stunned" and RT.parse_act("cond", "nonsense") is None, "состояние — только из списка")
ok(RT.parse_act("loot", RT.act_param(loot)) == loot and RT.parse_act("combat", RT.act_param(fight)) == fight, "параметр редактора ↔ действие")
for t in RD.tables():
    ok(not RT.check_rows(t["rows"], t["die"]), f"встроенная «{t['name']}» покрывает к{t['die']} без дыр и повторов")
    ok(all(RT.clean_act(r["act"]) == r["act"] for r in t["rows"] if r["act"]), f"действия «{t['name']}» допустимы")
names = {t["key"] for t in RD.tables()}
ok({"trinkets-phb", "trinkets", "wild-magic", "injuries", "madness-short", "madness-long", "madness-forever", "massive-damage", "chase-city", "chase-wild",
    "enc-forest", "enc-mountains", "enc-city", "loot-cr0", "loot-cr5", "loot-cr11", "loot-cr17"} <= names, "все встроенные таблицы и заготовки на месте")
phb = next(t for t in RD.tables() if t["key"] == "trinkets-phb")
ok(len(set(RD.TRINKETS_PHB)) == 100 and phb["name"] == "Безделушки 1" and phb["rows"][-1]["text"] == RD.TRINKETS_PHB[99]
   and RT.label(100, 100, 100) == "00", "«Безделушки 1» — сто разных из Книги игрока, по одной на число к100")

# ---------- страницы и доступ ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
heroes = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
ok(gm.get("/tables").headers["Location"].endswith(f"/campaign/{cid}/tables"), "«Таблицы» из меню — у текущей кампании")
page = gm.get(f"/campaign/{cid}/tables").get_data(as_text=True)
ok("Безделушки" in page and "Встречи: лес" in page and "Сокровища: опасность 0–4" in page, "список таблиц по разделам")
ok("Таблицы случайностей" in gm.get("/").get_data(as_text=True), "плитка в панели Мастера")
ok(pl.get(f"/campaign/{cid}/tables").status_code in (302, 403) and pl.get(f"/campaign/{cid}/tables/trinkets").status_code in (302, 403),
   "игрокам таблицы закрыты")
j = gm.get(f"/campaign/{cid}/tables/injuries?format=json").get_json()
ok(j["table"]["die"] == 20 and j["table"]["rows"][0]["label"] == "1" and {h["name"] for h in j["ctx"]["heroes"]} == {"Торин", "Элара"},
   "таблица для окна броска: строки, подписи, герои кампании")
ok('data-table=' in gm.get(f"/campaign/{cid}/tables/trinkets").get_data(as_text=True), "страница таблицы с блоком броска")
ok(gm.get(f"/campaign/{cid}/tables/nope").status_code == 404, "нет такой таблицы — 404")

# ---------- бросок ----------
r = gm.post(f"/campaign/{cid}/tables/trinkets/roll", data={"csrf_token": gm.t, "roll": "37", "show": "me"}).get_json()
ok(r["ok"] and r["text"] == RD.TRINKETS[18] and not r["shown"], "37 на к100 — девятнадцатая безделушка (37–38)")
log = q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]
ok("Безделушки 2 (к100: 37)" in log["text"] and log["gm_only"] == 1, "«Только мне» — строка лога для Мастера")
ok(not any("Безделушки" in t["text"] for t in pl.get("/live").get_json()["toasts"]), "игроки о нём не знают")
r = gm.post(f"/campaign/{cid}/tables/wild-magic/roll", data={"csrf_token": gm.t, "roll": "100", "show": "all"}).get_json()
ok(r["shown"] and q("SELECT gm_only FROM log_entries ORDER BY id DESC LIMIT 1")[0]["gm_only"] == 0, "«Показать всем» — строка лога всем")
live = pl.get("/live").get_json()
ok(any("(к100: 100) — " in t["text"] for t in live["toasts"]) and not any(e["kind"] == "table" for e in live["fx"]), "у игрока — уведомление с результатом, без заставки")
ok(gm.post(f"/campaign/{cid}/tables/injuries/roll", data={"csrf_token": gm.t, "roll": "21"}).status_code == 400, "21 на к20 не бывает")
ok(len(q("SELECT 1 FROM table_rolls")) == 2 and "Недавние результаты" in gm.get(f"/campaign/{cid}/tables").get_data(as_text=True),
   "результаты записаны — список «Недавние»")

# ---------- действия строк ----------
r = gm.post(f"/campaign/{cid}/tables/loot-cr5/apply", data={"csrf_token": gm.t, "roll": "40", "coin_0": "21", "coin_1": "7"}).get_json()
coins = json.loads(q("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,))[0]["data"])
ok(r["ok"] and coins.get("sp") == 210 and coins.get("gp") == 70, "сокровища: 6к6 = 21 → 210 см, 2к6 = 7 → 70 зм в добыче")
ev = [json.loads(r["data"]) for r in q("SELECT data FROM fx_events WHERE kind = 'loot' ORDER BY id")]
ok(ev and ev[-1]["item"]["k"] == "coins" and not q("SELECT 1 FROM fx_events WHERE kind = 'loot-cards'"), "только монеты — одна карта с монетами")
ok(gm.post(f"/campaign/{cid}/tables/loot-cr5/apply", data={"csrf_token": gm.t, "roll": "40", "coin_0": "21"}).status_code == 400,
   "пока не вписано, что выпало на все кости, — не кладётся")
r = gm.post(f"/campaign/{cid}/tables/madness-short/apply", data={"csrf_token": gm.t, "roll": "85", "hero": [str(heroes["Торин"])], "rounds": "3", "dur": "5"}).get_json()
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Торин"],))[0]["data"])
ok(r["ok"] and any(c["key"] == "stunned" for c in st["conditions"]) and any(m.get("cnd") == "stunned" and m["rounds"] == 3 for m in st["marks"]), "безумие 81–90: Торин ошеломлён на 3 раунда")
ok(any(m["t"] == "Не в себе" and m["me"] == "Ступор" for m in st.get("marks", [])) and "Торин: не в себе" in r["done"], "герою — как из окна «Недуги»: другие видят «Не в себе», хозяин — что с ним")
ok(q("SELECT undo FROM log_entries WHERE text LIKE '🌀 Торин: короткое безумие%' ORDER BY id DESC LIMIT 1")[0]["undo"], "действие можно отменить")
r = gm.post(f"/campaign/{cid}/tables/injuries/apply", data={"csrf_token": gm.t, "roll": "4", "hero": [str(heroes["Элара"])]}).get_json()
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Элара"],))[0]["data"])
ok(r["ok"] and any("хромота" in m["t"] for m in st.get("marks", [])), "травма — эффект на героине")
gm.post(f"/campaign/{cid}/tables/injuries/apply", data={"csrf_token": gm.t, "roll": "1", "hero": [str(heroes["Элара"])]})
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Элара"],))[0]["data"])
ok(sum(1 for m in st["marks"] if m["t"].startswith("Травма")) == 2, "травмы копятся, а не заменяют друг друга")
ok(gm.post(f"/campaign/{cid}/tables/injuries/apply", data={"csrf_token": gm.t, "roll": "18", "hero": [str(heroes["Элара"])]}).status_code == 400,
   "у «Небольшого шрама» действия нет")
ok(gm.post(f"/campaign/{cid}/tables/injuries/apply", data={"csrf_token": gm.t, "roll": "4"}).status_code == 400, "без героя — нельзя")
r = gm.post(f"/campaign/{cid}/tables/massive-damage/apply", data={"csrf_token": gm.t, "roll": "1", "hero": [str(heroes["Торин"])]}).get_json()
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Торин"],))[0]["data"])
ok(r["ok"] and st["hp"] == 0 and any(c["key"] == "unconscious" for c in st["conditions"]) and st["death"] == {"s": 0, "f": 0},
   "массивный урон 1: Торин на 0 хитов, без сознания, спасброски от смерти")
ok(q("SELECT undo FROM log_entries WHERE text LIKE '🎲 Массивный урон%' ORDER BY id DESC LIMIT 1")[0]["undo"], "уронить до 0 можно отменить")
r = gm.post(f"/campaign/{cid}/tables/massive-damage/apply", data={"csrf_token": gm.t, "roll": "3", "hero": [str(heroes["Элара"]), str(heroes["Торин"])]}).get_json()
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Элара"],))[0]["data"])
ok(r["ok"] and st["hp"] == 0 and st["death"] == {"s": 3, "f": 0} and "стабилизирован" in r["done"], "2–3: Элара на 0 хитов и стабилизирована")
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Торин"],))[0]["data"])
ok(st["death"] == {"s": 3, "f": 0} and "уже на 0 хитов" in r["done"], "Торин уже на 0 — только стабилизируется")
r = gm.post(f"/campaign/{cid}/tables/massive-damage/apply", data={"csrf_token": gm.t, "roll": "9", "hero": [str(heroes["Элара"])]}).get_json()
st = json.loads(q("SELECT data FROM character_state WHERE character_id = ?", (heroes["Элара"],))[0]["data"])
ok(r["ok"] and [m["nr"] for m in st["marks"] if m.get("sp") == "shock-noreact"] == [1], "8–10: без реакций до конца следующего хода")
from turntables import tracker as TR
hero = TR.Ctx("Гость", hp_max=20)
st, notes = dict(TR.default_state(), hp=12, form={"name": "Волк", "hp": 5, "hp_max": 11}), []
RT.drop_to_zero(st, hero, False, notes)
ok(st["form"] is None and st["hp"] == 12 and st["form_end"] and "облик спал" in notes[0], "в облике до 0 падают хиты формы — облик спадает")
st, notes = dict(TR.default_state(), hp=12, marks=[{"k": "spell", "sp": "death-ward", "t": "Защита от смерти"}]), []
RT.drop_to_zero(st, hero, False, notes)
ok(st["hp"] == 1 and not st["marks"] and not st["conditions"], "«Защита от смерти» оставляет 1 хит")
st, notes = dict(TR.default_state(), hp=12, conc={"spell": "Благословение", "rounds": 10}), []
RT.drop_to_zero(st, hero, True, notes)
ok(st["hp"] == 0 and st["conc"] is None and st["death"] == {"s": 3, "f": 0}, "на 0 хитов концентрация теряется")
ok(RT.parse_act("hp0-stable", "") == {"t": "hp0-stable"} and RT.act_text({"t": "hp0"}) == "Хиты до 0", "«Хиты до 0» есть и в своих таблицах")
ok(pl.post(f"/campaign/{cid}/tables/loot-cr0/apply", data={"csrf_token": pl.t, "roll": "50", "coin_0": "9"}).status_code in (302, 403),
   "игрок действия таблиц не выполняет")

# ---------- свои таблицы ----------
r = gm.post(f"/campaign/{cid}/tables/parse", data={"csrf_token": gm.t, "die": "6", "text": "1-2 Слухи о драконе\n3–4: Пьяная драка\n5 Ничего"}).get_json()
ok(len(r["rows"]) == 3 and r["problems"] and "6" in r["problems"][0], "«Вставить списком»: строки и подсказка про непокрытое 6")
form = {"csrf_token": gm.t, "name": "Таверна «Пьяный гусь»", "die": "6", "cat": "Город", "note": "Раз за вечер",
        "lo": ["1", "3", "5"], "hi": ["2", "4", "6"], "text": ["Слухи о драконе", "Пьяная драка", "Находка под лавкой"],
        "act": ["", "combat", "loot"], "param": ["", "1к4 Обыватель", "Кольцо; 1к6 зм"], "pcond": ["blinded"] * 3, "pact": ["other"] * 3}
r = gm.post(f"/campaign/{cid}/tables/new", data=form)
own = q("SELECT * FROM random_tables")
ok(r.status_code == 302 and len(own) == 1 and own[0]["die"] == 6, "своя таблица сохранена")
rows = json.loads(own[0]["rows"])
ok(rows[1]["act"] == {"t": "combat", "enemies": [{"name": "Обыватель", "count": "1к4"}]} and rows[2]["act"]["items"] == ["Кольцо"],
   "действия своей таблицы разобраны")
tid = own[0]["id"]
page = gm.get(f"/campaign/{cid}/tables/{tid}/edit").get_data(as_text=True)
ok("1к4 Обыватель" in page and "Кольцо; 1к6 зм" in page, "редактор показывает действия текстом")
ok("Таверна «Пьяный гусь»" in gm.get(f"/campaign/{cid}/tables").get_data(as_text=True).replace("&#34;", '"'), "в списке — в своём разделе")
r = gm.post(f"/campaign/{cid}/tables/{tid}/roll", data={"csrf_token": gm.t, "roll": "4", "show": "all"}).get_json()
ok(r["text"] == "Пьяная драка", "бросок по своей таблице")
r = gm.post(f"/campaign/{cid}/tables/{tid}/apply", data={"csrf_token": gm.t, "roll": "5", "coin_0": "4"}).get_json()
ev = [json.loads(e["data"]) for e in q("SELECT data FROM fx_events WHERE kind = 'loot-cards' ORDER BY id")]
ok(r["ok"] and len(ev) == 1 and [(i["n"], i["k"] == "coins") for i in ev[0]["items"]] == [("Кошель с монетами", True), ("Кольцо", False)]
   and ev[0]["items"][0]["s"] == "4 зм" and ev[0]["by"] == "gm" and ev[0]["coins"] == "", "предмет и монеты из таблицы — сундук с картами, раскрывает Мастер")
r = gm.post(f"/campaign/{cid}/tables/new", data=dict(form, name=""))
ok(r.status_code == 200 and len(q("SELECT 1 FROM random_tables")) == 1, "без названия не сохраняется")
gm.post(f"/campaign/{cid}/tables/enc-forest/copy", data={"csrf_token": gm.t})
cp = q("SELECT * FROM random_tables WHERE src = 'enc-forest'")
ok(cp and cp[0]["name"] == "Встречи: лес (своя)" and len(json.loads(cp[0]["rows"])) == 14, "встроенную можно скопировать")
ok(gm.post(f"/campaign/{cid}/tables/trinkets/delete", data={"csrf_token": gm.t}).status_code == 404, "встроенную удалить нельзя")
gm.post(f"/campaign/{cid}/tables/{cp[0]['id']}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM random_tables WHERE src = 'enc-forest'"), "свою — можно")

# ---------- броски из других мест ----------
import io
from PIL import Image
png = io.BytesIO(); Image.new("RGB", (60, 40), (10, 80, 30)).save(png, "PNG"); png.seek(0)
gm.post(f"/campaign/{cid}/map/upload", content_type="multipart/form-data", data={"csrf_token": gm.t, "title": "Мир", "file": (png, "мир.png")})
mid = q("SELECT id FROM campaign_maps WHERE campaign_id = ? AND title = 'Мир'", (cid,))[0]["id"]
ok('data-rtable="cat:Встречи"' in gm.get(f"/campaign/{cid}/map?m={mid}").get_data(as_text=True), "на карте — «Встреча в пути»: таблицы раздела «Встречи»")
ok('data-rtable=""' in gm.get(f"/campaign/{cid}/party").get_data(as_text=True), "на «Отряде» — кнопка «Таблица»")
print("ALL OK")
