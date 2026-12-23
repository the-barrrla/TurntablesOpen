"""Мультикласс, повседневное: кости хитов разных видов (окно отдыха, сцена «Привал», трекер, выбор вернувшихся после
долгого отдыха), «Магическое» и «Естественное» восстановление вместе, подготовка заклинаний по классам, настройка кампании."""
import json
import re
from common import *  # noqa: F401,F403
import seed  # noqa: F401
from turntables import dnd_data as D, multiclass as M, tracker as T

gm, cid = seed.gm, seed.cid
pl = client("pl", create=False)
hero = q("SELECT c.id FROM characters c JOIN users u ON u.id = c.owner_id WHERE u.username = 'pl' LIMIT 1")[0]["id"]
x("INSERT INTO sessions (campaign_id, number, title, status, started_at, updated_at) VALUES (?, 5, '', 'running', ?, ?)", (cid, A.now(), A.now()))     # игрок правит трекер только на сессии
x("UPDATE campaigns SET players_act = 1 WHERE id = ?", (cid,))
AB = {"str": 13, "dex": 15, "con": 14, "int": 15, "wis": 15, "cha": 13}


def setup(path, **data):
    data = A.clean_character_data(dict({"race": "human", "background": "sage", "abilities_base": AB, "class": path[0], "level": len(path), "class_path": path}, **data))
    x("UPDATE characters SET data = ?, approval = 'approved', updated_at = ? WHERE id = ?", (json.dumps(data), A.now(), hero))
    x("DELETE FROM character_state WHERE character_id = ?", (hero,))
    return data


def state():
    with A.app.app_context():
        return A.load_char_state(hero)


def track(who=pl, **form):
    r = who.post(f"/character/{hero}/track", data=dict({"csrf_token": who.t}, **form), headers={"X-Requested-With": "fetch"})
    assert r.status_code == 200, r.status_code
    return r.get_json()["html"]


def text(who, url):
    r = who.get(url)
    assert r.status_code == 200, (url, r.status_code)
    return r.get_data(as_text=True)


# ---------- трекер: у каждого вида кости свой счётчик ----------
setup(["ranger"] * 4 + ["wizard"] * 3)
h = track(op="hd", die="10", used="3")
ok("к10, следопыт" in h and "к6, волшебник" in h, "трекер: два вида костей хитов с подписью класса")
st = state()
ok(st["hd_used"] == 3 and st["hd_used_by"] == {"10": 3}, "потрачены три к10")
track(op="hd", die="6", used="2")
ok(state()["hd_used"] == 5 and state()["hd_used_by"] == {"10": 3, "6": 2}, "и две к6 — отдельно")
track(op="hd", die="12", used="1")
ok(state()["hd_used"] == 5, "кости, которой у героя нет, не потратить")

# ---------- долгий отдых: половина от уровня, какие именно — выбирает игрок ----------
h = track(gm, op="long_rest")
st = state()
ok(st["hd_used"] == 2 and st["hd_back"]["n"] == 3 and st["hd_used_by"] == {"6": 2}, "7 уровень: вернулось 3, сначала крупные")
h = text(pl, f"/campaign/{cid}/party")
ok("Долгий отдых вернул 3 кости хитов. Какие — решаете вы: нажмите кость, она вернётся вместо другой." in h and "к10: 3 из 3" in h and "к6: 0 из 2 +" in h, "отряд: вопрос игроку с двумя видами костей")
track(op="hd_back", die="6")
ok(state()["hd_used_by"] == {"10": 1, "6": 1} and state()["hd_used"] == 2, "вернулась к6 вместо к10, всего по-прежнему 3")
h = track(op="hd_back", done="1")
ok("решаете вы" not in h and "hd_back" not in state(), "«Готово» — вопрос закрыт")
setup(["fighter"] * 5)
track(op="hd", used="3")
h = track(gm, op="long_rest")
ok(state()["hd_used"] == 1 and "решаете вы" not in h and "data-die" not in h, "один класс: как раньше, без вопроса")

# ---------- окно короткого отдыха ----------
setup(["ranger"] * 4 + ["wizard"] * 3)
x("DELETE FROM rests")
r = gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": str(hero)})
rid = q("SELECT id FROM rests ORDER BY id DESC LIMIT 1")[0]["id"]
url = f"/rest/{rid}/{hero}"
h = text(pl, url)
ok("+ к10" in h and "+ к6" in h and "Кости хитов к10 и к6" in h, "окно отдыха: кнопка на каждый вид кости")
ok('<details class="rest-rules">' in h and h.index('class="hd-dice"') < h.index("rest-rules"), "правила отдыха свёрнуты и стоят под кубиками")
pl.post(url, data={"csrf_token": pl.t, "action": "add", "die": "6"})
h = text(pl, url)
ok('max="6"' in h and "Выпало на к6" in h, "выбрана к6 — поле до 6")
pl.post(url, data={"csrf_token": pl.t, "action": "lock", "value": "9"})
ok(not state()["hd_used"], "на к6 не выпадает 9")
pl.post(url, data={"csrf_token": pl.t, "action": "lock", "value": "4"})
ok(state()["hd_used_by"] == {"6": 1} and ">к6</span>" in text(pl, url).split('class="hd-dice"')[1], "потрачена именно к6")
r = pl.post(url, data={"csrf_token": pl.t, "action": "spend", "from": "scene", "die": "10", "value": "10"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(r["ok"] and [p["left"] for p in r["pools"]] == [3, 2] and r["left"] == 5, "сцена «Привал»: к10, остаток — по видам")

# ---------- два восстановления ячеек ----------
setup(["wizard"] * 4 + ["druid"] * 4, subclasses={"wizard": "evocation", "druid": "land"})
track(op="slot", level="1", used="2")
track(op="slot", level="2", used="2")
h = text(pl, url)
ok("Магическое восстановление" in h and "Естественное восстановление" in h and h.count('class="card rest-recover"') == 2, "волшебник и друид Круга земли: обе формы")
r = pl.post(url + "/recover", data={"csrf_token": pl.t, "res": "natural_recovery", "slot": ["2"]})
st = state()
ok(st["slots_used"].get("2") == 1 and {r["key"]: r["cur"] for r in st["resources"]}["natural_recovery"] == 0, "естественное восстановление: своя ячейка и свой счётчик")
pl.post(url + "/recover", data={"csrf_token": pl.t, "res": "arcane_recovery", "slot": ["1", "1"]})
ok(state()["slots_used"].get("1", 0) == 0, "магическое — отдельно")

# ---------- сцена «Привал»: второе восстановление — следом за первым ----------
setup(["wizard"] * 4 + ["druid"] * 4, subclasses={"wizard": "evocation", "druid": "land"})
track(op="slot", level="1", used="2")
track(op="slot", level="2", used="2")
rec = pl.get("/live").get_json()["rest"][0]["heroes"][0]["rec"]
ok(rec["res"] == "arcane_recovery" and rec["limit"] == 2, "сцена «Привал»: сначала магическое, предел — по уровню волшебника")
j = pl.post(rec["url"], data={"csrf_token": pl.t, "from": "scene", "slots": "1,1", "res": rec["res"]}, headers={"X-Requested-With": "fetch"}).get_json()
ok(j["ok"] and j["rec"]["res"] == "natural_recovery" and j["rec"]["slots"] == [[2, 2]], "потом естественное — с тем, что ещё потрачено")
j = pl.post(rec["url"], data={"csrf_token": pl.t, "from": "scene", "slots": "2", "res": "natural_recovery"}, headers={"X-Requested-With": "fetch"}).get_json()
ok(j["ok"] and "rec" not in j, "оба использованы — больше не предлагается")

# ---------- подготовка по классам ----------
BOOK = ["shield", "sleep", "web", "mage-armor", "identify", "magic-missile"]
setup(["cleric"] * 3 + ["wizard"] * 3, subclasses={"cleric": "life", "wizard": "evocation"}, spell_ids=BOOK, spells_by={"wizard": BOOK})
h = text(pl, f"/character/{hero}/prepare")
ok("Жрец 3" in h and "Волшебник 3" in h and "подготовлено 0 из" in h and "уровень класса" in h, "подготовка: вкладка на каждый класс")
pl.post(f"/character/{hero}/prepare?as=cleric", data={"csrf_token": pl.t, "as": "cleric", "spell": ["sanctuary", "guiding-bolt"]})
pl.post(f"/character/{hero}/prepare?as=wizard", data={"csrf_token": pl.t, "as": "wizard", "spell": ["shield", "web"]})
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])
ok({k: set(v) for k, v in d["prepared_by"].items()} == {"cleric": {"sanctuary", "guiding-bolt"}, "wizard": {"shield", "web"}} and set(d["prepared_ids"]) == {"sanctuary", "guiding-bolt", "shield", "web"}, "списки классов не мешают друг другу")
setup(["ranger"] * 4 + ["wizard"] * 3)
h = text(pl, f"/character/{hero}/prepare")
ok("готовить не нужно" in h, "следопыт не готовит — вкладка только сообщает об этом")

# ---------- окно «Что дал отдых»: кости хитов и подготовка каждого класса ----------
x("UPDATE rests SET status = 'closed'")
BOOK_CLERIC = ["sanctuary", "guiding-bolt"]
setup(["cleric"] * 4 + ["wizard"] * 3, subclasses={"cleric": "life", "wizard": "evocation"}, spell_ids=BOOK, spells_by={"wizard": BOOK},
      prepared_ids=BOOK_CLERIC + ["shield"], prepared_by={"cleric": BOOK_CLERIC, "wizard": ["shield"]})
track(op="hd", die="8", used="3")
track(op="hd", die="6", used="2")
track(op="damage", amount="5")
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": str(hero), "night": "calm"})
get = lambda: next(d for d in pl.get("/live").get_json()["rest_days"])                       # noqa: E731
row = lambda day, k: next(t for t in day["todo"] if t["k"] == k)                                # noqa: E731
do = lambda day, **kw: pl.post(day["url"], data={"csrf_token": pl.t, **kw}, headers={"X-Requested-With": "fetch"}).get_json()["day"]      # noqa: E731
day = get()
ok([(d["die"], d["got"], d["was"], d["off"]) for d in row(day, "hd")["dice"]] == [(8, 3, 3, 1), (6, 0, 2, 0)] and "Вернулось 3" in row(day, "hd")["s"], "окно отдыха: какие кости вернулись — по видам")
day = do(day, **{"do": "hd", "die": "6"})
ok([d["got"] for d in row(day, "hd")["dice"]] == [2, 1] and state()["hd_used_by"] == {"8": 1, "6": 1}, "выбрана к6 — вернулась вместо к8")
day = do(day, **{"do": "hd", "done": "1"})
ok(row(day, "hd")["ok"] == 1 and row(day, "hd")["s"] == "Осталось: к8 — 3 из 4, к6 — 2 из 3", "«Готово» — строка отмечена, остаток по видам")
r = row(day, "prep")
ok("жрец — 2 из" in r["s"] and "волшебник — 1 из" in r["s"] and r["url"].endswith("as=cleric") and not r.get("ok"), "подготовка: оба класса в одной строке, сначала жрец")
pl.post(r["url"], data={"csrf_token": pl.t, "as": "cleric", "spell": BOOK_CLERIC})
r = row(get(), "prep")
ok(r["url"].endswith("as=wizard") and not r.get("ok"), "список жреца оставлен как вчера — остался волшебник")
pl.post(r["url"], data={"csrf_token": pl.t, "as": "wizard", "spell": ["shield", "web"]})
r = row(get(), "prep")
ok(r["ok"] == 1 and "волшебник — 2 из" in r["s"], "оба класса готовы — строка отмечена")

# ---------- выборы после отдыха: каждый — по уровню своего класса ----------
x("UPDATE rest_days SET status = 'done'")
CAN = {"wizard": ["mage-hand", "light"], "warlock": ["mage-hand"], "artificer": ["guidance"]}
setup(["artificer"] * 2 + ["wizard"] * 3 + ["warlock"] * 3, subclasses={"wizard": "evocation", "warlock": "hexblade"}, infusions=["enhanced_defense", "enhanced_weapon", "repeating_shot"],
      choices={"tce_wizard": ["cantrip_formulas"]}, spell_ids=["mage-hand", "light", "guidance"], spells_by=CAN)
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": str(hero), "night": "calm"})
day = get()
rows = {t["id"]: t for t in day["todo"] + day["more"] if t.get("id")}
ok({"hex", "infusions", "cantrip_formulas"} <= set(rows), "выборы всех трёх классов в одном окне")
ok(A.rest_choices.ROWS and "arcane_firearm" not in rows and "2" in rows["infusions"]["s"] and "4" not in rows["infusions"]["s"], "инфузий — по уровню изобретателя, а не героя: " + rows["infusions"]["s"])
for part, v in (("from", "mage-hand"), ("to", "fire-bolt")):
    day = do(day, **{"do": "set", "row": "cantrip_formulas", "part": part, "v": v})
d = json.loads(q("SELECT data FROM characters WHERE id = ?", (hero,))[0]["data"])
ok(set(d["spells_by"]["wizard"]) == {"fire-bolt", "light"} and d["spells_by"]["warlock"] == ["mage-hand"] and "mage-hand" in d["spell_ids"], "формулы заговоров меняют заговор волшебника, тот же заговор колдуна остаётся")
ctx = lambda path, **kw: A.char_ctx(setup(path, choices={"tce_ranger": ["deft_explorer"]}, **kw) and A.get_character(hero))      # noqa: E731
with A.app.test_request_context():
    ok(not T.tireless(ctx(["ranger"] * 9 + ["fighter"] * 3)) and T.tireless(ctx(["ranger"] * 10 + ["fighter"] * 2)), "«Неутомимый» — с 10 уровня следопыта")

# ---------- настройка кампании ----------
h = text(gm, f"/campaign/{cid}/edit")
ok(re.search(r'name="multiclass" value="off" checked', h) and "Уже с двумя классами и больше" in h, "настройка: по умолчанию «Нельзя», герои с двумя классами названы")
form = {"csrf_token": gm.t, "name": q("SELECT name FROM campaigns WHERE id = ?", (cid,))[0]["name"], "multiclass": "book"}
gm.post(f"/campaign/{cid}/edit", data=form)
ok(q("SELECT multiclass FROM campaigns WHERE id = ?", (cid,))[0]["multiclass"] == "book", "настройка сохраняется")
gm.post(f"/campaign/{cid}/edit", data=dict(form, multiclass="всё"))
ok(q("SELECT multiclass FROM campaigns WHERE id = ?", (cid,))[0]["multiclass"] in ("book", "off"), "непонятное значение не записывается")
from turntables import rules_screen as RS  # noqa: E402
notes = lambda m: " ".join(t[0] for t in RS.campaign_notes({"multiclass": m}, "multiclass"))      # noqa: E731
ok("Мультикласс выключен" in notes("off") and "от 13" in notes("book") and "без требований" in notes("free"), "ширма Мастера: строка о мультиклассе")
print("ALL OK")
