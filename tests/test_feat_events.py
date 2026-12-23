"""Черты дополнительных книг в живом бою: что сайт делает сам, без напоминания."""
import json

from common import *
import seed  # noqa: F401

AB = {"str": 16, "dex": 14, "con": 14, "int": 14, "wis": 16, "cha": 16}
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gob = 0


def battle(enemy="Гоблин", n=1):
    """Новый бой: Торин, Элара и враг; инициатива ещё не вписана."""
    global gob
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                             "enemies": json.dumps([{"enemy_pick": enemy, "enemy_count": str(n), "hp_mode": "std"}])})
    gob = q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")[0]["id"]


def initiative(**who):
    """Инициатива: по умолчанию Торин, Элара, враги."""
    rows = q("SELECT id, kind, ref_id FROM combatants ORDER BY id")
    order = {r["id"]: who.get(f"r{r['id']}", 20 - i) for i, r in enumerate(rows)}
    gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{k}": str(v) for k, v in order.items()}, csrf_token=gm.t))


st = lambda ch: json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])      # noqa: E731
hp = lambda ch: st(ch).get("hp")      # noqa: E731
res = lambda ch, k: next((r["cur"] for r in st(ch).get("resources") or [] if r["key"] == k), None)      # noqa: E731
foe = lambda: json.loads(q("SELECT state FROM combatants WHERE id=?", (gob,))[0]["state"] or "{}")      # noqa: E731
foe_hp = lambda: q("SELECT hp FROM combatants WHERE id=?", (gob,))[0]["hp"]      # noqa: E731
last = lambda n=6: " | ".join(r["text"] for r in q("SELECT text FROM log_entries ORDER BY id DESC LIMIT ?", (n,)))      # noqa: E731
prompts = lambda c, *types: [p for p in c.get("/live").get_json()["prompts"] if p["type"] in types]      # noqa: E731
gsaves = lambda: [(r["id"], json.loads(r["data"])) for r in q("SELECT id, data FROM group_saves WHERE status='open' ORDER BY id")]      # noqa: E731
nxt = lambda: gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})      # noqa: E731
apply_ = lambda g, **kw: gm.post(f"/gsave/{g}/gm", data=dict({"csrf_token": gm.t, "action": "apply"}, **kw))      # noqa: E731
answer = lambda c, p, choice, **kw: c.post(p["url"], data=dict({"csrf_token": c.t, "choice": choice}, **kw), headers={"X-Requested-With": "fetch"}).get_json()      # noqa: E731


def become(ch, cls, sub="", lvl=5, state=None, **kw):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update(dict({"race": "human", "subrace": "standard", "class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "react_off": [], "feats": [],
                   "spell_ids": [], "prepared_ids": [], "choices": {}}, **kw))
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    x("INSERT OR IGNORE INTO character_state (character_id, data, updated_at) VALUES (?, '{}', '')", (ch,))
    x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(dict({"hp": 30}, **(state or {})), ensure_ascii=False), ch))
    fresh()


def fresh():
    x("UPDATE group_saves SET status='cancelled' WHERE status='open'")
    x("UPDATE reaction_asks SET status='skipped' WHERE status='wait'")
    x("UPDATE combatants SET econ='{}'")
    A._PROBLEM_CACHE.clear()


def counter(key, name, cur, mx, reset="long"):
    return {"resources": [{"key": key, "name": name, "cur": cur, "max": mx, "reset": reset}]}


def act(c, who, page=False, **kw):
    """Действие из окна; page — вернуть страницу, на которую сайт отправил (там видно, почему не вышло)."""
    r = c.post(f"/campaign/{cid}/action", data=dict({"csrf_token": c.t, "actor": who, "econ": "action", "effect": "none"}, **kw), follow_redirects=page)
    return r.get_data(as_text=True) if page else r


def roll(c, who, target, src, d1, **kw):
    return c.post(f"/campaign/{cid}/attack/roll", data=dict({"csrf_token": c.t, "actor": who, "target": target, "src": src, "d1": str(d1)}, **kw)).get_json()


def sel_of(who, name):
    """Адрес атаки по названию: «src-weapon=x0»."""
    with A.app.test_request_context():
        return next(s["sel"] for s in A.attack_sources(who, cid) if s["name"] == name)


def plain(page):
    """Страница с раскрытыми \\uXXXX: русские слова в data-атрибутах закодированы."""
    return A.re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), page)


def undo():
    gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})


T, E = f"pc:{torin}", f"pc:{elara}"

# ================================================================ «Второй шанс»: счётчик возвращает и бросок инициативы
become(torin, "rogue", race="halfling", subrace="lightfoot", feats=["second_chance"], state=counter("second_chance", "Второй шанс", 0, 1, "short"))
battle()
ok(res(torin, "second_chance") == 0, "бой начался, инициативы ещё нет — счётчик пуст")
initiative()
ok(res(torin, "second_chance") == 1 and "снова есть «Второй шанс»" in last(2), f"вписали инициативу — снова готов: {last(2)}")
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(dict({"hp": 30}, **counter("second_chance", "Второй шанс", 0, 1, "short"))), torin))
rid = q("SELECT id FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["id"]
initiative(**{f"r{rid}": 3})
ok(res(torin, "second_chance") == 0, "поправка инициативы посреди боя счётчик не возвращает")
x("UPDATE combatants SET initiative=NULL")
initiative()
undo()
ok(res(torin, "second_chance") == 0, "«Отменить» убирает и инициативу, и вернувшийся счётчик")

# ================================================================ «Бросок камня»: атака сама тратит бросок
become(torin, "fighter", race="human", feats=["keenness_of_the_stone_giant"], choices={"feat_ab": {}}, state=counter("stone_throw", "Бросок камня", 1, 3))
battle()
initiative()
stone = sel_of(T, "Бросок камня")
info = lambda: pl.get(f"/campaign/{cid}/attack/info?actor={T}&target=en:{gob}&src={stone}").get_json()      # noqa: E731
j = info()
ok(j["ok"] and j["notes"][0] == "Осталось 1 из 3" and j["ranged"] and not j["melee"], f"окно атаки: сколько осталось, атака дальнобойная: {j['notes']}")
panel = lambda: pl.get(f"/campaign/{cid}/turn/panel?actor={T}").get_json()["groups"]      # noqa: E731
row = next(g for g in panel()["bonus"] if g["name"] == "Бросок камня")
ok(row["ok"] and "1/3" in row["sub"] and not any("Бросок камня" in g["name"] for k in ("action", "reaction") for g in panel()[k]),
   "на панели хода — в бонусных действиях, а среди атак по возможности его нет")
r = roll(pl, T, f"en:{gob}", stone, 1)
act(pl, T, type="attack", src_sel=stone, econ="bonus", atk_id=r["id"], desc="Бросок камня")
ok(res(torin, "stone_throw") == 0 and "Бросок камня −1" in last(2), "промах тоже тратит бросок")
j, r = info(), roll(pl, T, f"en:{gob}", stone, 15)
ok(not j["ok"] and "больше нет, вернётся после долгого отдыха" in j["error"] and not r["ok"], f"кончились — сайт говорит об этом до удара: {j['error']}")
ok("больше нет" in act(pl, T, page=True, type="attack", src_sel=stone, econ="bonus", desc="Бросок камня"), "и форма без броска атаки не записывает")
undo()
ok(res(torin, "stone_throw") == 1, "«Отменить» возвращает бросок")

# ================================================================ «Аура водоворота»: помеха атакам по герою и спасбросок тому, кто начал ход рядом
become(torin, "fighter", feats=["soul_of_the_storm_giant"], state=counter("storm_aura", "Аура водоворота", 3, 3))
battle()
initiative()
FEAT = "src-feature=Душа штормового великана"
act(pl, T, type="feature", src_sel=FEAT, desc="Аура водоворота", econ="bonus")
own = lambda ch, sp: next((m for m in st(ch).get("marks") or [] if m.get("sp") == sp and m["k"] == "other"), None)      # noqa: E731
ok(own(torin, "storm_aura")["until"]["when"] == "start" and res(torin, "storm_aura") == 2, "метка держится до начала следующего хода героя")
with A.app.test_request_context():
    chips = [m["label"] for m in A.mark_views(st(torin), cid)]
ok(chips == ["Аура водоворота (до начала хода)"] and len(st(torin)["marks"]) == 2, f"облик с сопротивлением — одна плашка: {chips}")
gm.post(f"/campaign/{cid}/mark/remove", data={"csrf_token": gm.t, "who": T, "mark": own(torin, "storm_aura")["id"]})
ok(not st(torin)["marks"], "Мастер снял плашку — ушло и сопротивление")
undo()
ok(len(st(torin)["marks"]) == 2, "«Отменить» возвращает облик целиком")
why = gm.get(f"/campaign/{cid}/attack/info?actor=en:{gob}&target={T}&src=src-monster=1").get_json()["reasons"]
ok(any(r["side"] == "dis" and "Аура водоворота" in r["text"] for r in why), f"атака по герою — с помехой: {[r['text'] for r in why]}")
nxt()
ok(not gsaves(), "на ход союзника аура не действует")
nxt()
gid, g_ = gsaves()[0]
ok(g_["ab"] == "str" and g_["dc"] == 14 and "если до героя не больше 10 фт." in g_["label"] and "спасбросок СИЛ Сл 14" in last(3), f"гоблин начал ход: {last(1)}")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"en:{gob}"})
apply_(gid)
ok(any(m.get("spd") == "half" for m in foe()["marks"]), "провал: скорость вдвое меньше")
nxt()
ok(own(torin, "storm_aura") is None and foe()["marks"], "в начале хода героя аура прошла, а гоблин всё ещё медленный")
nxt()
nxt()
ok(not foe()["marks"] and not gsaves(), "в начале своего хода гоблин снова быстрый, без ауры спасброска нет")

# ================================================================ «Пламя Флегетоса»: 1к4 огнём тому, кто попал рукопашной
become(torin, "sorcerer", race="tiefling", subrace="", feats=["flames_of_phlegethos"])
battle()
initiative()
act(pl, T, type="feature", src_sel="src-feature=Пламя Флегетоса", desc="Пламя Флегетоса", econ="free")
ok(own(torin, "phlegethos")["until"] == {"who": f"cb:{q('SELECT id FROM combatants WHERE ref_id=? AND kind=?', (torin, 'pc'))[0]['id']}", "when": "end", "skip": 1},
   "в свой ход — до конца следующего, а не этого")
nxt()
nxt()


def bite(d1, src="src-monster=1", amount="2", **kw):
    r = roll(gm, f"en:{gob}", T, src, d1, d2=str(d1), **kw)
    act(gm, f"en:{gob}", type="attack", src_sel=src, desc="Удар", effect="damage", amount=amount, atk_id=r["id"], **kw)
    return r


bite(1)
ok(not gsaves(), "промах не обжигает")
was = foe_hp()
bite(19)
gid, g_ = gsaves()[0]
ok(g_["nosave"] and g_["need"] == [{"dice": "1к4", "dt": "fire"}] and g_["rows"][0]["key"] == f"en:{gob}" and "Гоблин получает 1к4 урона (огонь)" in last(3), f"{last(1)}")
apply_(gid, need_0="3")
A._PROBLEM_CACHE.clear()
ok(foe_hp() == was - 3, f"Мастер вписал выпавшее: {was} → {foe_hp()}")
bite(19, src="src-monster=2")
ok(not gsaves(), "выстрел из лука не обжигает")
nxt()
nxt()
ok(own(torin, "phlegethos") is None, "в конце следующего хода героя пламя погасло")

# ================================================================ «Драконий страх»: испуганная цель повторяет спасбросок, когда её ранят
become(torin, "fighter", race="dragonborn", subrace="red", feats=["dragon_fear"])
battle()
initiative()
form = dict(type="feature", src_sel="src-feature=Драконий страх", desc="Драконий страх", econ="action", gs_on="1", gs_ab="wis", gs_dc="14", cond="frightened",
            cond_dur="rounds", cond_rounds="10", cond_save_ab="wis", cond_save_dc="14", target=[f"en:{gob}"])
with A.app.test_request_context():
    mech = A.subclass_mech.public(A.get_character(torin)["calc"])["Драконий страх"][0]
ok(mech["resave"] == "hurt" and any("когда получит урон" in d for d in mech["does"]), f"окно действия знает срок спасброска: {mech['does'][-2:]}")
act(pl, T, cond_save_when="hurt", **form)
gid = gsaves()[0][0]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "fail", "row": f"en:{gob}"})
apply_(gid)
scared = lambda: next((c for c in foe()["conditions"] if c["key"] == "frightened"), None)      # noqa: E731
ok(scared()["save"] == {"ab": "wis", "dc": 14, "when": "hurt"}, "провал: испуган, спасбросок — когда ранят")
nxt()
nxt()
nxt()
waiting = lambda: [p for p in json.loads(q("SELECT events FROM combats")[0]["events"] or "[]") if p.get("cond") == "frightened"]      # noqa: E731
ok(not waiting(), "в начале и конце его хода спасброска нет")
act(pl, T, type="attack", desc="Удар", effect="damage", amount="1", target=[f"en:{gob}"])
ok(len(waiting()) == 1 and waiting()[0]["dc"] == 14 and "спасбросок МДР Сл 14" in last(3), f"урон — сразу просьба: {last(2)}")
undo()
ok(not waiting(), "«Отменить» убирает и просьбу")
act(pl, T, type="attack", desc="Удар", effect="damage", amount="1", target=[f"en:{gob}"])
act(pl, T, type="attack", desc="Удар", effect="damage", amount="1", target=[f"en:{gob}"])
ok(len(waiting()) == 1, "второй удар до ответа вторую просьбу не копит")
gm.post(f"/campaign/{cid}/combat/prompt", data={"csrf_token": gm.t, "pid": waiting()[0]["id"], "result": "ok"})
ok(scared() is None and not waiting(), "выдержал — больше не боится")

# ================================================================ «Исчезновение»: невидимость кончается от своей атаки, урона и спасброска
hidden = lambda ch: any(c["key"] == "invisible" for c in st(ch)["conditions"])      # noqa: E731


def vanish():
    """Элара ранена и исчезает реакцией."""
    become(elara, "wizard", race="gnome", subrace="forest", feats=["fade_away"], spell_ids=["fire-bolt", "mage-armor"], prepared_ids=["mage-armor"])
    act(gm, f"en:{gob}", type="other", desc="Осколки", effect="damage", amount="3", dtype="колющий", target=[E])
    answer(pl2, prompts(pl2, "reaction")[0], "fx:fade_away")
    assert hidden(elara)


battle()
initiative()
vanish()
act(pl2, E, type="common", src_sel="src-common=dash", common="dash", desc="Рывок")
act(pl2, E, type="spell", src_sel="src-spell=mage-armor", slot="1", desc="Доспехи мага", target=[E])
ok(hidden(elara), "Рывок и заклинание на себя невидимость не снимают")
r = roll(pl2, E, f"en:{gob}", "src-melee=punch", 1, d2="2")
act(pl2, E, type="attack", src_sel="src-melee=punch", desc="Удар кулаком", atk_id=r["id"])
ok(not hidden(elara) and "закончилось «Исчезновение», невидимости больше нет: атака" in last(3), f"промах — тоже атака: {last(2)}")
undo()
ok(hidden(elara), "«Отменить» возвращает невидимость")
act(pl2, E, type="spell", src_sel="src-spell=fire-bolt", desc="Сноп искр", gs_on="1", gs_ab="dex", gs_dc="12", target=[f"en:{gob}"])
ok(not hidden(elara), "заставила пройти спасбросок — видна")
vanish()
act(pl2, E, type="other", desc="Толчок полки", effect="damage", amount="2", target=[f"en:{gob}"])
ok(not hidden(elara), "нанесла урон — видна")
become(torin, "cleric", "trickery", 6)
act(pl, T, type="feature", src_sel="src-feature=Божественный канал: плащ теней", desc="Плащ теней", econ="action")
ok(hidden(torin) and own(torin, "cloak_shadows"), "«Плащ теней» — невидим")
act(pl, T, type="spell", src_sel="", desc="Свет", target=[T])
ok(not hidden(torin) and not own(torin, "cloak_shadows"), "«Плащ теней» кончается и от заклинания, метка уходит вместе с ним")

# ================================================================ «Орочье буйство»: удар в ответ после «Непоколебимой стойкости»
become(torin, "fighter", race="half-orc", subrace="", feats=["orcish_fury"], state={"hp": 5})
battle()
initiative()
act(gm, f"en:{gob}", type="attack", desc="Скимитар", effect="damage", amount="9", dtype="рубящий", target=[T])
ok(hp(torin) == 1 and res(torin, "relentless") == 0, "«Непоколебимая стойкость» оставила 1 хит")
p = prompts(pl, "reaction")[0]
ok([o["id"] for o in p["offers"]] == ["fx:orcish_revenge"] and "вы остались на ногах" in p["text"], f"сразу окно: {p['text']} {p['offers'][0]['text']}")
r = answer(pl, p, "fx:orcish_revenge")
econ = json.loads(q("SELECT econ FROM combatants WHERE kind='pc' AND ref_id=?", (torin,))[0]["econ"])
ok(econ.get("reaction") and "ty=attack" in r["href"] and "econ=reaction" in r["href"], "ответ открывает окно атаки, реакция потрачена")
page = pl.get(r["href"]).get_data(as_text=True)
ok("ty=attack" in r["href"] and 'name="type" value="attack"' in page, "окно атаки открывается")
ok("та самая реакция" in page and "<small>потрачено</small>" not in page and "Реакция в этом раунде уже потрачена" not in page, "окно не пугает, что реакция потрачена: это она и есть")
other = pl.get(f"/campaign/{cid}/action?actor={T}&ty=attack&econ=reaction").get_data(as_text=True)
ok("<small>потрачено</small>" in other and "та самая реакция" not in other, "другая реакция в том же раунде — «потрачено» на месте")
x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps({"hp": 5}), torin))
act(gm, f"en:{gob}", type="attack", desc="Скимитар", effect="damage", amount="9", dtype="рубящий", target=[T])
ok(hp(torin) == 1 and not prompts(pl, "reaction"), "реакция уже потрачена — окна нет")
become(torin, "fighter", race="half-orc", subrace="", feats=[], state={"hp": 5})
act(gm, f"en:{gob}", type="attack", desc="Скимитар", effect="damage", amount="9", dtype="рубящий", target=[T])
ok(hp(torin) == 1 and not prompts(pl, "reaction"), "без черты полуорка не спрашивают")

# ================================================================ «Отравитель»: дозы сильнодействующего яда — в сумке и по счёту
doses = lambda: next((r["qty"] for r in q("SELECT qty FROM items WHERE owner_kind='pc' AND owner_id=? AND name='Сильнодействующий яд'", (torin,))), None)      # noqa: E731
POIS = "src-feature=Отравитель"
become(torin, "rogue", "assassin", feats=["poisoner"], state={"coins": {"pp": 0, "gp": 60, "ep": 0, "sp": 0, "cp": 0}})
battle()
initiative()
apply_poison = lambda **kw: act(pl, T, type="feature", src_sel=POIS, desc="Яд на оружие", econ="bonus", mech_key="potent_poison", **kw)      # noqa: E731
ok("доз яда нет — сначала «Изготовить дозы»" in plain(pl.get(f"/campaign/{cid}/action?actor={T}").get_data(as_text=True)), "доз нет — окно говорит, с чего начать")
ok("Доз сильнодействующего яда не осталось" in apply_poison(page=True) and not own(torin, "potent_poison"), "доз нет — яд не нанести, сайт говорит, что делать")
make = lambda opt, **kw: act(pl, T, type="feature", src_sel=POIS, desc="Изготовить дозы", econ="free", mech_key="potent_brew", mech_opt=opt, **kw)      # noqa: E731
make("buy")
ok(doses() == 3 and st(torin)["coins"]["gp"] == 10 and "доз сильнодействующего яда +3, в сумке 3" in last(2), f"час работы: 3 дозы, −50 зм — {last(2)}")
ok("На материалы нужно 50 зм" in make("buy", page=True) and doses() == 3, "второй раз денег не хватает — дозы не появились")
make("have")
ok(doses() == 6 and st(torin)["coins"]["gp"] == 10, "материалы уже есть — монеты на месте, дозы складываются")
page = pl.get(f"/campaign/{cid}/action?actor={T}").get_data(as_text=True)
ok("в сумке: 6" in plain(page), "окно действия показывает, сколько доз осталось")
apply_poison()
ok(doses() == 5 and own(torin, "potent_poison") and "доза яда −1, осталось 5" in last(2), f"нанесли — доза ушла: {last(2)}")
undo()
ok(doses() == 6 and not own(torin, "potent_poison"), "«Отменить» возвращает дозу")

print("ALL OK")
