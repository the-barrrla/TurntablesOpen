"""Сундук с несколькими предметами — раскрытие по картам (turntables/loot_cards.py, static/fx-moments.js: сцена loot-cards):
когда идёт сцена с картами, а когда прежняя «Новая добыча!», откуда берётся редкость, кто может открывать карты."""
import json
import os

from common import *
import seed
from turntables import loot_cards as LC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
read = lambda p: open(os.path.join(ROOT, p), encoding="utf-8").read()
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
stranger = client("chuzhoy")
cid = seed.cid
url = f"/campaign/{cid}/loot"
gm.post("/admin", data={"csrf_token": gm.t, "action": "create", "username": "tvuser", "password": "secret12", "role": "spectator"})
tv = A.app.test_client()
tv.post("/login", data={"csrf_token": tok(tv.get("/login").get_data(as_text=True)), "username": "tvuser", "password": "secret12"})
hero = lambda user: q("SELECT c.id, c.name FROM characters c JOIN users u ON u.id = c.owner_id WHERE c.campaign_id = ? AND u.username = ? AND c.status = 'alive'", (cid, user))[0]
mine, other = hero("pl"), hero("pl2")


def fx(c, kind):
    return [e["data"] for e in c.get("/live").get_json()["fx"] if e["kind"] == kind]


def tv_fx(kind):
    return [e["data"] for e in tv.get("/tv/state").get_json()["fx"] if e["kind"] == kind]


def count(kind):
    return q("SELECT COUNT(*) n FROM fx_events WHERE campaign_id = ? AND kind = ?", (cid, kind))[0]["n"]


def add(**form):
    return gm.post(url, data=dict(csrf_token=gm.t, action="add", **form))


def chest(c, fid=None, **form):
    """GET без полей, POST с полями (card / all)."""
    if not form:
        return c.get(f"/fx/chest?chest={fid}")
    return c.post("/fx/chest", data=dict(csrf_token=c.t, chest=fid, **form))


# ---------- редкость и подпись карты ----------
R = LC.rank_of
ok([R("gear", {}), R("gear", {"magic": True}), R("magic", {}), R("weapon", {"rarity": "legendary"}), R("gear", {"rarity": "rare", "magic": True})] == [0, 1, 1, 4, 2],
   "редкость: обычный предмет, магический — необычный, выбранная Мастером — как выбрана")
ok([R("consumable", {"srd": s}) for s in ("potion-healing", "potion-greater-healing", "potion-superior-healing", "potion-supreme-healing")] == [0, 1, 2, 3],
   "зелья лечения из справочника идут со своей редкостью")
ok(R("magic", {"unid": True, "magic": True}) == 0 and R("magic", {"unid": True, "rarity": "veryrare"}) == 3,
   "неопознанный предмет без выбранной редкости — обычный: карта не выдаёт, что он магический")
ok(LC.clean_rarity("rare") == "rare" and LC.clean_rarity("epic") == "" and LC.clean_rarity(None) == "", "чужое слово вместо редкости не принимается")
S = LC.sub_of
ok(S("weapon", {"damage": "1к8", "dtype": "рубящий", "magic_bonus": 1}) == "1к8 рубящий (+1)" and S("armor", {"ac": 14}) == "КД 14" and S("shield", {"ac": 2}) == "+2 к КД",
   "подпись карты: урон оружия, КД доспеха и щита")
ok(S("gear", {"notes": "светится  в\nтемноте"}) == "светится в темноте" and S("treasure", {}) == "Ценности" and S("consumable", {"effect": "2к4+2 лечения", "notes": "x"}) == "2к4+2 лечения",
   "подпись карты: действие, описание или вид предмета")
ok(S("weapon", {"unid": True, "damage": "1к8", "notes": "тайна"}) == "Свойства неизвестны" and len(S("gear", {"notes": "о" * 300})) <= 80, "неопознанное — без свойств; длинное описание обрезается")
rows = [(f"Вещь {i}", "gear", 1, 0, {"rarity": r} if r else {}) for i, r in enumerate(["rare", "", "legendary", "", "uncommon", "", "", "", "", "veryrare", ""])]
got, more = LC.cards(rows)
ok([c["r"] for c in got] == [0, 0, 0, 0, 1, 2, 3, 4] and more == 3 and got[-1]["n"] == "Вещь 2", "карты идут от обычных к редким, лучшая последней; карт не больше восьми, остальное — «и ещё N»")

# ---------- один предмет — сундук с одной картой; только деньги — тоже одна карта: кошель ----------
add(row=["1"], r1_name="Рубин", r1_kind="treasure")
ok(fx(pl, "loot")[-1] == {"sub": "«Рубин»", "item": {"n": "Рубин", "q": 1, "k": "treasure", "r": 0, "s": "Ценности"}, "coins": ""} and not count("loot-cards"),
   "один предмет — «Новая добыча!» с картой предмета")
add(row=["1"], r1_name="", c_gp="5")
ok(count("loot") == 2 and not count("loot-cards") and fx(pl, "loot")[-1] == {"sub": "+5 зм", "item": {"n": "Кошель с монетами", "q": 1, "k": "coins", "r": 0, "s": "5 зм"}, "coins": ""},
   "только деньги — карта «Кошель с монетами»")
ok(LC.coin_card({"gp": 90, "sp": 99, "cp": 5})["n"] == "Кошель с монетами" and LC.coin_card({"gp": 90, "sp": 100}) == {"n": "Куча монет", "q": 1, "k": "coins", "r": 1, "s": "90 зм, 100 см"}
   and LC.coin_card({"gp": 0, "sp": -3, "xx": 9}) is None and LC.coin_card(None) is None, "от 100 зм в пересчёте — «Куча монет»; без прибавки карты нет")
ok([(LC.coin_card({"gp": v})["r"], LC.coin_card({"gp": v})["n"]) for v in (99, 100, 499, 500, 4999, 5000, 49999, 50000)]
   == [(0, "Кошель с монетами"), (1, "Куча монет"), (1, "Куча монет"), (2, "Груда золота"), (2, "Груда золота"), (3, "Гора золота"), (3, "Гора золота"), (4, "Королевская казна")]
   and LC.coin_card({"pp": 5000})["r"] == 4, "чем больше монет, тем реже карта: от обычного кошеля до легендарной казны")
ok(LC.one([], {"gp": 3}) == {"item": LC.coin_card({"gp": 3}), "coins": ""} and LC.one([], {}) == {} and LC.one([], "+3 зм") == {}
   and LC.one([("Рубин", "treasure", 1, 0, {})], {"gp": 3, "sp": 2})["coins"] == "+3 зм, +2 см", "одна карта: кошель без предметов; у одного предмета деньги — строкой рядом")
add(name="Зелье лечения", qty="2")
ok(count("loot") == 3 and not count("loot-cards") and fx(pl, "loot")[-1]["item"]["q"] == 2, "старая форма с одним предметом — тоже карта, на ней количество")
add(row=["1"], r1_name="Меч Погибели", r1_kind="weapon", r1_unid="1", r1_unid_name="Странный меч", r1_notes="проклят", r1_magic="1")
raw = json.dumps(fx(pl, "loot")[-1], ensure_ascii=False)
ok("Погибели" not in raw and "проклят" not in raw and "Свойства неизвестны" in raw, "неопознанный предмет: карта не выдаёт ни названия, ни свойств")
q_loot = count("loot")

# ---------- два предмета и больше — раскрытие по картам ----------
toasts = q("SELECT COUNT(*) n FROM toasts")[0]["n"]
r = add(row=["1", "2", "3", "4", "5"], c_gp="12",
        r1_name="Клинок Рассвета", r1_kind="weapon", r1_rarity="legendary", r1_notes="горит на рассвете",
        r2_name="Верёвка", r2_kind="gear", r2_qty="2", r2_rarity="мусор",
        r3_name="Меч Погибели", r3_kind="weapon", r3_unid="1", r3_unid_name="Странный меч", r3_cursed="1", r3_notes="проклят: −2 к спасброскам", r3_magic="1",
        r4_name="Кольцо тепла", r4_kind="magic",
        r5_name="Зелье большого лечения")
ok(r.status_code == 302 and count("loot") == q_loot and count("loot-cards") == 1, "пять предметов — сцена с картами вместо «Новой добычи!»")
ev = q("SELECT * FROM fx_events WHERE campaign_id = ? AND kind = 'loot-cards'", (cid,))[0]
d = fx(pl, "loot-cards")[-1]
ok(d == fx(gm, "loot-cards")[-1] == tv_fx("loot-cards")[-1] and d["id"] == ev["id"], "сцену получают игроки, Мастер и телевизор; в ней — номер сундука")
ok([(c["n"], c["r"]) for c in d["items"]] == [("Кошель с монетами", 0), ("Верёвка", 0), ("Странный меч", 0), ("Кольцо тепла", 1), ("Зелье большого лечения", 1), ("Клинок Рассвета", 4)],
   "карты — от обычных к редким, легендарная последней; монеты — первой картой среди обычных")
ok(d["items"][1]["q"] == 2 and d["items"][-1]["s"] == "горит на рассвете" and d["items"][-1]["k"] == "weapon" and d["more"] == 0 and d["coins"] == "" and d["items"][0]["s"] == "12 зм",
   "на карте — количество, вид и подпись; деньги — своей картой, а не строкой")
add(row=["1", "2"], c_pp="100", cards_by="auto", r1_name="Свеча", r2_name="Плащ ночи", r2_rarity="rare")
ok([c["n"] for c in fx(pl, "loot-cards")[-1]["items"]] == ["Свеча", "Груда золота", "Плащ ночи"], "при равной редкости монеты идут раньше предмета: последняя карта — вещь")
add(row=["1"], c_gp="3", r1_name="Свисток")
ok([c["n"] for c in fx(pl, "loot-cards")[-1]["items"]] == ["Кошель с монетами", "Свисток"] and fx(pl, "loot-cards")[-1]["id"] != d["id"], "один предмет и монеты — уже две карты, сундук с картами")
ok((d["by"], d["pc"], d["who"]) == ("gm", None, ""), "по умолчанию карты открывает Мастер")
raw = json.dumps(d, ensure_ascii=False)
ok("Погибели" not in raw and "проклят" not in raw and "cursed" not in raw and d["items"][2]["s"] == "Свойства неизвестны",
   "неопознанный и проклятый предмет: настоящего названия, свойств и проклятия в сцене нет")
saved = {x["name"]: json.loads(x["data"]) for x in q("SELECT name, data FROM loot WHERE campaign_id = ?", (cid,))}
ok(saved["Клинок Рассвета"].get("rarity") == "legendary" and "rarity" not in saved["Верёвка"] and saved["Кольцо тепла"].get("rarity") == "uncommon",
   "выбранная редкость хранится у предмета в добыче; не выбрана — берётся из раздела магических предметов, а у прочих вещей не добавляется")
ok(q("SELECT COUNT(*) n FROM toasts")[0]["n"] > toasts and q("SELECT text FROM toasts ORDER BY id DESC LIMIT 1")[0]["text"].startswith("В общей добыче новые находки"),
   "уведомление о новой добыче приходит, как и раньше")

# ---------- кто открывает карты: Мастер ----------
fid = d["id"]
ok(chest(gm, fid).get_json() == {"ok": True, "can": True, "lead": True, "open": []}, "Мастер открывает карты и ведёт раскрытие")
ok(chest(pl, fid).get_json() == {"ok": True, "can": False, "lead": False, "open": []}, "игрок смотрит")
r = chest(pl, fid, card=0)
ok(r.status_code == 403 and r.get_json() == {"ok": False, "why": "who"} and not count("loot-card"), "нажатие игрока карту не открывает")
ok(chest(stranger, fid).status_code == 404 and chest(stranger, fid, card=0).status_code == 404 and chest(gm, 999999).status_code == 404 and not count("loot-card"),
   "чужой кампании сундук не виден; несуществующего сундука нет")
ok(chest(gm, fid, card=5).get_json() == {"ok": False, "why": "last"} and not count("loot-card"), "лучшая карта не открывается, пока закрыты остальные")
ok(chest(gm, fid, card=9).status_code == 400 and chest(gm, fid, card="x").status_code == 400, "карты с таким номером нет")
j = chest(gm, fid, card=1).get_json()
ok(j["ok"] and len(j["fx"]) == 1 and j["fx"][0]["kind"] == "loot-card" and j["fx"][0]["data"] == {"chest": fid, "i": 1} and j["fx"][0]["key"].startswith("fx-"),
   "Мастер открыл карту — в ответе событие, по которому она переворачивается")
ok(fx(pl, "loot-card") == [{"chest": fid, "i": 1}] == tv_fx("loot-card") == fx(pl2, "loot-card"), "у игроков и на телевизоре карта открывается следом")
ok(chest(gm, fid, card=1).get_json() == {"ok": True, "fx": []} and count("loot-card") == 1, "повторное нажатие второй раз карту не открывает")
ok(chest(pl, fid).get_json()["open"] == [1], "кто зашёл позже, узнаёт, какие карты уже открыты")
j = chest(gm, fid, all="1").get_json()
ok([e["data"]["i"] for e in j["fx"]] == [0, 2, 3, 4, 5] and chest(pl, fid).get_json()["open"] == [0, 1, 2, 3, 4, 5], "«Раскрыть все» открывает оставшиеся по порядку, лучшая — последней")
ok(chest(gm, fid, all="1").get_json() == {"ok": True, "fx": []} and count("loot-card") == 6, "всё открыто — новых событий нет")

# ---------- кто открывает карты: игрок выбранного героя ----------
add(row=["1", "2", "3"], cards_by=f"pc:{mine['id']}", r1_name="Факел", r2_name="Мел", r3_name="Плащ тени", r3_rarity="rare")
d = fx(pl, "loot-cards")[-1]
fid = d["id"]
ok((d["by"], d["pc"], d["who"]) == ("pc", mine["id"], mine["name"]), "Мастер выбрал героя — карты открывает его игрок")
ok(chest(pl, fid).get_json()["can"] and chest(pl, fid).get_json()["lead"], "игрок этого героя ведёт раскрытие")
ok(chest(pl2, fid).get_json() == {"ok": True, "can": False, "lead": False, "open": []} and chest(pl2, fid, card=0).status_code == 403, "другой игрок смотрит")
g = chest(gm, fid).get_json()
ok(g["can"] and not g["lead"], "Мастер может открыть карту и здесь, но раскрытие ведёт игрок")
ok(chest(pl, fid, card=2).get_json() == {"ok": False, "why": "last"}, "и у игрока лучшая карта — последней")
ok(chest(pl, fid, card=0).get_json()["ok"] and chest(gm, fid, card=1).get_json()["ok"] and chest(pl, fid, card=2).get_json()["ok"]
   and chest(pl2, fid).get_json()["open"] == [0, 1, 2], "игрок и Мастер открыли карты, лучшую — когда остальные открыты")
add(row=["1", "2"], cards_by="pc:999999", r1_name="Гвоздь", r2_name="Подкова")
d = fx(pl, "loot-cards")[-1]
ok(d["by"] == "gm" and d["pc"] is None, "героя с таким номером нет — карты открывает Мастер")
ok(chest(gm, d["id"], card=1).get_json()["ok"], "обычные вещи открываются в любом порядке")

# ---------- карты раскрываются сами ----------
add(row=["1", "2"], cards_by="auto", r1_name="Свеча", r2_name="Огниво")
d = fx(pl, "loot-cards")[-1]
before = count("loot-card")
ok(d["by"] == "auto" and chest(gm, d["id"]).get_json() == {"ok": True, "can": False, "lead": False, "open": []}
   and chest(gm, d["id"], all="1").status_code == 403 and count("loot-card") == before, "«раскроются сами»: никто не нажимает, событий раскрытия нет")

# ---------- много предметов; выдача герою — без сундука ----------
many = {f"r{i}_name": f"Находка {i}" for i in range(1, 12)}
add(row=[str(i) for i in range(1, 12)], r7_rarity="uncommon", **many)
d = fx(pl, "loot-cards")[-1]
ok(len(d["items"]) == 8 and d["more"] == 3 and d["items"][-1]["n"] == "Находка 7", "одиннадцать предметов — восемь карт и «ещё 3»")
n = count("loot-cards")
gm.post(url, data={"csrf_token": gm.t, "action": "gift", "chid": str(mine["id"]), "row": ["1", "2"], "r1_name": "Кинжал", "r2_name": "Кремень"})
ok(count("loot-cards") == n, "выдача герою, минуя общую добычу, сцену сундука не запускает")

# ---------- окно «В общую добычу», сцена, звуки, лаборатория ----------
page = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
dlg = page.split('id="loot-add"', 1)[1].split("</dialog>", 1)[0]
ok('name="r___rarity"' in dlg and all(f'<option value="{k}">' in dlg for k, _ in LC.RARITIES) and '<option value="">редкость: сама</option>' in dlg,
   "в строке предмета — выбор редкости")
ok('name="cards_by"' in dlg and '<option value="gm">Мастер</option>' in dlg and f'<option value="pc:{mine["id"]}">' in dlg and '<option value="auto">' in dlg,
   "в окне — кто открывает карты: Мастер, игрок героя или никто")
js, css, lab, live = read("static/fx-moments.js"), read("static/fx-moments.css"), read("animation-lab/lab.js"), read("static/live.js")
ok("FX.SCENES['loot-cards'] = {hold: true" in js and "if (name === 'loot-card') { chestReveal(data || {}); return; }" in js, "сцена ждёт раскрытия; событие карты переворачивает её у смотрящих")
ok("'fx/chest'" in js and "Раскрыть все" in js and "нажмите мимо карт, чтобы пропустить" in js and "later(close, red" not in js and "нажмите, чтобы закрыть" in js and "Всё теперь в общей добыче отряда" in js, "нажатие уходит на сервер; есть «Раскрыть все» и пропуск")
sounds = ["chest-open", "chest-open-rare", "chest-open-legendary", "card-wait"] + ["card-flip-" + k for k, _ in LC.RARITIES]
ok(all(f"T['{s}'] = function" in js and f"'{s}'" in live for s in sounds) and "sounds-new" not in js, "у сундука и у карты каждой редкости — своё имя звука; файлов из предложений нет")
ok(".fxs-chest" in css and ".tier-c .fxg-lift" in css and ".fxg-slot.r4" in css and ".fx-reduced .fxg-mote" in css and "fxg-coin" not in js + css and "prefers-reduced-motion" in css.split(".fxs-chest", 1)[1],
   "сундук трёх видов, рамка карты по редкости, «уменьшить движение»")
ok(lab.count("'scene', 'loot-cards', {") == 3, "в лаборатории — легендарный, редкий и обычный сундук")
ok("fx-moments.js" in read("templates/tv.html") and "fx-moments.css" in read("templates/tv.html"), "сцена подключена и на телевизоре")
# после раскрытия карты улетают в мешок «Общая добыча», монеты сыплются следом и их сумма набегает счётчиком; на карте монет — тоже счётчик
ok("function stow(" in js and "function countUp(" in js and "stage.classList.add('stow')" in js and ".fxg-bag" in css and "@keyframes fxg-stow" in css
   and ".fx-reduced .fxg-cb" in css and "!red) { st.stowed = true; stow(close)" in js, "карты улетают в «Общую добычу», монеты считаются; без движения — сразу закрытие")
ok(all(f"T['{s}'] = function" in js and f"'{s}'" in live for s in ("loot-stow", "coins-count")), "у улёта в добычу и у счёта монет свои звуки")

# окно «+ В добычу», строка «из справочника»: приглушается видимая кнопка списка «Вид», а родной <select> под ней
# остаётся прозрачным — раньше ему ставилась прозрачность .45, и текст «Вида» двоился
scr = read("static/screens.css")
ok(".la-row.from-cat .la-sub > .ps" in scr and ".la-row.from-cat .la-sub select," not in scr
   and ".la-row.from-cat .la-sub .la-rar select" not in scr, "из справочника: «Вид» приглушён без двойного текста")
print("ALL OK")
