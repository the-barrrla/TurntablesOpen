"""Ликантропия (turntables/lycanthropy.py, moon.py): укус, тайна, знаки, облики и числа, полнолуние, выбор, лечение, отмена, права."""
import json

from common import *
import seed

gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
F = {"X-Requested-With": "fetch"}
DAY = 1440
x("UPDATE campaigns SET world_time = ? WHERE id = ?", (100 * DAY + 12 * 60, cid))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
SWORD, MAIL = [x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, data, sort, created_at) VALUES ('pc', ?, ?, ?, 1, ?, 0, ?)", (torin, n, k, json.dumps(d, ensure_ascii=False), A.now()))
               for n, k, d in (("Длинный меч", "weapon", {"damage": "1к8", "dtype": "рубящий", "equipped": True}), ("Кольчуга", "armor", {"ac": 16, "armor_cat": "heavy", "equipped": True}))]


def post(c, url, **kw):
    return c.post(url, data=dict(kw, csrf_token=c.t), headers=F)


def good(r, msg=""):
    ok(r.status_code == 200 and r.get_json()["ok"], f"{msg}: {r.status_code} {r.get_data(as_text=True)[:300]}")
    return r.get_json()


win = lambda view="now": gm.get(f"/campaign/{cid}/afflictions?view={view}").get_data(as_text=True)
party = lambda c=gm: c.get(f"/campaign/{cid}/party").get_data(as_text=True)
state = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])
marks = lambda ch: [m for m in state(ch).get("marks") or [] if m.get("sp") == "aff-lyc"]
live = lambda c: c.get("/live").get_json()
raw = lambda c, url="/live": json.dumps(c.get(url).get_json(), ensure_ascii=False)
notes = lambda c: [p for p in live(c)["prompts"] if p["type"] == "affnote"]
sheet = lambda c, ch: c.get(f"/character/{ch}").get_data(as_text=True)
clock = lambda t: x("UPDATE campaigns SET world_time = ? WHERE id = ?", (t, cid))


def aff(ch=None):
    r = q("SELECT * FROM afflictions WHERE character_id = ? AND kind = 'lyc' ORDER BY id DESC", (ch or torin,))
    return dict(r[0], d=json.loads(r[0]["data"])) if r else None


def seen(c):
    for p in notes(c):
        post(c, p["url"])


def calc(ch):
    with A.app.test_request_context():
        A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
        c = A.get_character(ch)
        items = A.load_items(ch)
        return {"str": next(a["score"] for a in c["calc"]["abilities"] if a["id"] == "str"), "dex": next(a["score"] for a in c["calc"]["abilities"] if a["id"] == "dex"), "ac": A.character_ac(c)["auto"],
                "imm": (c["calc"].get("fx") or {}).get("immune") or [], "atk": [w["name"] for w in A.char_attacks(items, c["calc"])],
                "use": [w["name"] for w in A.actor_options(f"pc:{ch}", cid)["weapons"]], "whole": json.dumps(c["calc"], ensure_ascii=False, sort_keys=True, default=str)}


def undo(mark):
    """Отменить последнюю запись Мастера, где есть mark."""
    e = q("SELECT id, text FROM log_entries WHERE campaign_id = ? AND gm_only = 1 AND undo != '' AND undone = 0 ORDER BY sort DESC, id DESC LIMIT 1", (cid,))
    ok(e and mark in e[0]["text"], f"последняя запись с отменой — {mark}: {e}")
    r = gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t}, headers=F)
    ok(r.status_code in (200, 302), f"отмена: {r.status_code}")


SECRET = ("ликантроп", "оборотен", "проклят")
before, before_el = calc(torin), calc(elara)

# ---------- числа видов: каждая строка книги ----------
from turntables import lycanthropy_data as D  # noqa: E402
want = {"wolf": ("str", 15, 1, 12), "bear": ("str", 19, 1, 14), "boar": ("str", 17, 1, 12), "rat": ("dex", 15, 0, 11), "tiger": ("str", 17, 0, 13)}
for k, v in want.items():
    p = D.BY_ID[k]
    ok((p["ab"], p["score"], p["ac"], p["dc"]) == v and p["immune"], f"вид {k}")
ok([D.beast_of("srd:" + i) for i in ("werewolf-hybrid", "loup-garou", "morgo-delwur", "wererat-rat", "weretiger-tiger", "wereboar-boar", "wereraven", "goblin")] == ["wolf", "wolf", "bear", "rat", "tiger", "boar", "raven", ""], "вид по существу")

# ---------- тайный спасбросок и скрытое проклятие ----------
ok("Кому грозит" in win("lyc") and "Волк-оборотень" in win("list:lyc"), "вкладка и список")
ok(post(pl, f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="now").status_code in (302, 403), "проклясть может только Мастер")
r = good(post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="wolf", hero=torin, how="ask", dc="12", src="Укус на мельнице"), "спасбросок")
ask = live(pl)["rolls"][0]
ok(not any(s in raw(pl).lower() for s in SECRET + ("мельниц", "волк")), "в окне игрока нет повода")
rid = int(r["go"].split(":")[1])
good(post(pl, ask["url"], die1="2"), "игрок ответил")
page = win(f"save:{rid}")
ok("ляжет скрыто" in page, "итог: проклятие ляжет скрыто")
good(post(gm, f"/campaign/{cid}/afflictions/save/{rid}", do="apply"), "проклятие легло")
a_ = aff()
ok(a_ and a_["stage"] == "hidden" and a_["key"] == "wolf" and not marks(torin), "скрыто, на герое нет метки")
ok(calc(torin)["whole"] == before["whole"], "скрытое проклятие не меняет ни одного числа")
for c, url in ((pl, f"/character/{torin}"), (pl, f"/campaign/{cid}/party"), (pl2, f"/character/{torin}"), (pl2, f"/campaign/{cid}/party"), (pl, f"/character/{torin}/print"), (gm, f"/character/{torin}/print")):
    h = c.get(url).get_data(as_text=True).lower()
    ok("волк-оборот" not in h and "укус на мельнице" not in h or c is gm and "print" not in url, f"тайна не видна: {url}")
ok("Волк-оборотень" in win(), "у Мастера карточка есть")
ok(post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="bear", hero=torin, how="now").status_code == 400 and "уже проклят" in win("lyc"), "второе проклятие не ложится")

# ---------- знаки ----------
aid = a_["id"]
ok(post(pl, f"/affliction/{aid}/lyc/signs", sign="dream").status_code in (302, 403), "знаки открывает Мастер")
ok(post(gm, f"/affliction/{aid}/lyc/signs").status_code == 400, "пустая форма — ошибка")
good(post(gm, f"/affliction/{aid}/lyc/signs", sign="dream", words="Снится лес."), "знак: сон")
n = notes(pl)
ok(n and n[0]["icon"] == "lyc" and "Снится лес" in n[0]["text"] and not any(s in json.dumps(n, ensure_ascii=False).lower() for s in SECRET), "игрок прочёл знак без названия")
ok(calc(torin)["whole"] == before["whole"], "сон чисел не меняет")
ok("Перемены в теле" in sheet(pl, torin) and "волк-оборот" not in sheet(pl, torin).lower(), "лист: перемены без названия")
ok("Перемены в теле" not in sheet(pl2, torin) and "Перемены в теле" not in party(pl2), "другой игрок знаков не видит")
good(post(gm, f"/affliction/{aid}/lyc/signs", sign=["dream", "steel", "sense"]), "сталь и чутьё")
c1 = calc(torin)
ok(any("кроме магического" in i for i in c1["imm"]) and "Волк" not in " ".join(c1["imm"]) and c1["str"] == before["str"], "невосприимчивость без названия, Сила прежняя")
from turntables import combat_rules as CR  # noqa: E402
d = CR.pc_defenses({"fx": {"immune": c1["imm"]}})
ok(d["imm"]["nonmagic"] >= CR.PHYS and not d["imm"]["all"] & CR.PHYS and d["imm"]["except"] == "silver", "магия и серебро ранят")
undo("знаки — ")
ok(aff()["d"]["signs"] == ["dream"] and calc(torin)["whole"] == before["whole"], "отмена знака вернула числа")

# ---------- раскрыть ----------
seen(pl)
good(post(gm, f"/affliction/{aid}/reveal", who=torin, tell_name="1", tell_does="1"), "раскрыто хозяину")
c2 = calc(torin)
ok(c2["str"] == max(before["str"], 15) and "Волк-оборотень" in sheet(pl, torin), "раскрытое действует целиком, название на листе")
ok("волк-оборот" not in sheet(pl2, torin).lower() and "волк-оборот" not in party(pl2).lower(), "другому игроку не сказано")
ok("Волк-оборотень" in pl.get(f"/character/{torin}/print").get_data(as_text=True), "печать: строка есть")

# ---------- облик: числа, оружие, снаряжение, управление ----------
ok(post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="goal").status_code == 400, "тайная цель не может быть пустой")
good(post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="goal", goal="Найди обидчика", gear="drop", see="all"), "превращение")
c3 = calc(torin)
eq = lambda i: json.loads(q("SELECT data FROM items WHERE id=?", (i,))[0]["data"])["equipped"]
ok("Укус" in c3["use"] and "Длинный меч" not in c3["use"] and "Когти" not in c3["use"], f"волком — укус, без меча: {c3['use']}")
ok(not eq(SWORD) and not eq(MAIL), "снаряжение спало")
ok(marks(torin)[0]["t"] == "Облик: волк" and marks(torin)[0].get("go") == "walk:=40", f"метка облика и скорость: {marks(torin)}")
ok("Найди обидчика" in sheet(pl, torin) and "Найди обидчика" not in sheet(pl2, torin) + party(pl2) + raw(pl2), "цель видит только хозяин")
ok("Облик: волк" in party(pl2), "облик видят все")
fx = q("SELECT data FROM fx_events WHERE kind = 'lyc-turn'")
ok(len(fx) == 1, "сцена одна")
one = [e["data"] for e in live(pl).get("fx", []) if e["kind"] == "lyc-turn"]
two = [e["data"] for e in live(pl2).get("fx", []) if e["kind"] == "lyc-turn"]
ok(one and one[0].get("mine") and one[0]["ctl"] == "goal" and two and "mine" not in two[0] and "ctl" not in two[0] and "o" not in two[0], f"у хозяина своя сцена: {one} {two}")
with A.app.test_request_context():
    A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
    ok(A.tv_hero(A.get_character(torin))["form"] == "волк", "телевизор: силуэт")
good(post(gm, f"/affliction/{aid}/lyc/form", do="man", wear="1"), "облик вернулся")
ok(eq(SWORD) and eq(MAIL) and calc(torin)["whole"] == c2["whole"] and not marks(torin)[0].get("go"), "утром всё как было")
good(post(gm, f"/affliction/{aid}/lyc/form", form="hybrid", lead="gm", see="all"), "гибрид")
c4 = calc(torin)
ok({"Укус", "Когти", "Длинный меч"} <= set(c4["use"]) and c4["ac"] == c2["ac"] + 1, f"гибрид: оружие, когти, КД +1: {c4['ac']} {c2['ac']}")
ok(pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").status_code == 403 and gm.get(f"/campaign/{cid}/action?actor=pc:{torin}").status_code == 200, "героя ведёт Мастер: действие игроку закрыто")
undo("гибрид")
ok(aff()["d"].get("form", "man") == "man" and pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").status_code == 200, "отмена вернула облик и управление")
seen(pl)

# ---------- смерть ----------
good(post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="self", see="all"), "снова волк")
with A.app.test_request_context():
    A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
    st = A.load_char_state(torin)
    st["hp"] = 0
    A.save_char_state(torin, st); A.get_db().commit()
ok(aff()["d"]["form"] == "beast", "при 0 хитов облик держится")
with A.app.test_request_context():
    A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
    st = A.load_char_state(torin)
    st["death"]["f"] = 3
    A.save_char_state(torin, st); A.get_db().commit()
ok(aff()["d"]["form"] == "man" and aff()["stage"] == "known", "погибший — в истинном облике, проклятие осталось")
with A.app.test_request_context():
    A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
    st = A.load_char_state(torin)
    st["hp"], st["death"] = None, {"s": 0, "f": 0}
    A.save_char_state(torin, st); A.get_db().commit()

x("UPDATE characters SET status = 'alive' WHERE id = ?", (torin,))

# ---------- выбор ----------
ok(post(pl, f"/affliction/{aid}/lyc/shift", form="beast").status_code == 403, "сам облик менять ещё нельзя")
good(post(gm, f"/affliction/{aid}/lyc/pact", do="ask", words="Кто ты?"), "вопрос игроку")
w = [p for p in live(pl)["prompts"] if p["type"] == "lycask"]
ok(w and w[0]["text"] == "Кто ты?" and not [p for p in live(pl2)["prompts"] if p["type"] == "lycask"], "вопрос только хозяину")
ok(post(pl2, w[0]["url"], pick="accept").status_code == 403, "чужой ответить не может")
good(post(pl, w[0]["url"], pick="accept"), "ответ")
ok("проклятие принято" in party() and not aff()["d"].get("stance"), "решает Мастер: пока ничего не изменилось")
good(post(gm, f"/affliction/{aid}/lyc/pact", stance="accept", lead="self", will="1"), "принято")
good(post(pl, f"/affliction/{aid}/lyc/shift", form="hybrid"), "сам стал гибридом")
ok(aff()["d"]["form"] == "hybrid" and aff()["d"]["by"] == "will", "по своей воле")
ok(post(pl2, f"/affliction/{aid}/lyc/shift", form="man").status_code == 403, "чужим обликом не управляют")
good(post(pl, f"/affliction/{aid}/lyc/shift", form="man"), "и обратно")

# ---------- луна ----------
ok("Луна не задана" not in party(), "принявшего луна не касается")
good(post(gm, f"/affliction/{aid}/lyc/pact", stance="fight"), "сопротивляется")
ok("Луна не задана" in party(), "полоса зовёт задать луну")
ok("moon-now" not in pl.get(f"/campaign/{cid}/calendar").get_data(as_text=True), "без луны календарь прежний")
ok(post(pl, f"/campaign/{cid}/moon", left="3", cycle="30").status_code in (302, 403), "луну задаёт Мастер")
ok(post(gm, f"/campaign/{cid}/moon", left="30", cycle="30").status_code == 400, "дальше круга нельзя")
good(post(gm, f"/campaign/{cid}/moon", left="3", cycle="30", warn="3", nights="1", name="Селуна"), "луна задана")
ok("moon-now" in pl.get(f"/campaign/{cid}/calendar").get_data(as_text=True), "фазу видят игроки")
ok("Полнолуние через 3 дня" in party() and "Полнолуние через 3 дня" not in party(pl), "предупреждение Мастеру")
good(post(gm, f"/campaign/{cid}/moon/seen"), "понятно")
ok("Полнолуние через 3 дня" not in party(), "больше не напоминает")
clock(103 * DAY + 17 * 60)
ok("Торин: полнолуние" not in party(), "до заката рано")
clock(103 * DAY + 20 * 60)
ok("Торин: полнолуние" in party() and "Торин: полнолуние" not in party(pl) + party(pl2) + raw(pl), "ночь: полоса только у Мастера")
good(post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="gm", see="all", by="moon"), "полнолуние")
ok("Торин: полнолуние" not in party() and "луна ушла" not in party(), "решено, идёт ночь")
clock(104 * DAY + 7 * 60)
ok("Торин: луна ушла" in party(), "рассвет")
clock(103 * DAY + 22 * 60)
ok("Торин: луна ушла" not in party(), "часы назад — полоса ушла")
clock(104 * DAY + 7 * 60)
good(post(gm, f"/affliction/{aid}/lyc/form", do="man"), "вернулся")
clock(134 * DAY + 12 * 60)
ok("полнолуние прошло" in party(), "часы перескочили ночь — полоса задним числом")
snap0 = raw(pl2)
good(post(gm, f"/affliction/{aid}/lyc/form", form="beast", see="night", by="moon"), "ночь без памяти")
ok(aff()["d"].get("form") == "man" and "Рассказать сон" in party(), "облик не менялся, Мастеру — рассказать сон")
seen(pl)
ok(not notes(pl) and "без памяти" not in party(pl) + raw(pl) + sheet(pl, torin), "игрок ничего не узнал")
good(post(gm, f"/affliction/{aid}/lyc/form", do="dawn"), "промолчать")

# ---------- лечение ----------
def cast(sid, target, actor=None):
    """Заклинание как его накладывает сайт."""
    with A.app.test_request_context():
        A.g.user = dict(A.get_db().execute("SELECT * FROM users WHERE username = 'gm'").fetchone())
        snap, pub, gmn = A.Snapshot(), [], []
        st, ctx, save, _, name, _ = A.subject_by_key(f"pc:{target}", cid, snap)
        A.cure_magic(cid, f"pc:{target}", st, name, ("lyc",), pub, gmn, snap, by=f"pc:{elara}", who="«Снятие проклятия»", every=True, spell=sid)
        save(); A.get_db().commit()
        return " ".join(pub), " ".join(gmn)


healthy = cast("remove-curse", elara)[0].replace("Элара", "*")
good(post(gm, f"/affliction/{aid}/lyc/form", form="beast", lead="gm", gear="drop", see="all"), "облик перед лечением")
pub, _ = cast("remove-curse", torin)
ok(aff()["stage"] == "cured" and aff()["d"]["form"] == "man" and eq(SWORD) and not marks(torin), "снято: облик и вещи вернулись")
ok(calc(torin)["whole"] == before["whole"] and calc(elara)["whole"] == before_el["whole"], "числа ровно прежние")
ok(pl.get(f"/campaign/{cid}/action?actor=pc:{torin}").status_code == 200, "управление у игрока")
# тайное: ответ тот же, что у здорового; врождённое не поддаётся
seen(pl)
good(post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="tiger", hero=torin, how="now"), "снова можно проклясть")
ok(cast("remove-curse", torin)[0].replace("Торин", "*") == healthy and aff()["stage"] == "cured", "ответ магии не выдаёт тайну")
ok("тайное проклятие снято" in party() and not notes(pl), "Мастеру — полоса, игроку ничего")
good(post(gm, f"/campaign/{cid}/afflictions/lyc", lyc="bear", hero=torin, how="born"), "врождённое")
p_, g_ = cast("remove-curse", torin)
ok(aff()["stage"] == "hidden" and p_.replace("Торин", "*") == healthy and "не поддаётся" in g_, "врождённое устояло, знает только Мастер")
cast("wish", torin)
ok(aff()["stage"] == "cured", "«Исполнение желаний» снимает")

# ---------- свой вид ----------
r = good(post(gm, f"/campaign/{cid}/afflictions/lyc-own", name="Лис-оборотень", beast="лис", ab="dex", score="16", ac="1", dc="13", walk="50", atk1="Укус", dice1="1к6", dt1="колющий", in1="both", immune="1", keen="smell", dark="all", do="curse"), "свой вид")
key = r["go"].split(":")[1]
ok("Лис-оборотень" in win("list:lyc") and "лис" in win("own-lyc:" + key[4:]), "свой вид в списке и в форме")
good(post(gm, f"/campaign/{cid}/afflictions/lyc", lyc=key, hero=elara, how="now"), "проклясть своим видом")
el = aff(elara)
good(post(gm, f"/affliction/{el['id']}/lyc/form", form="beast", lead="self", see="all"), "тайное проклятие, облик на виду")
c5 = calc(elara)
ok(c5["dex"] == 16 and "Укус" in c5["use"] and marks(elara)[0]["go"] == "walk:=50", "числа своего вида")
ok("Лис-оборотень" not in sheet(pl2, elara) + party(pl) + raw(pl) + raw(pl2) and "Облик: лис" in party(pl), "облик виден, название — нет")
good(post(gm, f"/campaign/{cid}/afflictions/lyc-own", own=key[4:], do="drop"), "вид удалён")
ok(calc(elara)["dex"] == 16, "проклятый держит свои числа и без справочника")
print("ALL OK")
