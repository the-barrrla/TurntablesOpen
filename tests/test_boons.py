"""Дары (turntables/boons.py): все дары книги с числами, выдача, трата, срок, выбор, отмена, права, утечки."""
import json

from common import *
import seed
from vtt_util import tv_client
from turntables import boons, boons_data as B, dnd_data as D, inventory as I, lss_skills as LS

gm, cid = seed.gm, seed.cid
pl, pl2, out = client("pl"), client("pl2"), client("stranger")
tv = tv_client(gm, "tvshow")
x("INSERT OR IGNORE INTO campaign_members VALUES (?, (SELECT id FROM users WHERE username='tvshow'))", (cid,))
H = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
T, E = H["Торин"], H["Элара"]


def text(r):
    j = r.get_json(silent=True)
    return json.dumps(j, ensure_ascii=False) if j is not None else r.get_data(as_text=True)


def act(what, code=200, c=gm, **body):
    r = c.post(f"/campaign/{cid}/boons/act", data={"csrf_token": c.t, "act": what, "body": json.dumps(body, ensure_ascii=False)}, headers={"X-Requested-With": "fetch"})
    assert r.status_code == code, (what, r.status_code, text(r)[:300])
    return r.get_json(silent=True)


def last():
    return q("SELECT id FROM boons ORDER BY id DESC LIMIT 1")[0]["id"]


def give(key, hero=T, **kw):
    act("give", key=key, heroes=[hero], **kw)
    return last()


def sheet(chid):
    with A.app.test_request_context():
        ch = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (chid,)).fetchone())
        items = A.load_items(chid)
        st = A.load_char_state(chid)
        ctx = A.char_ctx(ch)
        A.tracker.sync_resources(st, ctx)
        return {"ch": ch, "calc": ch["calc"], "items": items, "st": st, "ac": I.armor_class(items, ch["calc"], st)[0], "hp": A.tracker.max_hp(st, ctx)}


def numbers(chid):
    """Всё, что считает лист, одной строкой: для «ровно как было»."""
    s = sheet(chid)
    return json.dumps([s["calc"], s["ac"], s["hp"], [(i["summary"], i["data"]) for i in s["items"]], [r for r in s["st"]["resources"] if not boons.is_boon(r["key"])]], ensure_ascii=False, default=str, sort_keys=True)


def undo():
    resp = gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
    assert resp.status_code in (200, 302), text(resp)[:200]


def setdata(chid, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (chid,))[0]["data"])
    d.update(kw)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), chid))


def score(s, ab):
    return next(a["score"] for a in s["calc"]["abilities"] if a["id"] == ab)


def save(s, ab):
    return next(v["bonus_n"] for v in s["calc"]["saves"] if v["id"] == ab)


def res(s, bid):
    """Счётчик дара: из трекера, а до первой траты — полный, по правилу дара."""
    got = next(({"cur": n, "max": n} for k, _n, n, _r in D.resource_presets(s["ch"]["data"], s["calc"]) if k == f"boon_{bid}"), None)
    return next((r for r in s["st"]["resources"] if r["key"] == f"boon_{bid}"), got)


def way(s, name, bid):
    sp = next((sp for sp in s["calc"]["spells"] if sp["name"] == name), None)
    return sp and [w for w in sp["ways"] if w.get("res") == f"boon_{bid}" or w["id"] in ("free", f"slot:boon_{bid}")]


# ---------- книга ----------
kinds = {k: [b for b in B.BOOK if b["kind"] == k] for k in B.KINDS}
ok([len(kinds[k]) for k in ("charm", "blessing", "epic")] == [7, 7, 28], "в книге 7 чар, 7 благословений, 26 эпических даров и 2 замены")
ok(len(B.BY) == 42 and all(b["name"] and b["line"] and b["text"] for b in B.BOOK), "у каждого есть имя, строка и правило")
icons = open(os.path.join(A.app.static_folder, "icons.svg"), encoding="utf-8").read()
miss = {i for i in [b["icon"] for b in B.BOOK] + list(boons.OWN_ICONS) + list(B.GIVER_ICON.values()) if f'id="{i}"' not in icons}
ok(not miss, f"все значки есть в наборе: {miss}")

# ---------- числа каждого дара ----------
setdata(T, level=20)
setdata(E, level=20, spell_ids=["magic-missile", "fireball", "shield"], prepared_ids=["magic-missile", "fireball", "shield"])
base_t, base_e = numbers(T), numbers(E)
t0, e0 = sheet(T), sheet(E)
for b in B.BOOK:
    if not b.get("pick"):
        i = give(b["key"], T)
        s = sheet(T)
        ok([g_["name"] for g_ in s["ch"]["data"]["boons"]] == [b["name"]], f"{b['name']}: на листе")
        r = res(s, i)
        ok((r["cur"], r["max"]) == (b["uses"][0], b["uses"][0]) if b.get("uses") else r is None, f"{b['name']}: счётчик по книге")
        act("take", id=i)
        ok(numbers(T) == base_t, f"{b['name']}: забрали, числа прежние")


def with_(key, fn, hero=T, **kw):
    i = give(key, hero, **kw)
    s = sheet(hero)
    fn(s, i)
    act("take", id=i)


con, wis = score(t0, "con"), score(t0, "wis")
with_("health", lambda s, i: ok(score(s, "con") == min(22, con + 2) and save(s, "con") > save(t0, "con") - 1 and s["hp"] >= t0["hp"], "здоровье: Телосложение +2"))
with_("understanding", lambda s, i: ok(score(s, "wis") == wis + 2, "понимание: Мудрость +2"))
with_("protection", lambda s, i: ok(s["ac"] == t0["ac"] + 1 and all(save(s, a) == save(t0, a) + 1 for a, _ in B.AB), "защита: +1 к КД и каждому спасброску"))
with_("fortitude", lambda s, i: ok(s["hp"] == t0["hp"] + 40, "стойкость: +40 хитов"))
setdata(T, hp_max="100")
with_("fortitude", lambda s, i: ok(s["hp"] == 140, "стойкость: +40 и к вписанному вручную"))
setdata(T, hp_max="")
with_("speed", lambda s, i: ok(s["calc"]["speed"] == t0["calc"]["speed"] + 30, "скорость: +30 футов"))
with_("skill", lambda s, i: ok(all(k["prof"] for k in s["calc"]["skills"]) and not all(k["prof"] for k in t0["calc"]["skills"]), "все навыки"))
with_("truesight", lambda s, i: ok("Истинное зрение 60" in boons.senses(s["calc"]), "истинное зрение"))
with_("storm", lambda s, i: ok("звук, электричество" in str(s["calc"]["fx"]["immune"]) and way(s, "Волна грома", i) and s["calc"]["race_spells"]["thunderwave"]["dc"] == 15, "буря: иммунитет и «Волна грома» Сл 15"))
with_("fire", lambda s, i: ok("огонь" in str(s["calc"]["fx"]["immune"]) and way(s, "Огненные ладони", i), "огонь: иммунитет и «Огненные ладони»"))
with_("perfect_health", lambda s, i: ok("болезни" in str(s["calc"]["fx"]["immune"]) and "sv:con" in s["calc"]["fx"]["adv"], "идеальное здоровье"))
with_("resilience", lambda s, i: ok("немагический" in str(s["calc"]["fx"]["resist"]), "сопротивление оружию"))
with_("irresistible", lambda s, i: ok(s["calc"]["fx"]["pierce"][0]["when"] == "*", "урон сквозь сопротивления"))
with_("undetect", lambda s, i: ok("sk:stealth" in s["calc"]["fx"]["check_add"], "необнаружение: +10 к Скрытности"))
with_("recovery", lambda s, i: ok(next(a for a in s["calc"]["fx"]["act"] if a["effect"] == "heal")["dice"] == str(s["hp"] // 2), "восстановление: половина максимума"))
with_("dimension", lambda s, i: ok(way(s, "Туманный шаг", i), "«Туманный шаг» за применение"))
with_("darkvision", lambda s, i: ok(way(s, "Тёмное зрение", i), "чары тёмного зрения: заклинание за применение"))
with_("animals", lambda s, i: ok(way(s, "Призыв животных", i), "чары призыва животных"))
with_("restoration", lambda s, i: ok([w["n"] for n in ("Высшее восстановление", "Малое восстановление") for w in way(s, n, i)] == [4, 2], "восстановление: 4 и 2 заряда"))
from turntables import multiclass as MC
i = give("high_magic", E); s = sheet(E)
ok(MC.slots(s["calc"])[0][8] == MC.slots(e0["calc"])[0][8] + 1 == 2, "высшая магия: ещё ячейка 9 круга")
act("take", id=i)
i = give("recall", E); s = sheet(E)
ok(way(s, "Волшебная стрела", i) and way(s, "Огненный шар", i), "восстановление заклинаний: любое подготовленное без ячейки")
act("take", id=i)
i = give("quick", E, pick={"spell": "magic-missile"}); s = sheet(E)
ok([w["econ"] for w in way(s, "Волшебная стрела", i)] == ["bonus"] and not way(s, "Огненный шар", i), "быстрое заклинание: одно, бонусным действием")
act("take", id=i)
act("give", 409, key="quick", heroes=[E], pick={"spell": "shield"})
i = give("mastery", T, pick={"spell": "magic-missile"}); s = sheet(T)
ok(way(s, "Волшебная стрела", i), "усвоенное заклинание: без ячейки, и у воина")
act("take", id=i)
i = give("asi", T, pick={"ab1": "str", "ab2": "str"}); s = sheet(T)
ok(score(s, "str") == score(t0, "str") + 2, "улучшение: +2 к одной")
j = give("asi", T, pick={"ab1": "str", "ab2": "dex"}); s = sheet(T)
ok(score(s, "str") == score(t0, "str") + 3 and score(s, "dex") == score(t0, "dex") + 1, "улучшение второй раз: +1 к двум, складывается")
act("take", id=i); act("take", id=j)
i = give("feat", T, pick={"feat": "alert"}); s = sheet(T)
ok("alert" in [f["id"] for f in s["calc"]["feats"]] and s["calc"]["initiative"] != t0["calc"]["initiative"], "черта от дара считается")
act("take", id=i)
i = give("feat", T, pick={"feat": "durable", "ab": "con"}); s = sheet(T)
ok(score(s, "con") == con + 1, "черта с +1 к характеристике")
act("take", id=i)
i = give("planar", T, pick={"plane": "План огня"}); s = sheet(T)
ok("План огня" in str(way(s, "Уход в иной мир", i)), "планы: выбранный план в способе")
act("take", id=i)
ok(numbers(T) == base_t and numbers(E) == base_e, "все дары забраны: оба героя ровно прежние")

# ---------- оружие ----------
x("INSERT INTO items (owner_id, name, kind, qty, data, created_at) VALUES (?, 'Длинный меч', 'weapon', 1, ?, ?)", (T, json.dumps(dict(I.WEAPONS["longsword"], base="longsword", equipped=True), ensure_ascii=False), A.now()))
it = q("SELECT id FROM items WHERE owner_id=?", (T,))[0]["id"]
arm = numbers(T)


def hit():
    s = sheet(T)
    w = next(i for i in s["items"] if i["id"] == it)
    return I.weapon_attack(w, s["calc"]), w


a0, w0 = hit()
i = give("weapon", T, pick={"item": str(it)})
a1, w1 = hit()
ok(A.combat_rules.to_int(a1["to_hit"]) == A.combat_rules.to_int(a0["to_hit"]) + 1 and w1["data"]["daily"][0]["mag"] == 1, "благословение оружия: +1 к атаке, магическое")
ok("daily" not in json.loads(q("SELECT data FROM items WHERE id=?", (it,))[0]["data"]), "в базу метка не пишется")
act("take", id=i)
ok(numbers(T) == arm, "забрали: меч прежний")
i = give("slaying", T, pick={"item": str(it), "foe": "dragon"}, term_kind="days", term_days=9)
from turntables import magic_items as MI
ok(any(h["name"] == "Урон дракону" for h in MI.charge_hits(hit()[1]["data"])), "чары убийцы: добавка по драконам")
act("take", id=i)

# ---------- трата чар ----------
i = give("darkvision", T)
snap = numbers(T)


def spend(n=1, chid=T):
    with A.app.test_request_context():
        ch = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (chid,)).fetchone())
        st, ctx, sn = A.load_char_state(chid), A.char_ctx(ch), A.Snapshot().char(chid)
        said, err = A.spend_resource(st, ctx, f"boon_{last()}", n)
        assert not err, err
        A.save_char_state(chid, st)
        A.log_event(cid, "трата", undo=sn.dump())
        A.get_db().commit()


spend(); ok(res(sheet(T), i)["cur"] == 2, "чары тратятся по одному")
spend(); spend()
s = sheet(T)
ok("boons" not in s["ch"]["data"] and not way(s, "Тёмное зрение", i), "третье применение: чары исчезли")
ok("Чары тёмного зрения" not in text(pl.get(f"/character/{T}")).split('id="boons"')[-1][:3000] or 'id="boons"' not in text(pl.get(f"/character/{T}")), "на листе раздела нет")
ok(q("SELECT text FROM log_entries WHERE text LIKE '%последнее применение%'"), "в журнале: последнее применение")
undo(); ok(res(sheet(T), i)["cur"] == 1, "отмена последней траты возвращает чары")
act("refill", id=i); ok(res(sheet(T), i)["cur"] == 3, "Мастер вернул применения")
undo(); ok(res(sheet(T), i)["cur"] == 1, "и это отменяется")
act("take", id=i); undo(); ok(res(sheet(T), i)["cur"] == 1, "отмена отнятия: дар с тем же остатком")
act("take", id=i)
b4 = numbers(T); i = give("protection", T); undo()
ok(numbers(T) == b4 and not q("SELECT 1 FROM boons WHERE id=?", (i,)), "отмена выдачи: дара нет, числа прежние")

# ---------- две одинаковых ----------
i = give("protection", T)
act("give", 409, key="protection", heroes=[T])
j = give("darkvision", T); k = give("darkvision", T)
ok(res(sheet(T), j)["cur"] == res(sheet(T), k)["cur"] == 3, "двое одинаковых чар: у каждых свой счёт")
for n in (i, j, k): act("take", id=n)

# ---------- срок ----------
def clock(minutes):
    with A.app.test_request_context():
        old = A.get_campaign(cid)["world_time"]
        A.get_db().execute("UPDATE campaigns SET world_time=? WHERE id=?", (minutes, cid))
        A.world_time_moved(cid, old, minutes)
        A.get_db().commit()


x("UPDATE campaigns SET world_time=NULL WHERE id=?", (cid,))
i = give("feather", T, term_kind="days", term_days=10)
ok(q("SELECT until FROM boons WHERE id=?", (i,))[0]["until"] is None, "часов мира нет: срок ждёт")
clock(1000); ok(q("SELECT until FROM boons WHERE id=?", (i,))[0]["until"] == 1000 + 14400, "часы пошли: отсчёт начался")
clock(15399); ok("boons" in sheet(T)["ch"]["data"], "за минуту до конца действует")
clock(15400); ok("boons" not in sheet(T)["ch"]["data"], "срок вышел")
clock(15000); ok("boons" in sheet(T)["ch"]["data"], "часы назад: снова действует")
act("take", id=i)
i = give("valhalla", T); spend(); clock(15000 + 10079); ok(res(sheet(T), i)["cur"] == 0, "Валгалла: неделя не прошла")
clock(15000 + 10080); ok(res(sheet(T), i)["cur"] == 1, "Валгалла: через 7 дней готова")
act("take", id=i)

# ---------- выбор игрока ----------
i = give("weapon", T)
page = text(pl.get(f"/character/{T}"))
ok('id="boons"' in page and "Благословение улучшения оружия" in page, "игрок видит дар и выбор")


def pick(c, bid, code=200, **body):
    r = c.post(f"/boon/{bid}/pick", data={"csrf_token": c.t, "body": json.dumps(body)})
    ok(r.status_code == code, f"выбор: {code}, пришло {r.status_code}")


pick(pl2, i, 404, item=str(it)); pick(pl, i, 409, item="999999"); pick(pl, i, item=str(it)); pick(pl, i, 409, item=str(it)); pick(gm, i, item=str(it))
act("take", id=i)

# ---------- права и утечки ----------
for c in (pl, out, tv):
    ok(c.get(f"/campaign/{cid}/boons").status_code != 200, "справочник только у Мастера")
    r = c.post(f"/campaign/{cid}/boons/act", data={"csrf_token": c.t, "act": "give", "body": json.dumps({"key": "protection", "heroes": [T]})})
    ok(r.status_code in (302, 403, 404), "выдать может только Мастер")
ver = lambda: q("SELECT live_version FROM campaigns WHERE id=?", (cid,))[0]["live_version"]  # noqa: E731
v, n_ev = ver(), len(q("SELECT id FROM log_entries WHERE gm_only=0"))
x("DELETE FROM toasts")          # «дар забрали» из проверок выше: не про заготовку
act("prepare", key="immortality", heroes=[T], giver="Тайный покровитель", why="секретная причина", tv=1)
d = last()
ok(ver() == v and len(q("SELECT id FROM log_entries WHERE gm_only=0")) == n_ev, "заготовка: ни версии, ни строки в журнале")
SECRETS = ("Тайный покровитель", "секретная причина", "Дар бессмертия")
URLS = ("/live", f"/character/{T}", f"/campaign/{cid}/party", f"/campaign/{cid}/log", f"/character/{T}/print", "/")
gm_page = text(gm.get(f"/campaign/{cid}/boons"))
ok(all(w in gm_page for w in SECRETS), "у Мастера заготовка видна")


def leaks(words_, who=(pl, pl2, tv)):
    bad = [(w, u) for c in who for u in URLS + ("/tv/state", f"/tv?c={cid}") for r in [c.get(u)] if r.status_code == 200 for w in words_ if w in text(r)]
    ok(not bad, f"не утекло: {bad}")


leaks(SECRETS)
ok(pl.post(f"/boon/{d}/pick", data={"csrf_token": pl.t, "body": "{}"}).status_code == 404 and pl.post(f"/boon/{d}/seen", data={"csrf_token": pl.t}).status_code == 404, "заготовку игрок не отличит от несуществующей")
act("deliver", id=d); i = last()
ok(i != d and any(z["id"] == i for z in pl.get("/live").get_json()["boons"]) and not pl2.get("/live").get_json()["boons"], "вручили: сцена у своего игрока, чужому нет")
ok("Дар бессмертия" in text(pl.get(f"/character/{T}")), "дар на листе")
tvd = tv.get("/tv/state").get_json()
ok(tvd["boon"] and tvd["boon"]["heroes"] == ["Торин"], "на телевизоре общая сцена")
pl.post(f"/boon/{i}/seen", data={"csrf_token": pl.t})
ok(not pl.get("/live").get_json()["boons"], "просмотренная сцена не повторяется")
undo()
ok(q("SELECT status FROM boons WHERE id=?", (d,))[0]["status"] == "draft" and not q("SELECT 1 FROM boons WHERE id=?", (i,)), "отмена вручения: снова заготовка")
act("drop", id=d)
v = ver()
act("give", key="immortality", heroes=[T], giver="Тайный покровитель", why="секретная причина", secret=1, tv=1); i = last()
ok(ver() == v, "тайный дар не меняет версию"); leaks(SECRETS, (pl2, tv))
ok("Дар бессмертия" in text(pl.get(f"/character/{T}")) and "Дар бессмертия" in text(gm.get(f"/campaign/{cid}/log")), "владелец и Мастер знают")
act("tv", 409, id=i); act("take", id=i)

# ---------- лист, печать, LSS, правка ----------
clean = q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]
i = give("protection", T, giver="Храм Рассвета", why="спас город")
for u in (f"/character/{T}", f"/character/{T}/print"):
    ok("Благословение защиты" in text(pl.get(u)), f"дар на странице {u}")
with A.app.test_request_context():
    ch = A.character_info(A.get_db().execute("SELECT * FROM characters WHERE id=?", (T,)).fetchone())
    ok(any(r[0] == "Благословение защиты" for r in boons.sheet_rows(ch)), "в строках листа и LSS")
    A.get_db().execute("UPDATE characters SET data=? WHERE id=?", (json.dumps(ch["data"], ensure_ascii=False), T)); A.get_db().commit()
ok("boons" not in json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]), "сохранили лист: дары в него не записались")
setdata(T, boons=[{"id": 999, "key": "fortitude", "name": "Подделка", "kind": "epic", "pick": {}, "spec": {}}])
ok("boons" not in json.loads(q("SELECT data FROM characters WHERE id=?", (T,))[0]["data"]) and sheet(T)["hp"] < t0["hp"] + 40, "подделанный дар в листе не работает")
act("take", id=i)

# ---------- свой дар ----------
act("own_save", 409, name="", kind="blessing", parts=[])
act("own_save", 409, name="Пустой", kind="charm", parts=[{"k": "spell", "sp": "fireball", "n": 1}])
act("own_save", name="Поцелуй реки", kind="blessing", icon="u-water", uses=2, reset="long", text="Вода расступается.",
    parts=[{"k": "ab", "ab": "wis", "n": 1, "cap": 20}, {"k": "ac", "n": 2}, {"k": "save", "ab": "dex", "n": 3}, {"k": "hp", "n": 10}, {"k": "speed", "n": 10},
           {"k": "def", "w": "resist", "dt": "cold"}, {"k": "sense", "w": "blind", "n": 30}, {"k": "skill", "sk": "nature", "w": "prof"}, {"k": "adv", "ab": "*"},
           {"k": "spell", "sp": "fireball", "n": 1}, {"k": "die", "die": "к6", "w": "atk"}, {"k": "heal", "n": 15, "econ": "bonus"}])
own = q("SELECT id FROM boon_book ORDER BY id DESC LIMIT 1")[0]["id"]
b4 = numbers(T); t1 = sheet(T)
i = give(f"own:{own}", T); s = sheet(T)
ok(s["ac"] == t1["ac"] + 2 and s["hp"] == t1["hp"] + 10 and s["calc"]["speed"] == t1["calc"]["speed"] + 10 and save(s, "dex") == save(t1, "dex") + 3, "свой дар: КД, хиты, скорость, спасбросок")
ok(way(s, "Огненный шар", i) and res(s, i)["max"] == 2 and "холод" in str(s["calc"]["fx"]["resist"]) and "Слепое" in boons.senses(s["calc"]), "свой дар: заклинание, счётчик, защита, чувство")
act("own_save", id=own, name="Другое имя", kind="blessing", parts=[{"k": "ac", "n": 1}]); ok(sheet(T)["ac"] == s["ac"], "правка справочника не меняет вручённое")
act("own_del", id=own); ok(sheet(T)["ac"] == s["ac"], "удалили из справочника: вручённое осталось")
act("take", id=i); ok(numbers(T) == b4, "свой дар забрали: числа прежние")
print("ALL OK")
