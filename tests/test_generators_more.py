"""Генераторы Мастера из нескольких таблиц (turntables/gen_*.py): погода, случайный НПС, находка в пути, книги и названия мест. Таблицы без дыр,
бросок Мастера главнее, «другое» меняет одну строку, доступ только Мастеру, игроки ничего не видят, пока Мастер не объявил,
не поставил или не показал. НПС создаётся спрятанным; тайна и цели — в заметках Мастера. Заметки Мастера к находке
игрокам не уходят; метка на карте — спрятанная. Особенность книги знает только Мастер; в списке полки нет цен.
Названия мест: у каждого стиля свои слова для каждого вида места, статья в вики — секретная."""
import html as H
import json
import re
from werkzeug.datastructures import MultiDict
from vtt_util import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import gen_book as GB
from turntables import gen_find as GF
from turntables import gen_npc as GN
from turntables import gen_place as GP
from turntables import gen_weather as GW
from turntables import generators as G
from turntables import random_tables as RT
from turntables import vtt_weather as VW


def sent(page, cls):
    """Поля формы с классом cls так, как их отправит браузер: флажки — только отмеченные, у списка — выбранный вариант."""
    form = re.search(r'<form[^>]*class="[^"]*\b' + cls + r'\b[^"]*"[^>]*>(.*?)</form>', page, re.S).group(1)
    out = []
    for m in re.finditer(r'<input([^>]*)>|<select[^>]*\bname="([^"]+)"[^>]*>(.*?)</select>|<textarea[^>]*\bname="([^"]+)"[^>]*>(.*?)</textarea>', form, re.S):
        if m.group(1) is not None:
            a = m.group(1)
            name, val = re.search(r'\bname="([^"]+)"', a), re.search(r'\bvalue="([^"]*)"', a)
            if name and (not re.search(r'type="checkbox"', a) or " checked" in a):
                out.append((name.group(1), H.unescape(val.group(1) if val else "")))
        elif m.group(2):
            opts = re.findall(r'<option value="([^"]*)"( selected)?', m.group(3))
            out.append((m.group(2), H.unescape(next((v for v, s in opts if s), opts[0][0]))))
        else:
            out.append((m.group(4), H.unescape(m.group(5))))
    return out


def post_form(c, url, pairs, **over):
    """Отправить поля формы как браузер, заменив поля из over; с CSRF."""
    md = MultiDict([(k, v) for k, v in pairs if k not in over and k != "csrf_token"])
    for k, v in over.items():
        md.add(k, v)
    md.add("csrf_token", c.t)
    return c.post(url, data=md)


# ---------- без базы: общее ----------
ok(G.die_value("00", 100) == 100 and G.die_value("0", 10) == 10 and G.die_value("0", 20) is False and G.die_value("", 20) is None
   and G.die_value("21", 20) is False and G.die_value("семь", 20) is False and G.die_value(" 7 ", 20) == 7,
   "вписанный бросок: «00» на к100 — 100, «0» на к10 — 10, пусто — не бросали, мимо кости — ошибка")
ok(G.site_roll(5, "sky", 20) == G.site_roll(5, "sky", 20) and 1 <= G.site_roll(5, "sky", 20) <= 20
   and len({G.site_roll(5, "sky", 20, n) for n in range(40)}) > 5, "бросок сайта повторим, «другое» даёт новые числа")
defs = [("a", "А", 20), ("b", "Б", 100)]
rolls, again, raw, errors = G.read_rolls({"a": "7", "b": "00", "x_b": "2"}, defs)
ok(rolls == {"a": 7, "b": 100} and again == {"b": 2} and not errors and G.roll_args(raw, again) == {"a": "7", "b": "00", "x_b": 2}, "броски и «другое» читаются из адреса")
ok(G.read_rolls({"a": "25"}, defs)[3] == ["А: на к20 выпадает от 1 до 20 — проверьте «25»."], "бросок мимо кости — подсказка")
got = G.roll_all(defs, {"a": 7, "b": None}, {}, 11)
ok(got["a"] == (7, True) and got["b"][1] is False and G.roll_all(defs, {"a": None, "b": None}, {}, 11)["b"] == got["b"]
   and G.again_args({"a": "7", "seed": 11}, "a", {}) == {"seed": 11, "x_a": 1}, "бросок Мастера не меняет остальные; «другое» убирает его и просит следующий")
rows = G.table_rows([str(i) for i in range(50)], 100)
ok(not RT.check_rows(rows, 100) and rows[0]["label"] == "01–02" and G.row_at(list(range(50)), 100, 100) == 49 and G.row_at(list(range(50)), 100, 3) == 1
   and G.row_at(list(range(20)), 20, 20) == 19, "строки делят кость поровну")
ok(G.sexed("сбежал{|а}, и {он|она} рад{|а}", False) == "сбежал, и он рад" and G.sexed("сбежал{|а}, и {он|она} рад{|а}", True) == "сбежала, и она рада", "род в тексте")

# ---------- без базы: погода ----------
for cl, _, _ in GW.CLIMATES:
    for se, _ in GW.SEASONS:
        tb = GW.tables(cl, se)
        ok(sum(GW.SKY_COUNTS[cl][se]) == 20 and all(not RT.check_rows(tb[k], 20) for k in ("sky", "wind", "temp")), f"погода {cl}/{se}: таблицы покрывают к20")
ok(GW.degrees(9) == "+9°" and GW.degrees(-7) == "−7°" and GW.degrees(0) == "0°", "градусы со знаком")
day = GW.day_of("temperate", "autumn", {"sky": (20, True), "wind": (1, True), "temp": (10, True)})
ok(day["kind"] == "storm" and day["sky_text"] == "Гроза с ливнем" and day["wind"] == "strong" and day["field"] == {"k": "storm", "p": 3, "wind": True}
   and len(day["rules"]) == 2 and day["t"] == 8 and day["night"] == 1 and "днём около +8°, ночью около +1°" in day["text"], "осенняя гроза: ливень, сильный ветер, две подсказки правил")
day = GW.day_of("cold", "winter", {"sky": (20, True), "wind": (1, True), "temp": (1, True)})
ok(day["sky_text"] == "Метель" and day["field"]["k"] == "blizzard" and day["t"] == -30 and any("Лютый холод" in r for r in day["rules"])
   and any("труднопроходимая" in r for r in day["rules"]) and day["temp_text"] == "трескучий мороз", "зимой на севере буря — метель, с лютым холодом и снегом по колено")
day = GW.day_of("desert", "summer", {"sky": (20, True), "wind": (1, True), "temp": (20, True)})
ok(day["sky_text"] == "Песчаная буря" and day["field"]["k"] == "sand" and day["t"] == 50 and any("Сильная жара" in r for r in day["rules"]), "в пустыне буря песчаная, а жара опасна")
day = GW.day_of("temperate", "summer", {"sky": (1, True), "wind": (1, True), "temp": (10, True)})
ok(day["field"] is None and day["rules"] == [] and day["field_title"] == "Ясно" and day["text"].startswith("Ясно, безветрие, тепло"), "ясный тихий день: на поле ясно, правил нет")
ok(GW.day_of("temperate", "summer", {"sky": (1, True), "wind": (20, True), "temp": (10, True)})["field"] == {"k": "", "p": 2, "wind": True}, "сильный ветер без осадков — тоже погода поля")
ok(GW.day_of("temperate", "winter", {"sky": (15, True), "wind": (1, True), "temp": (10, True)})["sky_text"] == "Небольшой снег"
   and GW.day_of("temperate", "spring", {"sky": (15, True), "wind": (1, True), "temp": (10, True)})["sky_text"] == "Мелкий дождь", "осадки по температуре: снег или дождь")
none = {"sky": None, "wind": None, "temp": None}
a7, b7 = GW.forecast("coast", "autumn", 7, none, {}, 42), GW.forecast("coast", "autumn", 7, none, {}, 42)
ok(len(a7) == 7 and [d["text"] for d in a7] == [d["text"] for d in b7] and [d["d"] for d in a7] == list(range(1, 8)), "прогноз на неделю повторим")
ok(GW.forecast("coast", "autumn", 7, none, {}, 43)[0]["rolls"] != a7[0]["rolls"] or GW.forecast("coast", "autumn", 7, none, {}, 44)[0]["rolls"] != a7[0]["rolls"], "другой подбор — другая погода")
m3 = GW.forecast("coast", "autumn", 3, {"sky": 3, "wind": None, "temp": None}, {}, 42)
ok(m3[0]["rolls"]["sky"] == (3, True) and m3[0]["rolls"]["wind"] == a7[0]["rolls"]["wind"] and all(not d["rolls"]["sky"][1] for d in m3[1:]),
   "бросок Мастера — на первый день и не меняет остальные броски")
ok(GW.forecast("coast", "autumn", 1, none, {"sky": 1}, 42)[0]["rolls"]["wind"] == a7[0]["rolls"]["wind"], "«другое» у неба не трогает ветер")
ok(all(VW.clean(d["field"]) == d["field"] for s in range(1, 60) for d in GW.forecast("mountains", "winter", 3, none, {}, s)), "погода для поля — всегда из видов поля")

# ---------- без базы: случайный НПС ----------
ok(len(GN.LAYERS) == 12 and all(len(rows) == 20 for _, _, rows in GN.LAYERS) and len({t for _, _, rows in GN.LAYERS for t in rows}) > 230,
   "занятия: двенадцать слоёв по двадцать, почти без повторов")
ok(all(die % len(rows) == 0 and len(set(rows)) == len(rows) for _, _, die, rows in GN.PARTS), "таблицы НПС делят кость поровну, строки не повторяются")
ok(not RT.check_rows([{"lo": lo, "hi": hi} for lo, hi, *_ in GN.AGES], 20) and not RT.check_rows(GN.MOOD_ROWS, 20) and not RT.check_rows(GN.RACE_ROWS, 20)
   and all(word in A.NPC_ATTITUDES for _, _, word in GN.MOODS), "возраст, раса и отношение покрывают к20; отношение — словами карточки НПС")
texts = [t for _, _, rows in GN.LAYERS for t in rows] + [t for _, _, _, rows in GN.PARTS for t in rows] + [w for _, _, w, _, _ in GN.AGES]
ok(all(not re.search(r"[{}|]", G.sexed(t, fem)) and G.sexed(t, fem).strip() == G.sexed(t, fem) for t in texts for fem in (False, True)),
   "род в текстах раскрывается без остатка — и в мужском, и в женском")
ok(all(r in G.NAMES["age"] for r, _ in G.NAME_RACES), "возраст есть у каждой расы")
none = {}
n1, n2 = GN.npc("any", "any", "any", none, {}, 77), GN.npc("any", "any", "any", none, {}, 77)
ok({k: v for k, v in n1.items()} == {k: v for k, v in n2.items()} and n1["name"] and n1["race"] in G.NAME_RACE and n1["layer"] in GN.LAYER
   and n1["occ"] in [G.sexed(t, n1["sex"] == "f") for t in GN.LAYER[n1["layer"]][1]], "НПС повторим: тот же подбор — тот же человек")
ok(len({GN.npc("any", "any", "any", none, {}, s)["occ"] for s in range(1, 80)}) > 40 and len({GN.npc("any", "any", "any", none, {}, s)["secret"] for s in range(1, 80)}) > 40,
   "разные подборы — разные занятия и тайны")
d = GN.npc("dwarf", "f", "craft", {"occ": 4, "age": 20, "trait1": 1, "trait2": 2, "secret": 100, "mood": 1}, {}, 77)
ok(d["race"] == "dwarf" and d["sex"] == "f" and d["occ"] == "ткачиха" and d["layer_name"] == "Ремесленники" and "race" not in d["got"] and "layer" not in d["got"]
   and d["age_word"] == "старая" and 200 <= int(d["age"].split()[0]) <= 250 and d["mood"] == "Враждебно" and d["secret"] == "никакой тайны нет — и это её огорчает"
   and d["trait1"].startswith("подозрительна") and d["trait2"].startswith("доверчива") and d["got"]["trait2"] == (4, True),
   "выбранные раса, пол и слой — без бросков; броски Мастера соблюдены; одна черта дважды не выпадает; род — женский")
ok(d["value"].startswith("ценит ") and d["fear"].startswith("боится "), "что ценит и чего боится — готовыми строками характера")
m = GN.npc("dwarf", "m", "craft", {"occ": 4}, {}, 77)
ok(m["occ"] == "ткач" and m["build"] == G.sexed(G.row_at(GN.BUILD, 20, m["got"]["build"][0]), False) and m["name"] != d["name"], "тот же подбор для мужчины: «ткач», своё имя")
o = GN.npc("dwarf", "f", "craft", {"occ": 4, "age": 20, "trait1": 1, "trait2": 2, "secret": 100, "mood": 1}, {"wear": 1, "name": 1}, 77)
ok(o["wear"] != d["wear"] or GN.npc("dwarf", "f", "craft", {"occ": 4}, {"wear": 2}, 77)["wear"] != d["wear"], "«другое» у одежды даёт другую одежду")
ok(o["name"] != d["name"] and all(o[k] == d[k] for k in ("build", "mark", "speech", "want", "bond", "use", "habit")), "«другое» у имени и одежды не трогает остальные строки")
ok(GN.sentence(["Жилистый, руки в мозолях", "", "шрам через бровь.", "  "]) == "Жилистый, руки в мозолях. Шрам через бровь." and GN.sentence([]) == "", "строки карточки склеиваются в текст")

# ---------- без базы: находка в пути ----------
ok(len(GF.COMMON) == 40 and len(GF.TERRAINS) == 8 and set(GF.LOCAL) == set(GF.TERRAIN) and all(len(v) == 20 for v in GF.LOCAL.values()),
   "находки: сорок общих и по двадцать на каждую из восьми местностей")
every = GF.COMMON + [r for v in GF.LOCAL.values() for r in v]
ok(all(k in GF.KINDS and name and name[0].isupper() and body[-1] in ".»" for k, name, body in every) and all(len(name) <= 30 for _, name, _ in every),
   "у каждой находки вид, короткое название и законченный текст")
ok(all(not RT.check_rows(GF.find_rows(t), 100) and len({r["name"] for r in GF.find_rows(t)}) == 60 for t in GF.TERRAIN),
   "таблица «Находка» покрывает к100 без дыр в каждой местности, названия в ней не повторяются")
ok(all({k for k, _, _ in GF.COMMON + GF.LOCAL[t]} == set(GF.KINDS) for t in GF.TERRAIN), "в каждой местности есть находки всех видов")
ok(set(GF.DETAIL) == set(GF.KINDS) and all(len(v) == 20 and len(set(v)) == 20 for v in GF.DETAIL.values()) and len(set(GF.HOOK)) == 20,
   "подробности — своя двадцатка у каждого вида; зацепок двадцать")
f1 = GF.find("any", {}, {}, 77)
ok(f1 == GF.find("any", {}, {}, 77) and f1["terrain"] in GF.TERRAIN and "terrain" in f1["got"] and f1["detail"] in GF.DETAIL[f1["kind"]],
   "находка повторима; местность «где угодно» бросается; подробность — из таблицы своего вида")
fm = GF.find("swamp", {"what": 100, "detail": 1, "hook": 13}, {}, 77)
ok(fm["name"] == "Туман с голосами" and fm["kind"] == "omen" and fm["detail"] == "длится несколько мгновений и обрывается" and fm["hook"].startswith("Пустяк: никакой тайны")
   and "terrain" not in fm["got"] and all(v[1] for v in fm["got"].values()), "броски Мастера соблюдены; выбранную местность не бросают")
ok([GF.find(t, {"what": n}, {}, 1)["name"] for t, n in (("swamp", 40), ("swamp", 41), ("road", 43), ("road", 44), ("desert", 98))]
   == ["Звери бегут", "Гать", "Постоялый двор", "Застава", "Мираж"], "01–40 — общие находки, с 41 — местные, по три числа на строку")
ok(len({GF.find("any", {}, {}, s)["name"] for s in range(1, 150)}) > 70, "разные подборы — разные находки")
ok(GF.find("swamp", {"what": 100, "detail": 1}, {"hook": 1}, 77)["hook"] != GF.find("swamp", {"what": 100, "detail": 1}, {"hook": 2}, 77)["hook"]
   or GF.find("swamp", {"what": 100, "detail": 1}, {"hook": 3}, 77)["hook"] != fm["hook"], "«другое» у зацепки даёт другую зацепку")

# ---------- без базы: книги ----------
ok(len(GB.TOPICS) == 12 and all(len(set(t["starts"])) == 10 and len(set(t["ends"])) == 12 and len(set(t["inside"])) == 8 and t["titles"] for t in GB.TOPICS),
   "двенадцать тем: у каждой десять начал и двенадцать концов названия, восемь «что внутри»")
ok(set(GB.TOPIC_WEIGHTS) == set(GB.QUALITY_WEIGHTS) == set(GB.GOOD_STATE) == set(GB.PLACE) == set(GB.PLACE_HINT)
   and all(len(w) == 12 and sum(w) == 20 for w in GB.TOPIC_WEIGHTS.values()) and all(len(w) == 4 and sum(w) == 20 for w in GB.QUALITY_WEIGHTS.values())
   and all(sum(w for _, w in v) == 20 for v in GB.LANGS.values()) and all(not RT.check_rows(GB.topic_rows(pl_), 20) for pl_ in GB.PLACE),
   "у каждого места темы, толковость и языки раскладываются на к20 без дыр")
ok(len(set(GB.FEATURES)) == 20 and len(GB.FORMS) == 16 and all(not re.search(r"[{}|]", G.sexed(x_, fem)) for t in GB.TOPICS for x_ in t["titles"] for fem in (False, True)),
   "двадцать особенностей, шестнадцать видов книг; обращения к автору раскрываются в обоих родах")
s1 = GB.shelf("library", "any", 10, 31, {})
ok(s1 == GB.shelf("library", "any", 10, 31, {}) and len(s1) == 10 and len({b["title"] for b in s1}) == 10 and [b["i"] for b in s1] == list(range(1, 11))
   and all(b["topic"] not in ("novel", "personal") for b in s1), "полка повторима, названия на ней разные; в большой библиотеке нет романов и личных записей")
many = lambda place, topic="any": [b for s in range(1, 41) for b in GB.shelf(place, topic, 10, s, {})]  # noqa: E731
share = lambda books, test: sum(1 for b in books if test(b)) / len(books)  # noqa: E731
ok(share(many("mage"), lambda b: b["topic"] == "magic") > 0.3 and share(many("temple"), lambda b: b["topic"] == "faith") > 0.28
   and share(many("lost"), lambda b: b["topic"] == "personal") > 0.15 and not any(b["topic"] == "magic" for b in many("home")),
   "от места зависит, о чём книги: у мага — магия, в храме — вера, в руинах — чьи-то записи")
ok(share(many("library"), lambda b: b["good"]) > 0.6 > 0.3 > share(many("lost"), lambda b: b["good"])
   and share(many("mage"), lambda b: b["quality"] == "rare") > share(many("home"), lambda b: b["quality"] == "rare") == 0,
   "в библиотеке книги целее, чем в руинах; редкие — у мага, а на домашней полке их нет")
allb = many("any")
ok(all(b["topic"] == "war" for b in GB.shelf("home", "war", 6, 5, {})) and all(b["price"] >= 1 and b["price_text"].endswith(" зм") for b in allb)
   and all(bool(b["perk"]) == (b["quality"] in ("good", "rare") and b["topic"] not in ("novel", "personal")) for b in allb),
   "выбранная тема — у всех книг; цена есть всегда; польза — только у толковых и редких книг с темой для навыка")
ok(any(b["feature"] for b in allb) and all(not b["feature"] or b["feature"].lower() not in b["notes"].lower() for b in allb)
   and all(b["title"].split()[0][0].isupper() and "  " not in b["notes"] and b["notes"].startswith(b["topic_name"]) for b in allb)
   and 0.25 < share(allb, lambda b: bool(b["feature"])) < 0.55, "особенность есть примерно у двух книг из пяти и в описание для игроков не попадает")
s2 = GB.shelf("library", "any", 10, 31, {3: 1})
ok(s2[2]["title"] != s1[2]["title"] and [b for b in s2 if b["i"] != 3] == [b for b in s1 if b["i"] != 3] and len({b["title"] for b in s2}) == 10,
   "«заменить» меняет одну книгу, остальные остаются")
ok("зм" not in GB.shelf_text("library", s1) and GB.shelf_text("library", s1).startswith("**Большая библиотека**") and GB.shelf_text("any", s1).startswith("**Книги**")
   and all(f"«{b['title']}»" in GB.shelf_text("library", s1) for b in s1), "в списке полки — названия и авторы, без цен")

# ---------- без базы: названия мест ----------
kinds = [k for k, *_ in GP.KINDS]
ok(len(GP.TONGUES) == 13 and len(GP.WORDY) == 3 and len(GP.STYLES) == 16 and len(kinds) == 11 and set(GP.NOUNS) == set(kinds),
   "тринадцать «языков», три набора говорящих названий, одиннадцать видов мест")
ok(all(len(set(t["roots"])) == 20 and all(len(t[k]) >= 2 and all(p_.count("{}") == 1 for p_ in t[k]) for k in kinds if k != "ruins") for t in GP.TONGUES.values())
   and all(not any(p_.startswith("~") for k in kinds if k != "ruins" for p_ in t[k]) or t.get("short") for t in GP.TONGUES.values()),
   "у каждого «языка» двадцать корней и свои окончания для каждого вида места")
ok(all(cat.split(" / ")[0] == "География" and cat.split(" / ")[1] in dict(A.WIKI_SECTIONS)["География"] and mark in A.MAP_KINDS for _, _, cat, mark in GP.KINDS),
   "раздел вики и значок карты у каждого вида места существуют")
ok([GP.agree(*w) for w in (("Тихий", "k", "f"), ("Сухой", "k", "p"), ("Дальний", "s", "n"), ("Волчий", "p", "f"), ("Белый", "h", "p"), ("Кривой", "h", "m"))]
   == ["Тихая", "Сухие", "Дальнее", "Волчья", "Белые", "Кривой"], "прилагательное согласуется со словом")
ok(all(a_[-2:] in ("ый", "ий", "ой") and t_ in GP.ENDS for w in GP.WORDY.values() for a_, t_ in w["adj"]) and all(a_.endswith(("ый", "ой")) for a_ in GP.RUIN_ADJ)
   and all(g in "mfnp" for v in GP.NOUNS.values() for _, g in v), "у прилагательных известен тип склонения, у слов — род")
ok([GP.gender_of(*w) for w in (("Берёзово", True), ("Светицы", True), ("Белоград", True), ("Застава", True), ("Кавасима", False), ("Борго-Верде", False), ("Минамимати", False))]
   == ["n", "p", "m", "f", "f", "m", "m"], "род названия для «Старого…»: славянское склоняется, чужеземное — нет")
v1 = GP.variants("settle", "nordic", 12)
ok(v1 == GP.variants("settle", "nordic", 12) and len(v1) == 10 and len({r["text"] for r in v1}) == 10 and not RT.check_rows(v1, 10)
   and all(r["style"] == "Северные" and r["text"].endswith(("хейм", "вик", "бю", "стад", "торп", "гард")) for r in v1),
   "десять разных названий, таблица к10 без дыр; северное селение кончается на «-хейм», «-вик», «-гард»…")
ok(all(r["text"].endswith(("фьорд", "сунд", "хав", "вог")) for r in GP.variants("sea", "nordic", 12))
   and all(r["text"].endswith(("фьелль", "берг", "тинд", "хорн", "нут")) for r in GP.variants("mount", "nordic", 12))
   and all(r["text"].startswith(("Монте-", "Пиццо-", "Чима-", "Пассо-", "Сассо-", "Пунта-")) for r in GP.variants("mount", "italian", 12)),
   "у залива и горы — свои окончания и слова")
everything = [(st, k, r["text"]) for st, _ in GP.STYLES for k in kinds for s in range(1, 13) for r in GP.variants(k, st, s)]
ok(all(t and t[0].isupper() and "{" not in t and "~" not in t and "  " not in t and len(t) <= 40 for _, _, t in everything)
   and all(len(GP.variants(k, st, 5)) == 10 for st, _ in GP.STYLES for k in kinds), "любой стиль и вид места дают десять готовых названий")
ok(not [t for st, k, t in everything if st in GP.TONGUES and k != "ruins" and any(t.lower().count(r_.lower()) > 1 for r_ in GP.TONGUES[st]["roots"] if len(r_) > 3)]
   and not [t for st, _, t in everything if st in GP.WORDY and t.split()[0][:4].lower() == t.split()[1][:4].lower()],
   "корень не повторяет окончание («Штайнштайн»), прилагательное — слово («Змеиная Змейка»)")
ruins = [t for st, k, t in everything if k == "ruins" and st in GP.TONGUES]
ok(all(t.split()[0][:-2] in [a_[:-2] for a_ in GP.RUIN_ADJ] for t in ruins) and any(t.split()[0].endswith("ые") for t in ruins if t.endswith(("цы", "чи")))
   and not [t for t in ruins if t.split()[0].endswith(("ые", "ое")) and not t.endswith(("цы", "чи", "ово", "ополье"))],
   "руины «языков» — «Старый…», «Забытая…» с согласованием: множественное и средний род — только у славянских")
mix = GP.variants("forest", "any", 3)
ok(len({r["style_id"] for r in mix}) >= 4 and len({r["style_id"] for r in GP.variants("forest", "grim", 3)}) == 1, "«любой стиль» — названия вперемешку")

# ---------- с базой ----------
gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
logs = lambda: q("SELECT text, gm_only FROM log_entries WHERE campaign_id = ? ORDER BY id", (cid,))  # noqa: E731
index = gm.get(f"/campaign/{cid}/generators").get_data(as_text=True)

# ---------- погода ----------
wx = f"/campaign/{cid}/generators/weather"
was = len(logs())
ok(pl.get(wx).status_code == 403 and pl.post(wx + "/tell", data={"csrf_token": pl.t, "text": "Дождь", "to": "all"}).status_code == 403
   and pl.post(wx + "/field", data={"csrf_token": pl.t, "field": "1", "w_kind": "rain"}).status_code == 403 and len(logs()) == was,
   "игрок погоду не открывает, не объявляет и на поле не ставит")
ok(">Погода<" in index and f'href="{wx}"' in index, "плитка «Погода»")
page = gm.get(wx).get_data(as_text=True)
ok('class="card gn-res"' in page and "бросил сайт" in page and "· ваш бросок" not in page and "Объявить игрокам" in page and "Поставить на поле" not in page
   and "На 1" not in page and len(logs()) == was, "без бросков погоду собрал сайт; полей нет — нет и кнопки поля; ничего не записано")
url = wx + "?seed=5&climate=temperate&season=autumn&sky=20&wind=1&temp=10"
page = gm.get(url).get_data(as_text=True)
ok("<h2>Гроза с ливнем</h2>" in page and page.count("· ваш бросок") == 3 and "Ливень: всё слегка заслонено" in page and "Сильный ветер: помеха" in page
   and page.count('class="on"') == 3, "броски Мастера: гроза, две подсказки правил, строки таблиц подсвечены")
ok("от 1 до 20" in gm.get(wx + "?sky=25").get_data(as_text=True) and 'class="card gn-res"' not in gm.get(wx + "?sky=25").get_data(as_text=True), "бросок мимо к20 — подсказка, погоды нет")
other = H.unescape(re.search(r'<a href="([^"]*x_sky=1[^"]*)">другое</a>', page).group(1))
ok("sky=20" not in other and "wind=1" in other and "temp=10" in other and "бросил сайт" in gm.get(other).get_data(as_text=True), "«другое» у неба убирает бросок Мастера, остальные остаются")
week = gm.get(url + "&days=7").get_data(as_text=True)
ok("<h2>На 7 дней</h2>" in week and week.count(">выбрать</a>") == 6 and "<b>выбран</b>" in week and "<h2>День 1: Гроза с ливнем</h2>" in week, "неделя: семь строк, выбран первый день")
day3 = gm.get(url + "&days=7&day=3").get_data(as_text=True)
ok("<h2>День 3: " in day3 and ">другое</a>" not in day3, "выбран третий день: его бросал сайт, «другое» — только у первого")
f = sent(page, "gn-weather-tell")
ok(dict(f)["text"].startswith("Гроза с ливнем, сильный ветер") and dict(f)["seed"] == "5", "в форме — текст погоды и условия")
r = post_form(gm, wx + "/tell", f, to="gm")
ok(r.status_code == 302 and "sky=20" in r.headers["Location"] and logs()[-1] == {"text": "🌦 Погода: гроза с ливнем, сильный ветер, холодно: днём около +8°, ночью около +1°.", "gm_only": 1},
   "«Только в мой журнал» — строка лога, которую видит только Мастер")
post_form(gm, wx + "/tell", f, to="all", text="Льёт как из ведра")
ok(logs()[-1] == {"text": "🌦 Погода: льёт как из ведра", "gm_only": 0}, "«Объявить игрокам» — строка лога для всех, текст — как поправил Мастер")
n = len(logs())
post_form(gm, wx + "/tell", f, to="all", text="   ")
ok(len(logs()) == n, "пустую погоду в лог не пишем")
mid = new_field(gm, cid, "Перевал", w=1400, h=980, name="Перевал 20x14.png", publish=True)
page = gm.get(url).get_data(as_text=True)
ok("Поставить на поле" in page and "На поле будет «ливень, сильный ветер»" in page and ">Перевал<" in page, "есть поле — есть «Поставить на поле»")
f = sent(page, "gn-weather-field")
r = post_form(gm, wx + "/field", f)
w = state(gm, mid).get_json()["field"].get("weather")
ok(r.status_code == 302 and w["k"] == "storm" and w["p"] == 3 and w["wind"] is True and state(pl, mid).get_json()["field"]["weather"]["k"] == "storm",
   "погода встала на поле: ливень с сильным ветром — видят и игроки")
ok(q("SELECT COUNT(*) AS n FROM vtt_ops WHERE map_id = ? AND label LIKE 'Погода: ливень%'", (mid,))[0]["n"] == 1, "смена погоды — операция поля")
post_form(gm, wx + "/field", f)
ok(q("SELECT COUNT(*) AS n FROM vtt_ops WHERE map_id = ? AND label LIKE 'Погода:%'", (mid,))[0]["n"] == 1, "та же погода второй раз не пишется")
clear = sent(gm.get(wx + "?seed=5&climate=temperate&season=summer&sky=1&wind=1&temp=10").get_data(as_text=True), "gn-weather-field")
post_form(gm, wx + "/field", clear)
ok(state(gm, mid).get_json()["field"].get("weather") is None, "ясный день снимает погоду с поля")
other_cid = x("INSERT INTO campaigns (number, name, status, created_at) VALUES (7, 'Соль', 'finished', ?)", (A.now(),))
ok(post_form(gm, f"/campaign/{other_cid}/generators/weather/field", f).status_code == 302 and state(gm, mid).get_json()["field"].get("weather") is None,
   "поле чужой кампании погодой не меняется")

# ---------- случайный НПС ----------
nu = f"/campaign/{cid}/generators/npc"
npcs = lambda: q("SELECT * FROM npcs WHERE campaign_id = ? ORDER BY id", (cid,))  # noqa: E731
was_n = len(npcs())
ok(pl.get(nu).status_code == 403 and pl.post(nu + "/save", data={"csrf_token": pl.t, "t_name": "Шпион"}).status_code == 403 and len(npcs()) == was_n,
   "игрок НПС не собирает и не создаёт")
ok(">Случайный НПС<" in index and f'href="{nu}"' in index, "плитка «Случайный НПС»")
page = gm.get(nu).get_data(as_text=True)
ok('class="card gn-res"' in page and "бросил сайт" in page and "· ваш бросок" not in page and "Создать НПС" in page and len(npcs()) == was_n
   and "<details class=\"gn-fold\">" in page, "без бросков НПС собрал сайт; поля бросков свёрнуты; ничего не записано")
url = nu + "?seed=77&race=dwarf&sex=f&layer=craft&occ=4&age=20&trait1=1&trait2=2&secret=100&mood=1"
page = gm.get(url).get_data(as_text=True)
f = dict(sent(page, "gn-npc"))
ok(f["t_occ"] == "ткачиха" and f["npc_race"] == "dwarf" and f["npc_sex"] == "f" and f["npc_mood"] == "Враждебно" and f["t_secret"].startswith("никакой тайны нет")
   and f["t_name"] == d["name"] and page.count("· ваш бросок") == 6 and "<details class=\"gn-fold\" open>" in page and 'type="text" name="race"' not in page,
   "броски Мастера: занятие, возраст, черты, тайна и отношение — как вписаны; выбранную расу не бросают")
ok(page.count('class="on"') == len(GN.defs_for("dwarf", "craft")) and ">ткачиха<" in page,
   "выпавшие строки подсвечены (обе черты — в одной таблице характера); занятия — в женском роде")
ok("от 1 до 20" in gm.get(nu + "?occ=25").get_data(as_text=True) and "от 1 до 100" in gm.get(nu + "?secret=101").get_data(as_text=True)
   and 'class="card gn-res"' not in gm.get(nu + "?occ=25").get_data(as_text=True), "бросок мимо кости — подсказка, НПС не собран")
other = H.unescape(re.search(r'<a href="([^"]*x_secret=1[^"]*)">другое</a>', page).group(1))
p2 = dict(sent(gm.get(other).get_data(as_text=True), "gn-npc"))
ok("secret=100" not in other and p2["t_secret"] != f["t_secret"] and p2["t_occ"] == f["t_occ"] and p2["t_name"] == f["t_name"] and p2["t_want"] == f["t_want"],
   "«другое» у тайны меняет только тайну")
other = H.unescape(re.search(r'<a href="([^"]*x_name=1[^"]*)">другое</a>', page).group(1))
p3 = dict(sent(gm.get(other).get_data(as_text=True), "gn-npc"))
ok(p3["t_name"] != f["t_name"] and p3["t_secret"] == f["t_secret"] and p3["t_build"] == f["t_build"], "«другое» у имени меняет только имя")
r = post_form(gm, nu + "/save", sent(page, "gn-npc"), t_location="Рынок у ворот", t_wear="")
row = npcs()[-1]
data = json.loads(row["data"])
ok(r.status_code == 302 and f"made={row['id']}" in r.headers["Location"] and "occ=4" in r.headers["Location"] and len(npcs()) == was_n + 1
   and row["name"] == d["name"] and row["listed"] == 0 and row["revealed"] == "[]", "НПС создан спрятанным; страница возвращается с теми же бросками")
ok(data["race"] == "Дварф" and data["gender"] == "женский" and data["occupation"] == "ткачиха" and data["attitude"] == "Враждебно" and data["location"] == "Рынок у ворот"
   and data["age"] == d["age"] and data["appearance"] == GN.sentence([d["build"], d["mark"]]) and d["wear"] not in data["appearance"]
   and data["personality"] == GN.sentence([d[k] for k in GN.SOUL]), "раса, пол, занятие, возраст, внешность и характер — в карточке; стёртая строка не попала")
ok(data["gm_notes"].splitlines() == [f"{GN.NOTE_LABEL[k]}: {d[k]}" for k in GN.NOTES], "чего хочет, кто дорог, тайна и польза — в заметках Мастера")
made = gm.get(r.headers["Location"]).get_data(as_text=True)
ok("создан и спрятан от игроков" in made and f"/npc/{row['id']}" in made, "после создания — ссылка на НПС")
ok(pl.get(f"/npc/{row['id']}").status_code == 404 and d["name"] not in pl.get(f"/npcs?campaign={cid}").get_data(as_text=True), "игрок созданного НПС не видит")
view = gm.get(f"/npc/{row['id']}").get_data(as_text=True)
ok("ткачиха" in view and "Подозрительна" in view, "Мастер видит карточку НПС с занятием и характером")
post_form(gm, nu + "/save", sent(page, "gn-npc"), t_name="  ")
ok(len(npcs()) == was_n + 1, "без имени НПС не создаётся")

# ---------- находка в пути ----------
fu = f"/campaign/{cid}/generators/find"
hands = lambda: q("SELECT title, body FROM handouts WHERE campaign_id = ? ORDER BY id", (cid,))  # noqa: E731
was, was_h = len(logs()), len(hands())
ok(pl.get(fu).status_code == 403 and pl.post(fu + "/save", data={"csrf_token": pl.t, "t_title": "Яма", "t_text": "Яма.", "do": "all"}).status_code == 403
   and len(logs()) == was, "игрок находку не открывает и не записывает")
ok(">Находка в пути<" in index and f'href="{fu}"' in index, "плитка «Находка в пути»")
page = gm.get(fu).get_data(as_text=True)
ok('class="card gn-res"' in page and "бросил сайт" in page and "· ваш бросок" not in page and "Показать игрокам" in page and 'value="map"' not in page
   and "отметьте на ней, где сейчас отряд" in page and ">Местность<" in page and len(logs()) == was,
   "без бросков находку собрал сайт; на карте отряда нет — нет и кнопки «На карту»; ничего не записано")
url = fu + "?seed=77&terrain=swamp&what=100&detail=1&hook=13"
page = gm.get(url).get_data(as_text=True)
ok("<h2>Туман с голосами</h2>" in page and "Явление · болото" in page and page.count("· ваш бросок") == 3 and page.count('class="on"') == 3
   and "для вида «явление»" in page and ">Местность<" not in page, "броски Мастера: находка, подробность по её виду, зацепка; строки таблиц подсвечены")
bad = gm.get(fu + "?what=101").get_data(as_text=True)
ok("от 1 до 100" in bad and 'class="card gn-res"' not in bad, "бросок мимо к100 — подсказка, находки нет")
other = H.unescape(re.search(r'<a href="([^"]*x_what=1[^"]*)">другое</a>', page).group(1))
p2 = gm.get(other).get_data(as_text=True)
ok("what=100" not in other and "detail=1" in other and "hook=13" in other and "<h2>Туман с голосами</h2>" not in p2 and p2.count("· ваш бросок") == 2,
   "«другое» у находки убирает бросок Мастера, остальные остаются")
f = sent(page, "gn-find")
ok(dict(f)["t_title"] == "Туман с голосами" and dict(f)["t_notes"] == "Длится несколько мгновений и обрывается. Пустяк: никакой тайны, просто дорога.",
   "в форме — название, текст для игроков и заметки Мастера")
r = post_form(gm, fu + "/save", f, do="gm")
ok(r.status_code == 302 and "what=100" in r.headers["Location"] and logs()[-1] == {"text": "🧭 Находка в пути: Туман с голосами. Туман встаёт стеной; в нём кто-то зовёт по имени "
   "одного из отряда. — Длится несколько мгновений и обрывается. Пустяк: никакой тайны, просто дорога.", "gm_only": 1},
   "«Только в мой журнал» — строка с заметками, которую видит только Мастер")
post_form(gm, fu + "/save", f, do="all", t_text="Туман встаёт стеной.")
ok(logs()[-1] == {"text": "🧭 В пути: Туман с голосами. Туман встаёт стеной.", "gm_only": 0}, "«Показать игрокам» — строка для всех: текст как поправил Мастер, заметок нет")
n = len(logs())
post_form(gm, fu + "/save", f, do="all", t_text="  ")
post_form(gm, fu + "/save", f, do="nowhere")
ok(len(logs()) == n and len(hands()) == was_h, "пустую находку и находку «никуда» не записываем")
post_form(gm, fu + "/save", f, do="handout")
ok(len(hands()) == was_h + 1 and hands()[-1] == {"title": "Туман с голосами", "body": "Туман встаёт стеной; в нём кто-то зовёт по имени одного из отряда."} and len(logs()) == n,
   "«В материалы» — текстовый материал без заметок Мастера")
wm = x("INSERT INTO campaign_maps (campaign_id, title, file, w, h, created_at) VALUES (?, 'Северный край', 'x.png', 100, 100, ?)", (cid, A.now()))
places = lambda: q("SELECT title, kind, note, hidden, x, y FROM map_places WHERE map_id = ?", (wm,))  # noqa: E731
post_form(gm, fu + "/save", f, do="map", map=str(wm))
ok(not places() and 'value="map"' not in gm.get(url).get_data(as_text=True), "на карте не отмечено, где отряд, — метку не ставим")
x("INSERT INTO map_path (map_id, x, y, created_at) VALUES (?, 0.4, 0.6, ?)", (wm, A.now()))
x("INSERT INTO map_path (map_id, x, y, created_at) VALUES (?, 0.5, 0.7, ?)", (wm, A.now()))
page = gm.get(url).get_data(as_text=True)
ok('value="map"' in page and ">Северный край<" in page, "отряд отмечен на карте — появляется «На карту»")
post_form(gm, fu + "/save", sent(page, "gn-find"), do="map")
pt = places()[-1]
ok(len(places()) == 1 and pt["title"] == "Туман с голосами" and pt["kind"] == "poi" and pt["hidden"] == 1 and abs(pt["x"] - 0.512) < 1e-9 and pt["y"] == 0.7
   and pt["note"].endswith("— Длится несколько мгновений и обрывается. Пустяк: никакой тайны, просто дорога."),
   "«На карту» — спрятанная метка рядом с последней точкой пути, с заметками Мастера")
other_map = x("INSERT INTO campaign_maps (campaign_id, title, file, w, h, created_at) VALUES (?, 'Чужая', 'x.png', 100, 100, ?)", (other_cid, A.now()))
x("INSERT INTO map_path (map_id, x, y, created_at) VALUES (?, 0.1, 0.1, ?)", (other_map, A.now()))
post_form(gm, fu + "/save", sent(page, "gn-find"), do="map", map=str(other_map))
ok(not q("SELECT id FROM map_places WHERE map_id = ?", (other_map,)) and len(places()) == 1, "на карту чужой кампании метка не ставится")

# ---------- книги ----------
bu = f"/campaign/{cid}/generators/book"
loot = lambda: q("SELECT name, kind, qty, weight, data FROM loot WHERE campaign_id = ? ORDER BY id", (cid,))  # noqa: E731
was_h, was_l = len(hands()), len(loot())
ok(pl.get(bu).status_code == 403 and pl.post(bu + "/save", data={"csrf_token": pl.t, "do": "shelf"}).status_code == 403 and len(hands()) == was_h,
   "игрок книги не открывает и в материалы не сохраняет")
ok(">Книги<" in index and f'href="{bu}"' in index, "плитка «Книги»")
page = gm.get(bu + "?seed=31&place=library").get_data(as_text=True)
ok(page.count(">выбрать</a>") == 6 and page.count(">заменить</a>") == 6 and 'aria-label="Выбранная книга"' not in page and "Большая библиотека: 6 книг" in page
   and all(f"«{b['title']}»" in page for b in s1[:6]) and len(hands()) == was_h, "по умолчанию шесть книг, ни одна не выбрана; ничего не записано")
page = gm.get(bu + "?seed=31&place=library&n=10&pick=3").get_data(as_text=True)
b3 = s1[2]
f = dict(sent(page, "gn-book"))
ok(f"<h2>«{b3['title']}»</h2>" in page and "<b>выбрана</b>" in page and page.count('class="on"') == 1 and f["r0_name"] == f"Книга «{b3['title']}»"
   and f["r0_notes"] == b3["notes"] and f["r0_kind"] == "gear" and f["pick"] == "3" and f["seed"] == "31", "бросок Мастера выбирает книгу: карточка и форма добычи")
ok(gm.get(bu + "?seed=31&place=library&n=10&pick=0").get_data(as_text=True).count(f"<h2>«{s1[9]['title']}»</h2>") == 1, "«0» на к10 — десятая книга")
bad = gm.get(bu + "?seed=31&place=library&n=6&pick=7").get_data(as_text=True)
ok("от 1 до 6" in bad and 'aria-label="Выбранная книга"' not in bad and bad.count(">выбрать</a>") == 6, "бросок мимо кости — подсказка, книга не выбрана")
one = gm.get(bu + "?seed=31&place=library&n=1").get_data(as_text=True)
ok(f"<h2>«{s1[0]['title']}»</h2>" in one and "Большая библиотека: одна книга" in one and 'name="pick" value=""' not in one, "одна книга — выбрана сразу, бросок не нужен")
swap = H.unescape(re.findall(r'<a href="([^"]*)">заменить</a>', page)[2])
p2 = gm.get(swap).get_data(as_text=True)
ok("x_b3=1" in swap and "pick=3" in swap and f"«{b3['title']}»" not in p2 and f"<h2>«{s2[2]['title']}»</h2>" in p2 and all(f"«{b['title']}»" in p2 for b in s1 if b["i"] != 3),
   "«заменить» меняет одну книгу и сразу показывает новую")
r = post_form(gm, f"/campaign/{cid}/loot", sent(page, "gn-book"))
row = loot()[-1]
ok(r.status_code == 302 and len(loot()) == was_l + 1 and row["name"] == f"Книга «{b3['title']}»" and row["kind"] == "gear" and row["qty"] == 1
   and row["weight"] == b3["weight"] and json.loads(row["data"])["notes"] == b3["notes"], "«В добычу отряда» — книга в общем сундуке с описанием")
r = post_form(gm, bu + "/save", sent(page, "gn-book"), do="book", r0_notes="Толстая книга о призыве.")
ok(r.status_code == 302 and "pick=3" in r.headers["Location"] and hands()[-1] == {"title": f"Книга «{b3['title']}»", "body": "Толстая книга о призыве."}
   and len(hands()) == was_h + 1 and len(loot()) == was_l + 1, "«В материалы» — материал об одной книге, текст как поправил Мастер")
post_form(gm, bu + "/save", sent(page, "gn-book"), do="book", r0_name=" ")
ok(len(hands()) == was_h + 1, "книгу без названия в материалы не сохраняем")
r = post_form(gm, bu + "/save", sent(page, "gn-shelf-save"), do="shelf")
ok(len(hands()) == was_h + 2 and hands()[-1] == {"title": "Книги: большая библиотека", "body": GB.shelf_text("library", s1)} and "pick=3" in r.headers["Location"],
   "«Весь список в материалы» — названия и авторы всей полки")
# ---------- названия мест ----------
pu = f"/campaign/{cid}/generators/place"
arts = lambda: q("SELECT title, category, content, is_secret FROM articles ORDER BY id")  # noqa: E731
was_a, was_p = len(arts()), len(places())
ok(pl.get(pu).status_code == 403 and pl.post(pu + "/save", data={"csrf_token": pl.t, "name": "Гнилой Брод", "do": "wiki"}).status_code == 403 and len(arts()) == was_a,
   "игрок названия не открывает и статью не создаёт")
ok(">Название места<" in index and f'href="{pu}"' in index, "плитка «Название места»")
page = gm.get(pu + "?seed=12&kind=settle&style=nordic").get_data(as_text=True)
ok(page.count(">выбрать</a>") == 10 and 'aria-label="Выбранное название"' not in page and all(r["text"] in page for r in v1) and len(arts()) == was_a,
   "десять названий, ни одно не выбрано; ничего не записано")
page = gm.get(pu + "?seed=12&kind=settle&style=nordic&pick=3").get_data(as_text=True)
f = dict(sent(page, "gn-place"))
ok(f"<h2>{v1[2]['text']}</h2>" in page and "<b>выбрано</b>" in page and f["name"] == v1[2]["text"] and f["pick"] == "3" and f["kind"] == "settle"
   and "Город или деревня · северные названия" in page and "География / Поселения" in page and 'value="map"' in page, "бросок Мастера выбирает название")
ok(f"<h2>{v1[9]['text']}</h2>" in gm.get(pu + "?seed=12&kind=settle&style=nordic&pick=0").get_data(as_text=True), "«0» на к10 — десятое название")
bad = gm.get(pu + "?seed=12&kind=settle&style=nordic&pick=11").get_data(as_text=True)
ok("от 1 до 10" in bad and 'aria-label="Выбранное название"' not in bad, "бросок мимо к10 — подсказка, название не выбрано")
ok("Руины или подземелье" in gm.get(pu + "?kind=ruins&style=grim&pick=1").get_data(as_text=True) and gm.get(pu + "?kind=nowhere&style=klingon").status_code == 200,
   "незнакомый вид места или стиль страницу не роняют")
r = post_form(gm, pu + "/save", sent(page, "gn-place"), do="wiki", name="Хельмвик у моря")
ok(r.status_code == 302 and "/wiki/" in r.headers["Location"] or "/article" in r.headers["Location"], "после «Статья в вики» — сразу в статью")
ok(len(arts()) == was_a + 1 and arts()[-1] == {"title": "Хельмвик у моря", "category": "География / Поселения", "content": "*Город или деревня.*\n\n", "is_secret": 1},
   "статья — секретная заготовка в разделе поселений, название как поправил Мастер")
post_form(gm, pu + "/save", sent(page, "gn-place"), do="wiki", name="Хельмвик у моря")
ok(len(arts()) == was_a + 2 and arts()[-1]["title"] != "Хельмвик у моря" and arts()[-1]["title"].startswith("Хельмвик у моря"), "занятое название статьи получает добавку, а не затирает прежнюю")
n = len(arts())
post_form(gm, pu + "/save", sent(page, "gn-place"), do="wiki", name="  ")
post_form(gm, pu + "/save", sent(page, "gn-place"), do="nowhere")
ok(len(arts()) == n and len(places()) == was_p, "пустое название и название «никуда» не сохраняем")
castle = gm.get(pu + "?seed=12&kind=castle&style=german&pick=2").get_data(as_text=True)
r = post_form(gm, pu + "/save", sent(castle, "gn-place"), do="map")
pt = places()[-1]
ok(len(places()) == was_p + 1 and pt["title"] == dict(sent(castle, "gn-place"))["name"] and pt["kind"] == "castle" and pt["hidden"] == 1 and pt["note"] == "Замок или крепость"
   and abs(pt["x"] - 0.512) < 1e-9 and "pick=2" in r.headers["Location"], "«На карту» — спрятанная метка-крепость рядом с отрядом")
post_form(gm, pu + "/save", sent(castle, "gn-place"), do="map", map=str(other_map))
ok(not q("SELECT id FROM map_places WHERE map_id = ?", (other_map,)) and len(places()) == was_p + 1, "название на карту чужой кампании не ставится")

print("ALL OK")
