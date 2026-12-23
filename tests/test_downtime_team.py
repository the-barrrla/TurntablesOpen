"""Ремесло вместе в простое (turntables/downtime.py: offers, join, retune): кого зовут, как делится срок, отказ и выход,
последнее место, прерванный простой, завершение и отмена."""
import json
from common import *  # noqa: F401,F403
import seed
from turntables import money
from turntables import tracker as T

gm, cid, uid = seed.gm, seed.cid, seed.uid
pl, pl2 = client("pl", create=False), client("pl2", create=False)
one = {n: q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")}
torin, elara = one["Торин"], one["Элара"]
PAGE = f"/campaign/{cid}/downtime"
own2 = q("SELECT owner_id FROM characters WHERE id=?", (elara,))[0]["owner_id"]


def copy_hero(name):
    r = dict(q("SELECT * FROM characters WHERE id=?", (elara,))[0])
    r.pop("id")
    r["name"] = name
    x(f"INSERT INTO characters ({', '.join(r)}) VALUES ({', '.join('?' * len(r))})", tuple(r.values()))
    return q("SELECT MAX(id) m FROM characters")[0]["m"]


mirra, kai, late = copy_hero("Мирра"), copy_hero("Кай"), copy_hero("Лютик")
ALL = (torin, elara, mirra, kai, late)


def know(chid, *ids):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (chid,))[0]["data"])
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(dict(d, proficiency_ids=list(ids)), ensure_ascii=False), chid))


def st(chid):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def purse(chid, gp, **kw):
    s = st(chid)
    s.update({"coins": {**dict.fromkeys(money.VALUE, 0), "gp": gp}, "lodging": None}, **kw)
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(s, ensure_ascii=False)))


def do(action, code=200, **data):
    r = gm.post(PAGE, data={"csrf_token": gm.t, "action": action, **data}, headers={"X-Requested-With": "fetch"})
    ok(r.status_code == code, f"{action}: {r.status_code} {r.get_data(as_text=True)[:160] if r.status_code != code else ''}")


def did():
    return q("SELECT MAX(id) m FROM downtimes")[0]["m"]


def hero(c, chid, op, code=200, **data):
    r = c.post(f"/downtime/{did()}/hero/{chid}", data={"csrf_token": c.t, "op": op, **data})
    ok(r.status_code == code, f"{op}: {r.status_code} {(r.get_json() or {}).get('error', '') if r.is_json else ''}")
    return (r.get_json() or {}).get("error", "") if r.is_json else ""


def acts(chid):
    return json.loads(q("SELECT data FROM downtime_heroes WHERE downtime_id=? AND character_id=?", (did(), chid))[0]["data"])["acts"]


def days(*ids):
    return [[a["days"] for a in acts(i)] for i in ids]


def html(c, chid):
    r = c.get(PAGE + f"?hero={chid}")
    ok(r.status_code == 200, "страница открывается")
    return " ".join(r.get_data(as_text=True).split())


def start(n=14, pc=ALL):
    x("UPDATE downtimes SET status='cancelled' WHERE status IN ('plan','rolls')")
    x("DELETE FROM toasts")
    do("start", days=str(n), place="Морвен", pc=[str(p) for p in pc])


def craft(item="chain-mail", c=pl, who=torin, kind="armor", **kw):
    hero(c, who, "add", act="craft", sent="1", p_kind=kind, p_item=item, **kw)
    return acts(who)[-1]["u"]


def clear():
    hero(gm, torin, "simple"); hero(gm, torin, "unready")
    x("DELETE FROM toasts")


def toasts():
    out = [r["text"] for r in q("SELECT text FROM toasts ORDER BY id")]
    x("DELETE FROM toasts")
    return out


def helps(c=pl2):
    return [n for n in c.get("/live").get_json().get("notices") or [] if "-help-" in n["key"]]


for i in ALL:
    purse(i, 2000)
    know(i, "tool:smiths-tools")
know(late, "tool:weavers-tools")
CARD = "Присоединиться"

# ---------------------------------------------------------------- кого зовут
start()
u = craft("plate-armor", days="14")
page = html(pl2, mirra)
ok("Торин мастерит: латы" in page and "150 дней, с вами 75" in page and "750 зм, платит Торин" in page and "бесплатно, 14 дней" in page and "1 из 4" in page, "карточка: срок, материалы, что отдаёт герой, места")
ok(CARD not in html(pl2, late), "без нужного инструмента не зовут")
ok(CARD not in html(pl, torin), "самого себя не зовут")
n = helps()
ok({x_["key"].split("-")[2] for x_ in n} == {str(elara), str(mirra), str(kai)} and n[0]["title"] == "Торин мастерит: латы" and "Срок 150 дней, вместе 75" in n[0]["text"], "уведомление приходит тем же троим")
hero(pl, mirra, "join", 403, v=str(torin), u=str(u))
hero(pl2, mirra, "join", v=str(torin), u=str(u))
ok(days(torin, mirra) == [[14], [14]] and toasts() == ["Простой. Торин, латы: помогает Мирра."], "Мирра отдаёт 14 дней, Торин узнаёт об этом")
page = html(pl2, mirra)
ok("Вместе: Торин · работают 2 из 4 · вещь получит Торин" in page and "28 из 150 дней" in page and "14 дней · бесплатно" in page and "Латы, вместе" in page, "у помощника: с кем, сколько готово, чья вещь")
page = html(pl, torin)
ok("Вместе: Мирра · работают 2 из 4" in page and "материалы 750 зм" in page and "28 из 150 дней" in page, "у того, кто начал, — то же")
hero(pl, torin, "ready"); hero(pl2, mirra, "ready")
ok(gm.get(PAGE).get_data(as_text=True).count("Латы, вместе</b>") == 2, "Мастер видит общую вещь в строках обоих")
hero(pl, torin, "unready"); hero(pl2, mirra, "unready")
page = html(pl2, kai)
ok("Торин, Мирра мастерят: латы" in page and "75 дней, с вами 50" in page and "2 из 4" in page, "третий видит срок с собой")
hero(pl2, kai, "join", v=str(torin), u=str(u))
page = html(pl2, elara)
ok("Торин, Мирра, Кай мастерят: латы" in page and "50 дней, с вами 38" in page and "3 из 4" in page, "и четвёртый")

# ---------------------------------------------------------------- отказ, последнее место, выход
hero(pl2, elara, "nohelp", v=str(torin), u=str(u))
page = html(pl2, elara)
ok(CARD not in page and "Помочь: Торин, латы" in page and not helps(), "«Нет»: карточка свернулась в строку, уведомления больше нет")
hero(pl2, elara, "nohelp", v=str(torin), u=str(u))
ok(CARD in html(pl2, elara), "строка разворачивает её обратно")
know(late, "tool:smiths-tools")
ok(CARD in html(pl2, late), "место ещё есть")
hero(pl2, elara, "join", v=str(torin), u=str(u))
ok(CARD not in html(pl2, late) and hero(pl2, late, "join", 400, v=str(torin), u=str(u)) == "Мест больше нет.", "четверо — карточка пропала, пятый слышит отказ")
ok(hero(pl2, elara, "join", 400, v=str(torin), u=str(u)) == "Герой уже помогает.", "второй раз не присоединиться")
toasts()
hero(pl2, kai, "del", u=str(acts(kai)[0]["u"]))
ok(toasts() == ["Простой. Торин, латы: Кай больше не помогает."] and CARD in html(pl2, late), "вышел — место снова свободно")
hero(pl, torin, "del", u=str(u))
ok(days(*ALL) == [[], [], [], [], []] and sorted(toasts()) == ["Простой. Мирра, латы: помогать больше не нужно, эти дни свободны.", "Простой. Элара, латы: помогать больше не нужно, эти дни свободны."],
   "Торин передумал — дни помощников свободны")
ok(hero(pl2, mirra, "join", 400, v=str(torin), u=str(u)) == "Этого дела уже нет.", "и присоединиться не к чему")

# ---------------------------------------------------------------- вещь готова раньше
u = craft()
ok(days(torin) == [[8]] and "8 дней, с вами 4" in html(pl2, mirra) and "бесплатно, 4 дня" in html(pl2, mirra), "кольчуга: одному 8 дней, вдвоём по 4")
hero(pl, torin, "ready")
hero(pl2, mirra, "join", v=str(torin), u=str(u))
ok(days(torin, mirra) == [[4], [4]] and toasts() == ["Простой. Торин, кольчуга: помогает Мирра. Теперь 4 дня вместо 8."], "лишние дни вернулись Торину, пришло уведомление")
hero(pl2, kai, "join", v=str(torin), u=str(u))
ok(days(torin, mirra, kai) == [[3], [3], [3]] and toasts() == ["Простой. Торин, кольчуга: помогает Кай. Теперь 3 дня вместо 4."], "втроём по 3")
hero(pl2, kai, "del", u=str(acts(kai)[0]["u"]))
hero(pl2, mirra, "del", u=str(acts(mirra)[0]["u"]))
ok(days(torin) == [[8]], "все вышли — снова 8 дней")
hero(pl, torin, "unready")
hero(pl2, mirra, "join", v=str(torin), u=str(u))
hero(pl, torin, "add", act="work", mode="week", sent="1"); hero(pl, torin, "add", act="pit", sent="1")
ok(days(torin) == [[4, 5, 5]], "свободные дни Торин занял другим")
toasts()
hero(pl2, mirra, "del", u=str(acts(mirra)[0]["u"]))
ok(days(torin) == [[4, 5, 5]] and "4 из 8 дней" in html(pl, torin), "помощник вышел, а дни уже заняты: вещь останется начатой")
clear()

# ---------------------------------------------------------------- кого не зовут
u = craft(secret="1")
ok(CARD not in html(pl2, mirra) and not helps() and hero(pl2, mirra, "join", 400, v=str(torin), u=str(u)) == "Этого дела уже нет.", "тайное ремесло не выдаёт себя ни карточкой, ни отказом")
clear()
x("UPDATE characters SET veiled=1 WHERE id=?", (mirra,))
u = craft()
ok(CARD not in html(pl2, mirra) and CARD in html(pl2, kai), "героя, которого отряд ещё не знает, не зовут: помощь его выдала бы")
x("UPDATE characters SET veiled=0 WHERE id=?", (mirra,))
clear()
for i in ALL:
    know(i, "tool:smiths-tools", "tool:herbalism-kit")
u = craft("potion-superior-healing", kind="potion")
hero(pl2, mirra, "join", v=str(torin), u=str(u))
ok(CARD not in html(pl2, kai) and hero(pl2, kai, "join", 400, v=str(torin), u=str(u)) == "Мест больше нет.", "над зельем — двое")
clear()
u = craft("dagger", kind="weapon")
ok(days(torin) == [[1]] and CARD not in html(pl2, mirra), "вещь на один день: быстрее не станет, помощи не просят")
clear()

# ---------------------------------------------------------------- завершить, продолжить, отменить
start(14, (torin, mirra, elara))
u = craft("plate-armor", days="14")
hero(pl2, mirra, "join", v=str(torin), u=str(u))
for c, i in ((pl, torin), (pl2, mirra)):
    hero(c, i, "ready")
hero(gm, elara, "simple")
do("rolls")
ok([a["out"]["t"] for i in (torin, mirra) for a in acts(i)] == ["Латы: 28 из 150 дней", "Помощь: латы, 28 из 150 дней"], "итоги обоих")
do("finish")
w = st(torin)["works"]
ok([(a["n"], a["done"], a["cal"], a["all"]) for a in w] == [("Латы", 28, 14, 150)] and st(mirra)["works"] == [], "начатое дело — у Торина, 28 дней за две недели")
ok((money.total(st(torin)["coins"]), money.total(st(mirra)["coins"])) == (200000 - 75000 - 1400, 200000 - 1400), "материалы оплатил Торин, помощник — только свою жизнь")
ok("Помощь: латы, 28 из 150 дней" in html(pl2, mirra), "итог помощника на его странице")
start(14, (torin, mirra))
hero(pl, torin, "add", work=str(w[0]["id"]), sent="1", days="14")
page = html(pl2, mirra)
ok("122 дня, с вами 61" in page and "Осталось" in page and "оплачены" in page, "в следующий раз помочь зовут снова: осталось 122 дня")
hero(pl2, mirra, "join", v=str(torin), u=str(acts(torin)[0]["u"]))
hero(pl, torin, "ready"); hero(pl2, mirra, "ready"); do("rolls")
ok(not acts(torin)[0].get("out"), "28 дней по календарю — пора проверить осложнение")
hero(pl, torin, "roll", u=str(acts(torin)[0]["u"]), comp="7")
ok(acts(torin)[0]["out"]["t"] == "Латы: 56 из 150 дней" and acts(mirra)[0]["out"]["t"] == "Помощь: латы, 56 из 150 дней", "счёт идёт дальше: 56 из 150")
do("cancel")

purse(torin, 100, works=[])
start(14, (torin, mirra))
u = craft()
hero(pl2, mirra, "join", v=str(torin), u=str(u))
hero(pl, torin, "ready"); hero(pl2, mirra, "ready")
do("cut", days="3")
ok(days(torin, mirra) == [[3], [3]] and acts(torin)[0]["out"]["t"] == "Кольчуга: 6 из 8 дней" and acts(mirra)[0]["out"]["t"] == "Помощь: кольчуга, 6 из 8 дней", "прервали на третий день: готово 6 из 8")
do("cancel")
start(14, (torin, mirra))
u = craft()
hero(pl2, mirra, "join", v=str(torin), u=str(u))
hero(pl2, mirra, "ready")
do("cut", days="5")
ok(acts(torin) == [] and acts(mirra) == [], "Торин не успел выбрать — вещи нет, и помогать не с чем")
do("cancel")

start(14, (torin, mirra))
u = craft()
hero(pl2, mirra, "join", v=str(torin), u=str(u))
hero(pl, torin, "ready"); hero(pl2, mirra, "ready"); do("rolls"); do("finish")
mail = lambda chid: q("SELECT SUM(qty) n FROM items WHERE owner_kind='pc' AND owner_id=? AND name LIKE 'Кольчуга%'", (chid,))[0]["n"] or 0      # noqa: E731
ok(mail(torin) == 1 and mail(mirra) == 0 and st(torin)["works"] == [], "готовая кольчуга — одна, у Торина")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(mail(torin) == 0 and days(torin, mirra) == [[4], [4]], "отмена вернула всё и занятия обоих")
do("cancel")
print("ALL OK")
