"""Генераторы Мастера: клад, лавка и встреча. Таблицы без дыр, расчёт по вписанным броскам, доступ только
Мастеру, игроки не видят результат, пока Мастер не выдал; «В добычу отряда» кладёт через прежнюю форму добычи,
лавка сохраняется текстовым материалом и видна игрокам только после «Показать»; встреча собирается из бестиария
по расчёту сложности поля, уходит в окно начала боя или группой врагов на поле."""
import html as H
import json
import re
from urllib.parse import parse_qs, urlsplit
from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import bestiary as B
from turntables import generators as G
from turntables import inventory
from turntables import random_tables as RT
from turntables import vtt_prep as VP


def fields(page, cls):
    """Поля формы с классом cls так, как их отправит браузер: [(имя, значение)]; у списка — первый вариант."""
    form = re.search(r'<form[^>]*class="[^"]*\b' + cls + r'\b[^"]*"[^>]*>(.*?)</form>', page, re.S).group(1)
    out = []
    for m in re.finditer(r'<input[^>]*\bname="([^"]+)"[^>]*\bvalue="([^"]*)"|<select[^>]*\bname="([^"]+)"[^>]*>\s*<option value="([^"]*)"', form):
        out.append((m.group(1) or m.group(3), H.unescape(m.group(2) if m.group(1) else m.group(4))))
    return out


# ---------- без базы: клад ----------
for tier, t in G.HOARD.items():
    tb = G.hoard_tables(tier)
    ok(not RT.check_rows(tb["vals"], 100) and not RT.check_rows(tb["items"], 100), f"клад «{G.TIER_NAMES[tier]}»: таблицы покрывают к100 без дыр и повторов")
    ok(all(k in G.COINS for _, _, k in t["coins"]) and all(G.dice_range(d)[0] >= 1 for d, _, _ in t["coins"]), f"клад «{G.TIER_NAMES[tier]}»: монеты и кости понятны")
ok(all(inventory.catalog_form(inventory.GEAR[srd]["name"]) for srd in G.POTION_RARITY), "зелья клада есть в справочнике снаряжения")
ok(G.d100("00") == 100 and G.d100("0") == 100 and G.d100("7") == 7 and G.d100("") is None and G.d100("101") is False and G.d100("сто") is False,
   "к100: «00» — это 100, пусто — не бросали, лишнее — ошибка")
ok(G.dice_range("4к6") == (4, 24) and G.dice_range("10к6") == (10, 60), "что может выпасть на костях")
ok([G.tier_for(x) for x in ([1, 2], [5, 6], [12], [18, 20], [])] == ["0", "5", "11", "17", "0"], "опасность по среднему уровню отряда")
ok(G.hoard("0", 4, [14, None], None, None)["coins"] == {"gp": 140}, "монеты: 4к6 = 14 → 140 зм на четверых; чего не бросали — нет")
ok(G.hoard("0", 6, [14, None], None, None)["coins"] == {"gp": 210} and G.hoard("0", 2, [14, 20], None, None)["coins"] == {"gp": 70, "sp": 100},
   "монеты пересчитаны на размер отряда")
r = G.hoard("0", 4, [None, None], 30, None)["rows"]
ok(len(r) == 1 and r[0]["name"] == "Драгоценный камень (10 зм)" and r[0]["qty"] == 6 and r[0]["kind"] == "treasure", "ценности: к100 = 30 → шесть камней по 10 зм")
ok(G.hoard("0", 2, [None, None], 30, None)["rows"][0]["qty"] == 3 and not G.hoard("0", 4, [None, None], 5, None)["rows"], "камни — на отряд; 01–20 — ценностей нет")
r = G.hoard("0", 3, [None, None], None, 40)["rows"]
ok(len(r) == 1 and r[0]["name"] == "Зелье лечения" and r[0]["qty"] == 2 and r[0]["rarity"] == "common", "предметы: зелья лечения — по одному на двоих")
r = G.hoard("0", 4, [None, None], None, 70, ["wizard"])["rows"][0]
ok(r["spells"] and "Волшебная стрела" in r["spells"]["fit"] and "Волшебная стрела" not in r["spells"]["rest"] and r["rarity"] == "common",
   "свиток 1 круга: заклинания из справочника, сначала из списков классов отряда")
ok(not G.hoard("0", 4, [None, None], None, 70, ["fighter"])["rows"][0]["spells"]["fit"], "в отряде без заклинателей подходящих нет — весь список общий")
r = G.hoard("5", 4, [None] * 3, None, 99)["rows"]
ok([x["rarity"] for x in r] == ["rare", "uncommon"] and all(x.get("own") and x["kind"] == "magic" for x in r),
   "магический предмет: сайт называет редкость, название вписывает Мастер")
ok([G.scroll_rarity(n) for n in (0, 1, 2, 3, 4, 5, 6, 8, 9)] == ["common", "common", "uncommon", "uncommon", "rare", "rare", "veryrare", "veryrare", "legendary"],
   "редкость свитка по кругу")

# ---------- без базы: лавка ----------
ok(not RT.check_rows(G.shop_magic_rows(), 100), "лавка: таблица магических товаров покрывает к100 без дыр и повторов")
costs = [d.get("cost") for src in (inventory.WEAPONS, inventory.ARMOR, inventory.GEAR) for d in src.values() if d.get("cost")]
ok(costs and all(G.parse_cost(c) for c in costs), "все цены справочника снаряжения понятны сайту")
ok(G.parse_cost("1 зм за 20") == {"lo": 100, "hi": None, "per": 20} and G.parse_cost("5–20 зм") == {"lo": 500, "hi": 2000, "per": None}
   and G.parse_cost("даром") is None, "цена: «за 20», диапазон, непонятное — None")
ok([G.haggle(v) for v in (None, 3, 7, 12, 17, 25)] == [0, 20, 10, 0, -10, -20], "торг: поправка по итогу Убеждения")
ok(G.price_text(G.adjust(5000, -10)) == "45 зм" and G.price_text(G.adjust(100, 10)) == "1 зм 1 см" and G.price_text(G.adjust(1, -20)) == "1 мм"
   and G.price_text(G.adjust(150000, 10)) == "1\u00a0650 зм", "цены: округление и запись монетами")
ok(G.cost_text(G.parse_cost("1 зм за 20"), 20) == "1 зм 2 см за 20" and G.cost_text(G.parse_cost("5–20 зм"), -10) == "4 зм 5 см – 18 зм", "цена за связку и диапазон")
names = lambda rows: {g["name"] for g in rows}  # noqa: E731
ok({"Длинный меч", "Латы", "Щит", "Стрелы"} <= names(G.shop_goods("smith", None, True)), "кузница: оружие, доспехи, щит, стрелы")
ok("Латы" not in names(G.shop_goods("smith", 10000, True)) and "Дубинка" in names(G.shop_goods("smith", 500, True)), "размер лавки отсекает дорогое")
ok("Зелье лечения" in names(G.shop_goods("alchemy", None, True)) and "Зелье лечения" not in names(G.shop_goods("alchemy", None, False))
   and "Противоядие" in names(G.shop_goods("alchemy", None, False)), "без магии — даже зелий лечения нет")
ok(all(G.shop_goods(k, None, True) for k, _, _ in G.SHOPS), "у каждого вида лавки есть товары из справочника")
r = G.shop_magic([10, 70, 30], -10, ["wizard"])
ok(r[0]["name"] == "Зелье лечения" and r[0]["qty"] == 3 and r[0]["price"] == "45 зм" and r[0]["base"] == "50 зм", "магический товар: зелье по цене справочника со скидкой")
ok(r[1].get("own") and r[1]["rarity"] == "uncommon" and r[1]["base"] == "300 зм" and r[2]["spells"]["fit"], "предмет — редкость и цена сайта; свиток — со списком заклинаний")
body = G.shop_body("alchemy", "shop", -10, [("Зелье лечения", 3, "45 зм")], G.shop_goods("alchemy", 10000, False, -10))
ok("со скидкой 10%" in body and "- Зелье лечения × 3 — 45 зм" in body and "- Противоядие — 45 зм" in body, "текст материала: особые товары и обычные с ценами")

# ---------- без базы: встреча ----------
srd = {m["name"]: m for m in B.SRD}
for k, name, _ in G.TERRAINS:
    ns = G.terrain_names(k)
    ok(len(ns) >= 20 and len(set(ns)) == len(ns) and all(n in srd for n in ns), f"встреча, «{name}»: существа есть в бестиарии, без повторов")
ok(G.group_for(0, [3] * 4, 2) is None and G.group_for(50, [], 2) is None and G.group_for(155000, [1] * 4, 1) is None,
   "нет опыта, нет отряда или существо не по силам — строки не будет")
bad = [(xp, lv, rank) for lv in ([1] * 4, [3, 3], [5] * 5, [11] * 4, [20] * 3) for _, _, rank in G.DIFFS for xp in (10, 25, 100, 450, 1800, 5900, 13000)
       if (G.group_for(xp, lv, rank) or 0) and VP.difficulty([xp] * G.group_for(xp, lv, rank), lv)["rank"] != rank]
ok(not bad, "число существ даёт ровно ту сложность, что просили")
ok(G.group_for(50, [3] * 4, 4) and VP.difficulty([50] * (G.group_for(50, [3] * 4, 4) - 1), [3] * 4)["rank"] < 4, "смертельный бой — самое малое число существ")
forest = [{"name": n, "ref": B.ref_of(srd[n]), "cr": srd[n]["cr"], "xp": G.mon_xp(srd[n])} for n in G.terrain_names("forest")]
for lv, rank in (([3, 3], 2), ([1] * 4, 1), ([12] * 5, 4), ([5] * 4, 3)):
    t = G.encounter_table(forest, lv, rank)
    ok(t and len(t) <= 20 and not RT.check_rows(t, 20) and all(1 <= r["n"] <= G.MAX_COUNT and VP.difficulty([r["xp"]] * r["n"], lv)["rank"] == rank for r in t),
       f"таблица встреч (уровни {lv}, ступень {rank}): к20 без дыр, каждая строка нужной сложности")
t = G.encounter_table(forest[:1], [3, 3], 2)
ok(len(t) == 1 and (t[0]["lo"], t[0]["hi"]) == (1, 20) and t[0]["text"] == f"Волк × {t[0]['n']}" and "опыта" in t[0]["calc"], "одно подходящее существо — вся к20 его")
ok(G.encounter_table([], [3, 3], 2) == [] and G.encounter_table(forest, [], 2) == [], "нет существ или отряда — таблицы нет")

# ---------- с базой ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status = 'current'")[0]["id"]
anon = A.app.test_client()
ok(anon.get(f"/campaign/{cid}/generators/hoard").status_code == 302, "без входа — на страницу входа")
ok(pl.get(f"/campaign/{cid}/generators").status_code == 403 and pl.get(f"/campaign/{cid}/generators/hoard?coin_0=14").status_code == 403,
   "игрок генераторы не открывает")
page = gm.get(f"/campaign/{cid}/generators").get_data(as_text=True)
ok("Клад" in page and f"/campaign/{cid}/generators/hoard" in page, "Мастер видит плитку «Клад»")
ok(f"/campaign/{cid}/generators" in gm.get("/").get_data(as_text=True) and f"/campaign/{cid}/generators" not in pl.get("/").get_data(as_text=True),
   "плитка «Генераторы» на главной — только у Мастера")
ok(f"/campaign/{cid}/generators" in gm.get(f"/campaign/{cid}/tables").get_data(as_text=True), "ссылка со страницы таблиц случайностей")
page = gm.get(f"/campaign/{cid}/generators/hoard").get_data(as_text=True)
ok("Что в кладе" not in page and 'name="coin_0"' in page and "Таблицы клада" in page, "без бросков — только форма и таблицы")

before = (len(q("SELECT 1 FROM log_entries")), len(q("SELECT 1 FROM fx_events")), len(q("SELECT 1 FROM loot")))
url = f"/campaign/{cid}/generators/hoard?tier=0&coin_0=14&coin_1=20&vals=30&items=40"
page = gm.get(url).get_data(as_text=True)
f = fields(page, "gn-loot")
d = dict(f)
ok("Что в кладе" in page and d.get("c_gp") == "70" and d.get("c_sp") == "100", "отряд из двух героев: 14 → 70 зм, 20 → 100 см")
ok(d.get("r0_name") == "Драгоценный камень (10 зм)" and d.get("r0_qty") == "3" and d.get("r1_name") == "Зелье лечения" and d.get("r1_qty") == "1",
   "камни и зелья пересчитаны на двоих")
ok('class="on"' in page, "выпавшие строки таблиц подсвечены")
ok(before == (len(q("SELECT 1 FROM log_entries")), len(q("SELECT 1 FROM fx_events")), len(q("SELECT 1 FROM loot"))),
   "генератор ничего не записал: ни лога, ни сцены, ни добычи")
seen = pl.get(f"/campaign/{cid}/party").get_data(as_text=True) + json.dumps(pl.get("/live?cid=%d" % cid).get_json(), ensure_ascii=False)
ok("Драгоценный камень" not in seen and "генератор" not in seen.lower(), "игрок результата не видит, пока Мастер не выдал")
page = gm.get(f"/campaign/{cid}/generators/hoard?tier=0&coin_0=99").get_data(as_text=True)
ok("от 4 до 24" in page and "Что в кладе" not in page, "невозможный бросок — подсказка, результата нет")
ok("Ценностей нет" in gm.get(f"/campaign/{cid}/generators/hoard?tier=17&vals=5").get_data(as_text=True), "пустая строка таблицы так и названа")
page = gm.get(f"/campaign/{cid}/generators/hoard?tier=0&items=00").get_data(as_text=True)
ok("Магический предмет (необычный)" in page and "data-own" in page, "«00» на к100 — это 100; предмет Мастер вписывает сам")
page = gm.get(f"/campaign/{cid}/generators/hoard?tier=0&items=70").get_data(as_text=True)
ok('value="Свиток заклинания: Волшебная стрела"' in page and "заклинание выберу позже" in page, "свиток: список заклинаний из справочника")

# «В добычу отряда»: те же поля уходят в прежнюю форму добычи
send = {"csrf_token": gm.t, "row": [v for k, v in f if k == "row"]}
send.update({k: v for k, v in f if k not in ("csrf_token", "row")})
r = gm.post(f"/campaign/{cid}/loot", data=send)
loot = {x["name"]: x for x in q("SELECT * FROM loot WHERE campaign_id = ?", (cid,))}
ok(r.status_code == 302 and loot["Драгоценный камень (10 зм)"]["qty"] == 3 and loot["Драгоценный камень (10 зм)"]["kind"] == "treasure",
   "камни легли в общий сундук")
ok(json.loads(loot["Зелье лечения"]["data"]).get("srd") == "potion-healing", "зелье — из справочника, со своими свойствами")
coins = json.loads(q("SELECT data FROM loot_coins WHERE campaign_id = ?", (cid,))[0]["data"])
ok(coins.get("gp") == 70 and coins.get("sp") == 100, "монеты в добыче")
line = q("SELECT * FROM log_entries WHERE text LIKE 'В общую добычу:%' ORDER BY id DESC LIMIT 1")[0]
ok(not line["gm_only"] and line["undo"], "строка лога видна всем и отменяется")
ok(q("SELECT 1 FROM fx_events WHERE kind LIKE 'loot%'"), "сцена добычи запущена")
ok("Драгоценный камень" in pl.get(f"/campaign/{cid}/party").get_data(as_text=True), "после выдачи игрок видит клад в добыче")

# ---------- лавка ----------
shop = f"/campaign/{cid}/generators/shop"
ok(pl.get(shop + "?go=1").status_code == 403 and pl.post(shop + "/save", data={"csrf_token": pl.t, "kind": "smith"}).status_code == 403
   and not q("SELECT 1 FROM handouts"), "игрок лавку не открывает и не сохраняет")
ok("Лавка" in gm.get(f"/campaign/{cid}/generators").get_data(as_text=True), "плитка «Лавка»")
page = gm.get(shop).get_data(as_text=True)
ok("Сохранить в материалы" not in page and 'name="rolls"' in page and "Таблицы лавки" in page, "без «Показать лавку» — только форма и таблицы")
page = gm.get(shop + "?go=1&kind=alchemy&size=shop&magic=low&rolls=10&persuasion=17&title=Лавка+Гретты").get_data(as_text=True)
f = fields(page, "gn-loot")
d = dict(f)
ok("Лавка Гретты" in page and "−10%" in page and "Противоядие" in page and d.get("m0_name") == "Зелье лечения" and d.get("m0_qty") == "3"
   and d.get("m0_price") == "45 зм", "алхимик, Убеждение 17: цены −10%, зелье лечения × 3 по 45 зм")
ok(not q("SELECT 1 FROM handouts"), "показ лавки ничего не сохраняет")
ok("не подходит" in gm.get(shop + "?go=1&rolls=сто").get_data(as_text=True), "непонятный бросок — подсказка")
ok("Лишние броски" in gm.get(shop + "?go=1&magic=low&rolls=10+20").get_data(as_text=True), "лишние броски не учитываются, об этом сказано")
page = gm.get(shop + "?go=1&kind=alchemy&magic=none&rolls=10").get_data(as_text=True)
ok('name="mrow"' not in page and "Зелье лечения</td>" not in page and "Противоядие</td>" in page, "без магии: ни магических товаров, ни зелий")
send = {"csrf_token": gm.t, "mrow": [v for k, v in f if k == "mrow"]}
send.update({k: v for k, v in f if k not in ("csrf_token", "mrow")})
r = gm.post(shop + "/save", data=send)
h = q("SELECT * FROM handouts")
ok(r.status_code == 302 and r.headers["Location"].endswith("#handouts") and len(h) == 1 and h[0]["title"] == "Лавка Гретты" and h[0]["kind"] == "text",
   "лавка сохранена текстовым материалом")
ok("со скидкой 10%" in h[0]["body"] and "- Зелье лечения × 3 — 45 зм" in h[0]["body"] and "- Противоядие — 45 зм" in h[0]["body"], "в материале — товары и цены с торгом")
hid = h[0]["id"]
seen = pl.get(f"/campaign/{cid}/party").get_data(as_text=True) + json.dumps(pl.get("/live?cid=%d" % cid).get_json(), ensure_ascii=False)
ok("Лавка Гретты" not in seen and "Противоядие" not in seen and pl.get(f"/handout/{hid}/content").status_code == 403,
   "игрок сохранённую лавку не видит и открыть не может")
gm.post(f"/handout/{hid}/show", data={"csrf_token": gm.t, "audience": "all", "until_closed": "1"})
ok("Противоядие" in pl.get(f"/handout/{hid}/content").get_json()["html"], "после «Показать» игрок читает прейскурант")
send.update({"m0_name": "Зелье невидимости", "m0_price": "120 зм", "title": "Лоток у ворот"})
gm.post(shop + "/save", data=send)
ok("- Зелье невидимости × 3 — 120 зм" in q("SELECT body FROM handouts WHERE title = 'Лоток у ворот'")[0]["body"], "Мастер поправил название и цену — сохранено как вписано")
send.update({"m0_name": "", "title": "Пустая полка"})
gm.post(shop + "/save", data=send)
ok("Особые товары" not in q("SELECT body FROM handouts WHERE title = 'Пустая полка'")[0]["body"], "стёртое название убирает товар")

# ---------- встреча ----------
enc = f"/campaign/{cid}/generators/encounter"
counts = lambda: [q(f"SELECT COUNT(*) n FROM {t}")[0]["n"] for t in ("combats", "combatants", "vtt_groups", "log_entries")]  # noqa: E731
was = counts()
ok(pl.get(enc).status_code == 403 and pl.post(enc + "/group", data={"csrf_token": pl.t, "ref": "srd:goblin", "n": "3"}).status_code == 403
   and not q("SELECT 1 FROM vtt_groups"), "игрок встречу не открывает и группу не сохраняет")
ok("Случайная встреча" in gm.get(f"/campaign/{cid}/generators").get_data(as_text=True), "плитка «Случайная встреча»")
page = gm.get(enc).get_data(as_text=True)
ok("Торин (3)" in page and "Элара (3)" in page and ">выбрать</a>" in page and 'class="card gn-res"' not in page and "Свои существа" not in page,
   "таблица — на отряд кампании; без броска встреча не выбрана; своих существ нет — нет и такой местности")
table = G.encounter_table(forest, [3, 3], 2)
row = RT.row_for(table, 7)
page = gm.get(enc + "?terrain=forest&diff=medium&roll=7").get_data(as_text=True)
url = H.unescape(re.search(r'href="([^"]*[?&]enemies=[^"]*)"', page).group(1))
enemies = parse_qs(urlsplit(url).query)["enemies"][0]
ok(f"<h2>{row['text']}</h2>" in page and "Начать бой" in page and "<b>выбрано</b>" in page and "средний</b> бой" in page, "бросок 7 — выбрана седьмая строка таблицы")
ok(url.endswith("#combat") and json.loads(enemies) == [{"enemy_pick": row["name"], "enemy_count": str(row["n"]), "hp_mode": "std"}],
   "«Начать бой» ведёт в окно боя с этими врагами")
ok("от 1 до 20" in gm.get(enc + "?roll=25").get_data(as_text=True), "бросок мимо к20 — подсказка")
page2 = gm.get(enc + "?terrain=forest&diff=medium&pick=2").get_data(as_text=True)
ok(f"<h2>{table[2]['text']}</h2>" in page2, "строку можно выбрать и без броска")
page3 = gm.get(enc + "?terrain=dungeon&diff=deadly&heroes=5&level=11&roll=1").get_data(as_text=True)
ok("В отряде кампании" in page3 and "Подземелье и руины: смертельный бой" in page3 and "смертельный</b> бой" in page3, "свой размер отряда, уровень, местность и сложность")
ok(counts() == was, "показ таблицы и выбор строки ничего не записывают")
seen = pl.get(f"/campaign/{cid}/party").get_data(as_text=True) + pl.get(f"/campaign/{cid}/combat").get_data(as_text=True) \
    + json.dumps(pl.get("/live?cid=%d" % cid).get_json(), ensure_ascii=False)
ok(row["name"] not in seen, "игрок выбранную встречу не видит")
# на поле: группа врагов кампании
f = fields(page, "gn-act-field")
r = gm.post(enc + "/group", data=dict(f, csrf_token=gm.t))
g = q("SELECT * FROM vtt_groups")
ok(r.status_code == 302 and "saved=1" in r.headers["Location"] and len(g) == 1 and g[0]["title"] == "Встреча: " + row["text"]
   and json.loads(g[0]["items"]) == [[row["ref"], row["n"]]] and g[0]["hidden"] == 1, "«На поле» сохраняет группу врагов, спрятанной")
ok("Группа уже сохранена" in gm.get(r.headers["Location"]).get_data(as_text=True), "после сохранения — подсказка, где группа")
mid = new_field(gm, cid, "Опушка", publish=True)
pal = gm.get(f"/map/{mid}/palette").get_json()["groups"]
ok(len(pal) == 1 and pal[0]["n"] == row["n"] and row["name"] in pal[0]["text"] and pal[0]["hidden"], "группа есть в палитре поля — ставится одним касанием")
ok(pl.get(f"/map/{mid}/palette").status_code == 403 and row["name"] not in pl.get(f"/campaign/{cid}/map?f={mid}").get_data(as_text=True),
   "игрок группу не видит")
ok(gm.post(enc + "/group", data={"csrf_token": gm.t, "ref": "srd:нет", "n": "2"}).status_code == 302 and len(q("SELECT 1 FROM vtt_groups")) == 1,
   "без существа группа не сохраняется")
for i in range(VP.MAX_GROUPS - 1):
    x("INSERT INTO vtt_groups (campaign_id, title, items, hidden, created_at) VALUES (?, ?, '[]', 0, '')", (cid, f"г{i}"))
gm.post(enc + "/group", data=dict(f, csrf_token=gm.t))
ok(len(q("SELECT 1 FROM vtt_groups")) == VP.MAX_GROUPS, "лишняя группа не сохраняется")
x("DELETE FROM vtt_groups WHERE title LIKE 'г%'")
# в бой: окно начала боя отправляет ту же очередь врагов
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [str(torin)], "enemies": enemies})
foes = q("SELECT * FROM combatants WHERE kind = 'enemy'")
ok(len(foes) == row["n"] and all(e["monster"] == row["ref"] and e["hp"] for e in foes), "бой начат: врагов столько же, из бестиария, с хитами")
ok(row["name"] in pl.get(f"/campaign/{cid}/combat").get_data(as_text=True), "после начала боя игрок видит врагов")
page = gm.get(enc + "?terrain=forest&diff=medium&roll=7").get_data(as_text=True)
ok("Добавить в идущий бой" in page and "add_enemies=" in page, "бой уже идёт — встреча добавляется в него")
x("INSERT INTO monsters (name, data, created_at, updated_at) VALUES ('Болотный страж', ?, '', '')", (json.dumps({"cr": "1", "xp": 200, "hp": 30}),))
page = gm.get(enc + "?terrain=own&diff=medium").get_data(as_text=True)
ok("Свои существа" in page and "Болотный страж" in page, "свои существа Мастера — отдельной «местностью»")
print("ALL OK")
