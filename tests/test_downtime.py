"""Простой между приключениями (turntables/downtime.py): объявить, выбрать, бросить, осложнение, прервать, завершить и отменить;
права, тайное занятие, телевизор, оплата за другого, начатые дела."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import money
from turntables import tracker as T

gm, cid, uid = seed.gm, seed.cid, seed.uid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
tv = client("tv-screen")
x("UPDATE users SET role='spectator' WHERE username='tv-screen'")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, ?)", (cid, q("SELECT id FROM users WHERE username='tv-screen'")[0]["id"]))
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
EVENING = 100 * 1440 + 19 * 60
PAGE = f"/campaign/{cid}/downtime"


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def put(chid, s):
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def purse(chid, gp, **kw):
    s = st(chid)
    s.update({"coins": {**dict.fromkeys(money.VALUE, 0), "gp": gp}, "lodging": None}, **kw)
    put(chid, s)


def cash(chid):
    return money.total(st(chid)["coins"])


def do(c, action, code=200, **data):
    r = c.post(PAGE, data={"csrf_token": c.t, "action": action, **data}, headers={"X-Requested-With": "fetch"})
    ok(r.status_code == code, f"{action}: {r.status_code} {r.get_data(as_text=True)[:120] if r.status_code != code else ''}")
    return r.get_json() if r.is_json else None


def hero(c, chid, op, code=200, **data):
    r = c.post(f"/downtime/{did()}/hero/{chid}", data={"csrf_token": c.t, "op": op, **data})
    ok(r.status_code == code, f"{op}: {r.status_code} {(r.get_json() or {}).get('error', '') if r.is_json else ''}")
    return r.get_json() if r.is_json else None


def row():
    return q("SELECT * FROM downtimes ORDER BY id DESC LIMIT 1")[0]


def did():
    return row()["id"]


def pick(chid):
    return json.loads(q("SELECT data FROM downtime_heroes WHERE downtime_id=? AND character_id=?", (did(), chid))[0]["data"])


def html(c, url=PAGE):
    r = c.get(url)
    ok(r.status_code == 200, f"страница открывается: {url}")
    return r.get_data(as_text=True)


def screen(c=None):
    return (c or gm).get("/tv/state").get_json().get("downtime")


def start(days=7, pc=(torin, elara), **data):
    x("UPDATE downtimes SET status='cancelled' WHERE status IN ('plan','rolls')")
    x("UPDATE campaigns SET world_time=? WHERE id=?", (EVENING, cid))
    return do(gm, "start", days=str(days), place="Морвен", pc=[str(p) for p in pc], **data)


def wtime():
    return q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]


# ---------------------------------------------------------------- объявить
purse(torin, 46, hp=5, hd_used=2, exhaustion=3)
purse(elara, 100)
ok("downtime-dialog" in html(gm, f"/campaign/{cid}/party"), "у Мастера на «Отряде» есть окно «Простой»")
ok("downtime-dialog" not in html(pl, f"/campaign/{cid}/party"), "у игрока его нет")
ok("Сейчас отряд в пути" in html(pl), "простоя нет — страница говорит об этом")
do(pl, "start", 403, days="7", pc=[str(torin)])
do(gm, "start", 400, days="7")
start(14)
do(gm, "start", 400, days="7", pc=[str(torin)])
ok(row()["status"] == "plan" and row()["days"] == 14 and set(pick(torin)) >= {"life", "acts"}, "простой объявлен")
notes = pl.get("/live").get_json().get("notices") or []
ok([n["text"] for n in notes if n["key"].startswith("dt-")] == ["Торин: решите, чем занят и как живёт."], "у игрока окно «Выбрать»")
page = html(pl)
ok("Простой: Торин" in page and "Элара" not in page.split("dt-one")[1].split("dt-foot")[0], "игрок видит своего героя")
ok("Морвен" in html(gm) and "Идёт" not in html(gm, f"/campaign/{cid}/party").split("dt-card")[0][-20:], "страница Мастера открывается")
ok("Выбрать занятия" in html(pl, f"/campaign/{cid}/party"), "на «Отряде» у игрока — кнопка к выбору")

# ---------------------------------------------------------------- выбор
hero(pl, elara, "ready", 403)
form = f"/downtime/{did()}/hero/{torin}/form"
ok("Бои в яме" in html(pl, form) and "Нет подготовленных заклинаний" in html(pl, form), "список занятий; свиток без заклинаний закрыт")
ok(pl2.get(form).status_code == 403, "чужой список не открыть")
for a_ in ("work", "pit", "gamble", "crime", "craft", "train", "research", "carouse", "temple", "recover"):
    ok("dt-act" in html(pl, form + f"?act={a_}"), f"форма: {a_}")
ok("Кольчуга" in html(pl, form + "?act=craft&p_kind=armor"), "вид вещи меняет список")
hero(pl, torin, "add", act="pit", sent="1")
hero(pl, torin, "add", act="craft", sent="1", p_kind="armor", p_item="chain-mail", days="6")
ok([(x_["id"], x_["days"]) for x_ in pick(torin)["acts"]] == [("pit", 5), ("craft", 6)], "два занятия: 5 и 6 дней")
hero(pl, torin, "add", 400, act="work", mode="week", sent="1")
hero(pl, torin, "life", life=json.dumps([{"l": "modest", "d": 5}, {"l": "wealthy", "d": 3}, {"l": "modest", "d": 1}]))
ok([x_["d"] for x_ in pick(torin)["life"]] == [5, 3, 6], "жизнь тремя строками, остаток у последней")
hero(pl, torin, "life", life="[]")
ok("Кольчуга" in html(pl), "занятия видны на странице")
hero(pl, torin, "ready")
b = html(pl)
ok("Не хватает" in b, "46 зм: 37 зм 5 см материалов и 14 зм жизни — не хватает")
do(gm, "rolls", 400)

# оплата за другого: просит игрок, соглашается владелец кошелька
hero(pl, torin, "unready")
hero(pl, torin, "payer", v=str(elara))
ok(pick(torin)["payer"] == elara and not pick(torin)["payok"], "просьба ждёт ответа")
ok("Доплатите?" in html(pl2), "Элара видит просьбу")
hero(pl2, elara, "guest", guest=str(torin), v="1")
hero(pl, torin, "ready")
ok(pick(torin)["payok"] and "Доплачивает другой герой: Элара" in html(pl), "Элара доплатит")

# тайное занятие: отряд и телевизор не видят
hero(pl2, elara, "add", act="crime", sent="1", secret="1", p_dc="10", p_third="dec")
hero(pl2, elara, "add", act="research", mode="week", sent="1", p_topic="Кто построил маяк?", p_extra="0")
hero(pl2, elara, "ready")
s = screen()
ok(s and s["stage"] == "plan" and s["place"] == "Морвен", "телевизор получает «Город»")
e = next(h for h in s["heroes"] if h["id"] == elara)
ok([a_["tv"] for a_ in e["acts"]] == ["по своим делам", "копается в книгах"], "тайное — «по своим делам»")
ok("реступлен" not in json.dumps(s, ensure_ascii=False) and "crime" not in json.dumps(s), "в данных телевизора нет и следа")
ok("Преступление" in html(gm) and "отряд не видит" in html(pl2), "Мастер и сам игрок видят")

# ---------------------------------------------------------------- броски
do(gm, "rolls")
ok(row()["status"] == "rolls", "все готовы — броски")
do(gm, "back")
ok(row()["status"] == "plan", "пока никто не бросил, можно вернуться к выбору")
do(gm, "rolls")
acts = {x_["id"]: x_["u"] for x_ in pick(torin)["acts"]}
ok(pick(torin)["acts"][1]["out"]["keep"], "ремеслу бросок не нужен: 6 из 8 дней")
ok(screen()["now"]["hero"] == torin, "первым бросает Торин")
do(gm, "now", hero=str(elara))
ok(screen()["now"]["hero"] == elara and screen()["now"]["slots"] == [], "Мастер вызвал Элару; что она бросает, телевизор не знает")
hero(pl, torin, "roll", 400, u=acts["pit"], r_ath="15", r_acr="9", r_con="12", r_conx="8", comp="6")
do(gm, "now", hero=str(torin))
ok(screen()["now"]["hero"] == torin and len(screen()["now"]["slots"]) == 3, "теперь Торин: герой крупно, три проверки")
hero(pl, torin, "roll", 400, u=acts["pit"], r_ath="21", r_acr="9", r_con="12", r_conx="8", comp="6")
hero(pl, torin, "roll", u=acts["pit"], r_ath="15", r_acr="9", r_con="12", r_conx="8", comp="1")
hero(pl, torin, "roll", 400, u=acts["pit"], r_ath="20", r_acr="20", r_con="20", r_conx="8", comp="6")
ok("out" not in pick(torin)["acts"][0] and "Мастер бросает за соперников" in html(pl), "итог ждёт 2к10 Мастера")
hero(pl, torin, "dcs", 403, u=acts["pit"], dc0="2", dc1="2", dc2="2")
hero(gm, torin, "dcs", u=acts["pit"], dc0="10", dc1="18", dc2="9")
out = pick(torin)["acts"][0]
ok(out["out"]["s"] == 2 and out["cst"] == "gm", "два успеха из трёх, осложнение ждёт Мастера")
p_ = html(pl)
ok("Что-то пошло не так" in p_ and "Выигрыш 100 зм" in p_, "игрок знает только, что что-то пошло не так")
res = [r for r in screen()["results"] if r["hero"] == torin]
ok(len(res) == 1 and res[0]["t"] == "Выигрыш 100 зм" and len(res[0]["slots"]) == 3, "итог ушёл на телевизор")
ok([s_["dc"] for s_ in res[0]["slots"]] == [True] * 3 and [s_["ok"] for s_ in res[0]["slots"]].count(True) == 2, "телевизор знает, кто справился, но не Сл")
ok("осложн" not in json.dumps(screen(), ensure_ascii=False).lower(), "осложнение на телевизор не попадает")
do(gm, "finish", 400)
hero(gm, torin, "comp", 400, u=acts["pit"], v="shown", text="")
hero(gm, torin, "comp", u=acts["pit"], v="shown", text="Прежний чемпион бросил вызов")
ok("Прежний чемпион бросил вызов" in html(pl) and "чемпион" not in html(pl2), "осложнение видит только владелец героя")
eu = {x_["id"]: x_["u"] for x_ in pick(elara)["acts"]}
hero(pl2, elara, "roll", u=eu["crime"], r_stealth="20", r_thief="1", r_dec="1")
ok(pick(elara)["acts"][0]["cst"] == "gm", "один успех в преступлении — осложнение без броска")
hero(gm, elara, "comp", u=eu["crime"], v="later", text="Свидетель просит денег")
hero(pl2, elara, "roll", u=eu["research"], r_inv="12", comp="5")
hero(gm, elara, "note", u=eu["research"], text="Маяк строили гномы")
ok("Маяк строили гномы" in html(pl2), "Мастер рассказал, что узнал герой")
ok("Свидетель" not in html(pl2), "отложенное осложнение игрок не видит")
ok(all(r["t"] != "Сорвалось, но без погони" for r in screen()["results"]), "итог тайного занятия на телевизор не идёт")

# ---------------------------------------------------------------- завершить и отменить
before = {"cash": (cash(torin), cash(elara)), "st": (st(torin), st(elara)), "wt": wtime()}
storm = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, created_at) VALUES ('pc', ?, 'Посох', 'weapon', 1, ?, '')",
          (elara, json.dumps({"mid": "staff-of-thunder-and-lightning", "used": ["thunder"]})))
used = lambda: json.loads(q("SELECT data FROM items WHERE id=?", (storm,))[0]["data"])["used"]  # noqa: E731
do(pl, "finish", 403)
do(gm, "finish")
ok(row()["status"] == "done" and wtime() == EVENING + 14 * 1440, "простой закончен, дата сдвинута на 14 дней")
ok(cash(torin) == 10000, "Торин отдал всё (4600), остаток доплатила Элара, выигрыш 100 зм сверху")
ok(cash(elara) == 10000 - 1400 - 2500 - 5000 - 550, "Элара: жизнь, преступление, книги и доплата 5 зм 5 см")
s = st(torin)
ok(s["exhaustion"] == 0 and s["hd_used"] == 0 and s["hp"] != 5, "полный отдых: хиты, истощение и кости хитов")
ok(used() == [], "свойства «раз в день» снова можно")
ok(s["works"] == [dict(s["works"][0], a="craft", done=6, all=8)] and s["works"][0]["n"] == "Кольчуга", "кольчуга ждёт в листе: 6 из 8")
ok(s["lodging"] == {"night": 100 + 13, "n": 14, "level": "modest"}, "все ночи оплачены: «Ночлег» второй раз не возьмёт")
log = q("SELECT * FROM log_entries WHERE campaign_id=? ORDER BY sort DESC LIMIT 12", (cid,))
pub = " ".join(e_["text"] for e_ in log if not e_["gm_only"] and not e_["private_to"])
ok("Выигрыш 100 зм" not in pub and "выигрыш 100 зм" in pub and "свои дела" in pub, "в логе — итоги, тайное — «свои дела»")
ok("погони" not in pub and "Свидетель" not in pub and any("Свидетель" in e_["text"] for e_ in log if e_["gm_only"]), "тайна и отложенное осложнение — не для всех")
jr = q("SELECT * FROM journal_events WHERE campaign_id=? ORDER BY id DESC LIMIT 8", (cid,))
ok(any("Торин: бои в яме" in j["text"] and j["private_to"] is None for j in jr) and any("гномы" in j["text"] for j in jr), "итоги — в журнале отряда")
ok("погони" not in " ".join(j["text"] for j in jr if j["private_to"] is None), "и там тайное не названо")
s = screen()
ok(s["stage"] == "done" and any("end" in h for h in s["heroes"]) and "реступлен" not in json.dumps(s, ensure_ascii=False), "итог на телевизоре")
ok("Простой закончен" in html(pl) and "Было" in html(pl), "итог у игрока")
g_ = html(gm)
ok("Отменить весь простой" in g_ and "Осложнения на потом" in g_, "у Мастера — отмена и отложенные осложнения")
do(gm, "tvoff", did=str(did()))
ok(screen() is None, "Мастер убрал итог с телевизора")
njr = len(q("SELECT id FROM journal_events WHERE campaign_id=?", (cid,)))
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok((cash(torin), cash(elara)) == before["cash"] and wtime() == EVENING and row()["status"] == "rolls", "отмена вернула монеты, дату и броски")
ok({k: v for k, v in st(torin).items()} == before["st"][0] and st(torin)["works"] == [] and used() == ["thunder"], "и всё состояние героя")
ok(len(q("SELECT id FROM journal_events WHERE campaign_id=?", (cid,))) < njr, "и записи журнала")
gm.post(f"/campaign/{cid}/redo", data={"csrf_token": gm.t})
ok(row()["status"] == "done" and cash(torin) == 10000, "повтор возвращает итог")
do(gm, "played", did=str(did()), hero=str(elara), u=str(eu["crime"]))
ok("Осложнения на потом" not in html(gm), "отложенное сыграло — из списка ушло")

# ---------------------------------------------------------------- продолжить начатое: вещь в сумке
start(7, waive="1")
ok("Продолжить: Кольчуга" in html(pl), "начатое предлагается продолжить")
c0 = cash(torin)
hero(pl, torin, "add", work=str(st(torin)["works"][0]["id"]), sent="1")
a_ = pick(torin)["acts"][0]
ok((a_["days"], a_["done"]) == (2, 6), "осталось два дня")
hero(pl, torin, "ready")
hero(gm, elara, "simple")
ok(pick(elara)["ready"] and pick(elara)["by_gm"], "за Элару решил Мастер: просто живёт")
do(gm, "rolls")
do(gm, "finish")
ok([i["name"] for i in q("SELECT name FROM items WHERE owner_kind='pc' AND owner_id=?", (torin,))] == ["Кольчуга"], "кольчуга в сумке")
ok(st(torin)["works"] == [] and cash(torin) == c0, "дело закрыто, второй раз материалы не оплачены, жизнь бесплатна")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM items WHERE owner_kind='pc' AND owner_id=?", (torin,)) and len(st(torin)["works"]) == 1, "отмена забрала вещь и вернула дело")
do(gm, "cancel")
ok(row()["status"] == "cancelled" and cash(torin) == c0, "отменённый простой в листах ничего не меняет")

# ---------------------------------------------------------------- прервать
purse(torin, 50, works=[])
start(14)
hero(pl, torin, "add", act="pit", sent="1")
hero(pl, torin, "add", act="train", sent="1", p_what="language:elvish")
hero(pl, torin, "ready")
do(gm, "cut", 400, days="14")
do(gm, "cut", days="3")
p_ = pick(torin)
ok(row()["days"] == 3 and row()["status"] == "rolls" and [x_["days"] for x_ in p_["acts"]] == [3] and p_["acts"][0]["part"], "прервали на третий день: яма не закончена, учёба не началась")
ok(pick(elara)["ready"] and sum(s_["d"] for s_ in p_["life"]) == 3, "кто не выбрал — просто жил; жизнь — за три дня")
do(gm, "finish")
w = st(torin)["works"]
ok(cash(torin) == 5000 - 300 and wtime() == EVENING + 3 * 1440 and (w[0]["a"], w[0]["done"], w[0]["all"]) == ("pit", 3, 5), "заплачено за три дня, яма сохранена: 3 из 5")
ok("прерван" in html(pl), "у игрока — «Простой прерван»")

# ---------------------------------------------------------------- обучение и лечение
purse(torin, 500, works=[], conditions=[{"key": "poisoned"}])
purse(elara, 100)
start(60)
hero(pl, torin, "add", act="train", sent="1", p_what="tool:smiths-tools")
hero(pl, torin, "add", act="recover", mode="week", sent="1", p_what="")
hero(pl, torin, "ready"); hero(gm, elara, "simple"); do(gm, "rolls")
ok([(x_["days"], bool(x_.get("out"))) for x_ in pick(torin)["acts"]] == [(45, True), (7, True)], "учёба 45 дней и полная неделя лечения — без бросков")
do(gm, "finish")
data = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
ok("tool:smiths-tools" in data.get("proficiency_ids", []), "владение инструментами кузнеца — в листе")
ok(any(c_["key"] == "poisoned" for c_ in st(torin)["conditions"]), "отравление само от отдыха не прошло")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
data = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"])
ok("tool:smiths-tools" not in data.get("proficiency_ids", []), "отмена забрала и владение")
do(gm, "cancel")

# ---------------------------------------------------------------- тайный герой и часы, которых нет
x("UPDATE characters SET veiled=1 WHERE id=?", (elara,))
start(7)
ok("Элара" not in html(pl) and "Элара" not in html(pl, f"/campaign/{cid}/party"), "чужого тайного героя игрок не видит")
ok([h["id"] for h in screen()["heroes"]] == [torin] and "Элара" not in json.dumps(screen(), ensure_ascii=False), "и телевизор тоже")
hero(gm, torin, "simple"); hero(gm, elara, "simple"); do(gm, "rolls"); do(gm, "finish")
ok("Элара" not in html(pl) and not [j for j in q("SELECT * FROM journal_events ORDER BY id DESC LIMIT 2") if "Элара" in j["text"] and j["private_to"] is None], "и в итогах его нет")
x("UPDATE characters SET veiled=0 WHERE id=?", (elara,))
x("UPDATE campaigns SET world_time=NULL WHERE id=?", (cid,))
do(gm, "start", days="3", pc=[str(torin)])
hero(gm, torin, "simple"); do(gm, "rolls"); do(gm, "finish")
ok(row()["status"] == "done" and wtime() is None, "без часов мира простой тоже работает")
# ---------------------------------------------------------------- «Что дал отдых» после простоя: одно окно за все дни
def sheet(chid, **kw):
    d = A.clean_character_data({"race": "human", "level": 6, "abilities_extra": {}, "abilities_base": {"str": 14, "dex": 14, "con": 14, "int": 16, "wis": 16, "cha": 12}, **kw})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), chid))
    x("DELETE FROM character_state WHERE character_id=?", (chid,))
    x("UPDATE rest_days SET status='done'")
    x("DELETE FROM toasts")
    purse(chid, 100)


def days_off(n=7, chid=torin):
    start(n, pc=(chid,))
    hero(gm, chid, "simple"); do(gm, "rolls"); do(gm, "finish")


def windows(c=None):
    return (c or pl).get("/live").get_json()["rest_days"]


chosen = lambda: json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"]).get("choices", {})
sheet(torin, **{"class": "wizard", "subclass": "divination"})
s = st(torin); s.update(hp=5, exhaustion=3, daily={"portent": [[14, 1], [3, 0]]}); put(torin, s)
days_off(7)
w = windows()
ok(len(w) == 1 and w[0]["days"] == "7 дней" and not w[0]["short"], "после простоя открывается одно окно за все семь дней")
ok([(r["n"], r["s"]) for r in w[0]["res"]] == [("Монеты", "100 зм → 93 зм")], "сверху — итог: сколько было и осталось монет")
ok(any(r.get("k") == "hp" and r["a"] == 5 and r["b"] == r["max"] for r in w[0]["back"]) and any(r.get("n") == "Истощение" and r["s"] == "3 → 0" for r in w[0]["back"]), "что вернулось: хиты и истощение за все дни")
ok(any(r.get("id") == "portent" and not r.get("ok") for r in w[0]["todo"]), "«Знамение» ждёт новых чисел")
ok(not q("SELECT 1 FROM toasts WHERE text LIKE 'Простой%'"), "всплывашки нет: итог уже в окне")
ok(windows(pl2) == [], "кто в простое не участвовал, окна не получает")
page = html(pl)
ok("Дальше: что дал отдых" in page and w[0]["url"] in page and "Дальше: что дал отдых" not in html(gm, PAGE + f"?hero={torin}"), "на странице итога — кнопка к окну, у Мастера её нет")
pl.post(w[0]["url"], data={"csrf_token": pl.t, "do": "later"})
ok(windows() == [] and "Осталось после простоя" in html(pl, f"/campaign/{cid}/party"), "«Сделаю позже»: на «Отряде» остаётся строка")
r = pl.post(w[0]["url"], data={"csrf_token": pl.t, "do": "set", "row": "portent", "v0": "11", "v1": "7"}, headers={"X-Requested-With": "fetch"})
ok(r.status_code == 200 and st(torin)["daily"]["portent"] == [[11, 0], [7, 0]], "числа записаны")
pl.post(w[0]["url"], data={"csrf_token": pl.t, "do": "done"})
ok("Дальше: что дал отдых" not in html(pl), "окно закрыто — кнопки на странице больше нет")

sheet(torin, **{"class": "druid", "subclass": "stars"}, choices={"cosmic_omen": ["woe"]})
days_off(3)
ok(not chosen().get("cosmic_omen") and any(r.get("id") == "cosmic_omen" and not r.get("ok") for r in windows()[0]["todo"]), "старое «Космическое знамение» кончилось, выбирают заново")
d = json.loads(q("SELECT data FROM rest_days ORDER BY id DESC LIMIT 1")[0]["data"])
x("UPDATE rest_days SET data=? WHERE id=(SELECT MAX(id) FROM rest_days)", (json.dumps(dict(d, at="2020-01-01 10:00:00")),))
ok(windows() == [], "через годы окно само не выскочит")
from datetime import datetime, timedelta  # noqa: E402
x("UPDATE rest_days SET data=? WHERE id=(SELECT MAX(id) FROM rest_days)", (json.dumps(dict(d, at=(datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d %H:%M:%S"))),))
ok(len(windows()) == 1, "игрок зашёл через пять дней — окно его дождалось")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(windows() == [] and chosen().get("cosmic_omen") == ["woe"] and row()["status"] == "rolls", "отменили простой — окна нет, прежний выбор на месте")
do(gm, "cancel")

sheet(torin, **{"class": "monk", "subclass": "open_hand", "level": 11})
days_off(2)
ok(any(m["t"] == "Убежище" for m in st(torin)["marks"]), "«Умиротворение» монаха: «Убежище» после простоя уже на нём")

sheet(torin, **{"class": "fighter", "subclass": "champion"})
days_off(2)
x("DELETE FROM toasts")
days_off(2)
ok(windows() == [] and q("SELECT 1 FROM toasts WHERE text LIKE 'Простой закончен%'"), "полон сил и выбирать нечего — окна нет, итог приходит уведомлением")
print("ALL OK")
