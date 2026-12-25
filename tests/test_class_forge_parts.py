"""Мастерская классов: копия книжного подкласса получает и его особые варианты; части механики, которых не хватало архетипам, —
прибавка к заклинаниям, кости за круг ячейки, существо из бестиария, крит с условием, облики сверх зверей, урон сквозь защиту."""
import json

from forge_kit import *  # noqa: F401,F403
from turntables import class_options as CO

BASE = {"str": 14, "dex": 14, "con": 14, "int": 14, "wis": 16, "cha": 16}


def calc(cls, lvl, sub="", **kw):
    return D.compute({"race": "human", "class": cls, "subclass": sub, "level": lvl, "abilities_base": BASE, "choices": {}, "spell_ids": [], "prepared_ids": [], **kw})


# ---------------------------------------------------------------- 1. варианты «только для этого подкласса» — и у его копии
BOUND = [(k, i["id"], i["name"], i["req"]["sub"]) for k, o in CO.OPTIONS.items() if o["type"] == "opt" for i in o["items"] if (i.get("req") or {}).get("sub")]
cls_of = {s["id"]: c["id"] for c in D.CLASSES for s in c["subclasses"]}
ok(len(BOUND) >= 8, f"варианты, которые есть только у одного подкласса: {len(BOUND)}")
copies = {}
for sid in dict.fromkeys(x[3] for x in BOUND):
    copies[sid] = save("subclass", dict(F.like_subclass(cls_of[sid], sid), name=f"Копия {sid}"))
for key, vid, name, sid in BOUND:
    pick = {key: [vid]}
    got = [calc(cls_of[sid], 20, s, choices=pick) for s in (sid, copies[sid], next(s["id"] for s in D.CLASSES_BY_ID[cls_of[sid]]["subclasses"] if s["id"] != sid))]
    ok([bool((c["chosen"] or {}).get(key)) for c in got] == [True, True, False], f"«{name}»: у подкласса и у его копии есть, у чужого — нет")
great = calc("warlock", 9, copies["great_machine"], choices={"invocation": ["machine_forge"]})
ok(any(s["name"] == "Жар горна" for s in great["fx"].get("stance") or []), "«Жар горна» у копии работает: облик есть")
with A.app.app_context():
    opts = A.pick_options("invocation", {"n": 5}, great, {"choices": {}})
ok("Голос машины" in [o["name"] for o in opts], "и в окне повышения уровня эти воззвания предлагаются")
hex_ = save("subclass", dict(F.like_subclass("warlock", "hexblade"), name="Копия клинка"))
cursed = next(i for i in CO.OPTIONS["invocation"]["items"] if (i.get("req") or {}).get("hex"))
ok(CO.item_req_ok(cursed, {"level": 20, "choices": {"pact": ["blade", "chain", "tome"]}, "spells_en": set(), "sub": hex_}), f"«{cursed['name']}»: копия «Ведьмовского клинка» тоже годится")
wear(tor, **{"class": "warlock", "subclass": copies["great_machine"], "level": 9})
page_ = gm.get(f"/character/{tor['id']}/edit").get_data(as_text=True)
ok(re.search(r'"kin": ?\{[^}]*"%s": ?"great_machine"' % copies["great_machine"], page_), "конструктор героя знает, чья это копия")
fresh = save("subclass", dict(F.new_subclass("warlock"), name="С нуля", feats=[feat(1, "Пусто")]))
ok(not calc("warlock", 9, fresh, choices={"invocation": ["machine_forge"]})["chosen"].get("invocation"), "подкласс с нуля чужих воззваний не получает")


# ---------------------------------------------------------------- бой для остальных частей: Торин против огра
from turntables import bestiary as B, combat_rules as CR, companions as K, spell_adds as SA      # noqa: E402

pl, ME = client("pl", create=False), f"pc:{tor['id']}"
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (tor["id"], json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "props": ["versatile"], "proficient": True}, ensure_ascii=False), A.now()))
SRC = f"src-weapon={sword}"
gm.post(f"/campaign/{cid_}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid_}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid_}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [tor["id"]], "enemies": json.dumps([{"enemy_pick": "Огр", "enemy_count": "1", "hp_mode": "std"}])})
rows = q("SELECT id, kind FROM combatants ORDER BY id")
gm.post(f"/campaign/{cid_}/combat/initiative", data=dict({f"ini_{r['id']}": "20" if r["kind"] == "pc" else "5" for r in rows}, csrf_token=gm.t))
ogre = next(r["id"] for r in rows if r["kind"] == "enemy")
en = {s["en"]: s["id"] for s in D.SPELLS}
of = lambda name: next(s for s in D.SPELLS if s["en"] == name)      # noqa: E731
left = lambda: next((r["cur"] for r in state(tor)["resources"] if str(r.get("key", "")).startswith(PRE)), None)      # noqa: E731
N = lambda n: {"k": "n", "plus": n}      # noqa: E731
SAVED = {}


def hero(kind, v, lvl=9, base="wizard", **kw):
    """Герой нового класса или подкласса v → посчитанный лист; PRE — ключ его частей."""
    global PRE
    rid = SAVED.get(v["name"]) or SAVED.setdefault(v["name"], save(kind, v))
    PRE = rid.replace("my-", "") + "_"
    x("UPDATE combatants SET econ='{}', state='{}', hp=500 WHERE id<>0")
    wear(tor, **{"class": rid if kind == "class" else base, "subclass": rid if kind == "subclass" else "", "level": lvl, "abilities_base": dict(AB, int=16), **kw})
    page_ = gm.get(f"/character/{tor['id']}")          # строка состояния появляется вместе с листом
    ok(page_.status_code == 200, f"лист «{v['name']}» открывается")
    return sheet(tor)["calc"]


def keep(**kw):
    with A.app.app_context():
        s = dict(A.load_char_state(tor["id"]), **kw)
        A.save_char_state(tor["id"], s)
        A.get_db().commit()


def act(name, econ="bonus", **kw):
    x("UPDATE combatants SET econ='{}'")
    return pl.post(f"/campaign/{cid_}/action", data={"csrf_token": pl.t, "actor": ME, "type": "feature", "src_sel": f"src-feature={name}", "desc": name, "econ": econ, "effect": "none", **kw})


def blow(*picked, amount="8", **kw):
    """Удар мечом по огру с отмеченными добавками → что предложило окно."""
    x("UPDATE combatants SET econ='{}'")
    roll = pl.post(f"/campaign/{cid_}/attack/roll", data={"csrf_token": pl.t, "actor": ME, "target": f"en:{ogre}", "src": SRC, "d1": "18", "d2": "17"}).get_json()
    pl.post(f"/campaign/{cid_}/action", data={"csrf_token": pl.t, "actor": ME, "type": "attack", "src_sel": SRC, "desc": "Удар", "econ": "action", "effect": "damage", "amount": amount,
                                              "dtype": "рубящий", "atk_id": str(roll["id"]), "addon": list(picked), **kw})
    return roll, {a["id"]: a for a in roll["addons"]}


def live(fn):
    with A.app.test_request_context():
        return fn()


# ---------------------------------------------------------------- 2. прибавка к заклинаниям
adder = dict(F.new_subclass("wizard"), name="Школа пепла", desc="Огонь и пепел.", feats=[
    feat(2, "Пепел", b("sadd", n={"k": "int", "plus": 0}, per=1, dts=["fire"], dt="некротический"), b("sadd", n=N(1), to="hit", what="cantrip"), b("sadd", n=N(2), to="dc", schools=["Очарование"])),
    feat(2, "Искры", b("res", name="Искры", max=N(2), reset="long"), b("sadd", dice="2к6", opt=True, use="u2.b1", turn=True, how="save")),
    feat(2, "Целебный пепел", b("sadd", n=N(3), to="heal"), b("sadd", dice={"by": [[1, "1к4"], [9, "2к4"]]}, names=["Magic Missile"])),
    feat(6, "Пылающий облик", b("stance", name="Пламя", econ="bonus", dur="10"), b("sadd", n=N(5), need="u4.b1", what="lv", own=True))])
for i, ft in enumerate(adder["feats"], 1):
    ft["id"] = f"u{i}"
sp = [en["Fireball"], en["Fire Bolt"], en["Magic Missile"], en["Charm Person"], en["Ray of Frost"]]
c = hero("subclass", adder, 9, spell_ids=sp, prepared_ids=sp)
got = lambda name, **kw: {r["name"] + (":" + str(r.get("dice") or r.get("n") or "")): r for r in live(lambda: SA.of_spell(c, of(name), A.spell_numbers_cast(of(name)["id"]), kw))}      # noqa: E731
INT = 3
fire = got("Fireball")
ok(fire["Пепел:" + str(INT or "")]["per"] == 1 and fire["Пепел:" + str(INT or "")]["dt"] == CR.dtype_id("некротический"), f"«Огненный шар»: +Интеллект и ещё 1 за круг, некротическим: {fire}")
ok("Пепел" not in str(got("Ray of Frost")), "холоду прибавки к огню нет")
ok(any(r.get("dice") == "2к4" for r in got("Magic Missile").values()) and "2к4" not in str(got("Fireball")), "кости только названному заклинанию, на 9 уровне — 2к4")
ok("Пылающий" not in str(fire) and any(r["name"] == "Пылающий облик" and r["n"] == 5 for r in got("Fireball", marks=[{"k": "other", "sp": PRE + "u4_b1", "t": "Пламя"}]).values()), "+5 — только пока действует облик")
base = {"ability": "int", "dc": 15, "attack": "+7"}
ok(live(lambda: SA.nums(c, of("Fire Bolt"), base))["attack"] == "+8" and live(lambda: SA.nums(c, of("Charm Person"), base))["dc"] == 17 and live(lambda: SA.nums(c, of("Fireball"), base)) is None,
   "+1 к атаке заговоров, +2 к Сложности очарования, остальным — ничего")
html = pl.get(f"/campaign/{cid_}/action?actor={ME}").get_data(as_text=True)
tick = PRE + "u2_b2"
ok(f'data-spadd="{tick}"' in html and "осталось 2" in html, "отметка «Искры» — в окне «Действие», с остатком")
pl.post(f"/campaign/{cid_}/action", data={"csrf_token": pl.t, "actor": ME, "type": "spell", "src_sel": f"src-spell={en['Fireball']}", "desc": "Огненный шар", "econ": "action", "effect": "damage",
                                          "amount": "20", "dtype": "огонь", "cs_level": "3", "slot": "3", "target": f"en:{ogre}", "spadd": tick})
ok(left() == 1, f"отметили — счётчик потрачен: {left()}; {log(3)}")
say = does("subclass", adder, 9, "Пепел")
ok(any("к урону (некротический)" in s and "за круг ячейки" in s for s in say) and any("+1 к броску атаки, у заговоров" in s for s in say), f"«Как увидит игрок» говорит словами: {say}")
ok(any("пока действует «Пламя»" in s for s in does("subclass", adder, 9, "Пылающий облик")), "и называет условие")
bad = lambda v: " ".join(e if isinstance(e, str) else str(e) for e in live(lambda: F.clean("subclass", v)[1]))      # noqa: E731
ok("сколько прибавить" in bad(dict(adder, feats=[feat(2, "Пусто", b("sadd"))])), "пустую прибавку форма не примет")

# ---------------------------------------------------------------- 3. кости за круг потраченной ячейки
smite = dict(F.new_subclass("wizard"), name="Школа кары", desc="Удар ячейкой.", dc="int", feats=[
    feat(2, "Кара", b("hit", dice="2к8", dt="излучение", when="weapon", circle=True, low=1, step=1, cap=4)),
    feat(2, "Лечение", b("act", econ="bonus", effect="heal", dice="1к8", plus="int", circle=True, low=2, step=2, area="одно существо")),
    feat(2, "Оковы", b("hit", dice="1к6", dt="холод", when="weapon", circle=True, low=3, step=1, save="str", cond="restrained", until="end"))])
c = hero("subclass", smite, 9)
hit = next(h for h in c["fx"]["on_hit"] if h["name"] == "Кара")
ok([CR.slot_dice(hit, n) for n in (1, 2, 3, 5)] == ["2к8", "3к8", "4к8", "4к8"], "кара: 2к8 за 1 круг, +1к8 за круг выше, не больше 4к8")
heal = next(a_ for a_ in c["fx"]["act"] if a_["feat"] == "Лечение")
mod = f"{INT:+d}" if INT else ""
ok([CR.slot_dice(heal, n) for n in (2, 3, 4)] == [f"1к8{mod}", f"3к8{mod}", f"5к8{mod}"], f"лечение растёт на 2к8 за круг и прибавляет Интеллект: {CR.slot_dice(heal, 3)}")
_, adds = blow()
kara = next(k for k in adds if k.startswith("fx:" + hit["key"]))
ok(adds[kara]["ok"], f"добавка в окне атаки: {adds[kara]}")
was = dict(state(tor)["slots_used"])
blow(kara, **{f"n_{kara}": "2", "addon_n": "2"})
ok(sum(state(tor)["slots_used"].values()) == sum(was.values()) + 1, f"кара берёт ячейку: {state(tor)['slots_used']}; {log(4)}")
bind = next(k for k in adds if k.startswith("fx:" + next(h["key"] for h in c["fx"]["on_hit"] if h["name"] == "Оковы")) and k.endswith(":3"))
was = state(tor)["slots_used"].get("3", 0)
blow(bind)
ok(state(tor)["slots_used"].get("3", 0) == was + 1 and "Оковы: спасбросок СИЛ" in log(4), f"оковы за ячейку 3 круга: она потрачена, у огра спросили спасбросок: {log(4)}")
used = dict(state(tor)["slots_used"])
keep(hp=5)
act("Лечение", mech_key=heal["key"], mech_opt="3", effect="heal", amount="12", target=ME)
s = state(tor)
ok(s["slots_used"].get("3", 0) == used.get("3", 0) + 1 and s["hp"] > 5, f"лечение за ячейку 3 круга: {s['slots_used']}, хиты {s['hp']}")
html = pl.get(f"/campaign/{cid_}/action?actor={ME}").get_data(as_text=True)
ok("ячейка от 2 круга: лечение 1к8+3, за каждый круг выше ещё 2к8" in re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), html), "окно «Действие» называет цену и кости")
say = does("subclass", smite, 9, "Кара") + does("subclass", smite, 9, "Лечение")
ok(any("за ячейку от 1 круга" in s_ for s_ in say) and any("ячейка от 2 круга" in s_ or "ячейку от 2 круга" in s_ for s_ in say), f"и примерка: {say}")
ok("нужны кости" in bad(dict(smite, feats=[feat(2, "Число", b("hit", dice="5", when="weapon", circle=True))])), "за ячейку — только кости")

# ---------------------------------------------------------------- 4. существо из бестиария с прибавками
rider = dict(F.new_subclass("fighter"), name="Всадник", desc="Верный зверь.", feats=[
    feat(3, "Скакун", b("beast", forms=["griffon", "wolf"], hp={"k": "lvl", "plus": 0}, ac=N(2), atk={"k": "prof", "plus": 0}, dmg=N(3), save=N(1), after=True, note="слушает приказы голосом")),
    feat(3, "Стая", b("beast", name="Стая", forms=["wolf"], many=N(3)))])
c = hero("subclass", rider, 9, base="fighter")
mates = {m["title"]: m for m in live(lambda: K.for_hero(c, sheet(tor)["data"]))}
ok({f_["ref"] for f_ in mates["Скакун"]["forms"]} == {"griffon", "wolf"} and mates["Скакун"].get("after") and mates["Скакун"]["note"] == "слушает приказы голосом", f"спутник на листе: {mates['Скакун']}")
ok(mates["Стая"]["many"] == 3 and not mates["Стая"].get("plus"), "стая — до трёх сразу, волки обычные")
comp = lambda key, ref: pl.post(f"/campaign/{cid_}/companion/deploy", data={"csrf_token": pl.t, "ch": tor["id"], "key": key, "ref": ref})      # noqa: E731
wolf, big = B.SRD_BY_ID["wolf"], K.boosted("wolf", mates["Скакун"]["plus"])
ok(big["hp"] == wolf["hp"] + 9 and big["ac"] == wolf["ac"] + 2 and "+8 к попаданию" in big["actions"][0]["l"] and "Колющий урон 10 (2к4 + 5)" in big["actions"][0]["l"] and big["saves"], f"волк сильнее справочного: {big['actions'][0]['l'][:120]}")
comp(mates["Скакун"]["key"], "wolf")
row = q("SELECT * FROM combatants ORDER BY id DESC LIMIT 1")[0]
ok(row["name"].startswith("Волк") and (row["hp"], row["ac"]) == (big["hp"], big["ac"]), f"в бой выходит сильный волк ({row['name']}): хиты {row['hp']}, КД {row['ac']}")
ok(K.harder("Попадание: 5 (1к6 + 2) колющего урона, или 6 (1к8 + 2) колющего урона двумя руками, плюс 7 (2к6) урона огнём.", 2)
   == "Попадание: 7 (1к6 + 4) колющего урона, или 8 (1к8 + 4) колющего урона двумя руками, плюс 7 (2к6) урона огнём.", "урон двумя руками растёт тоже, дополнительный огонь — нет")
say = does("subclass", rider, 9, "Скакун")
ok(any("хиты +9" in s_ and "урон +3" in s_ and "спасброски +1" in s_ for s_ in say), f"примерка: {say}")
ok("выберите, кто это" in bad(dict(rider, feats=[feat(3, "Никто", b("beast"))])), "без существа форма не примет")

# ---------------------------------------------------------------- 5. крит с условием
crit = dict(F.new_subclass("fighter"), name="Мясник", desc="Бьёт точно.", feats=[
    feat(3, "Азарт", b("stance", name="Азарт", econ="bonus", dur="10"), b("atk", crit="18", crit_when="melee", crit_need="u1.b1")),
    feat(3, "Охота на великанов", b("atk", crit="19", crit_when="any", crit_vs=["giant"])), feat(7, "Кулак", b("atk", crit="19", crit_when="unarmed"))])
c = hero("subclass", crit, 9, base="fighter")
ok(not (c["fx"].get("atk") or {}).get("crit"), "крит с условием не становится постоянным")
info = lambda: pl.get(f"/campaign/{cid_}/attack/info?actor={ME}&target=en:{ogre}&src={SRC}").get_json()      # noqa: E731
ok(info()["crit_from"] == 19, f"огр — великан: крит с 19 и без облика: {info()['crit_from']}")
act("Азарт", mech_key=c["fx"]["stance"][0]["key"])
ok(info()["crit_from"] == 18, f"в облике мечом — с 18: {info()['crit_from']}")
low = lambda src, **kw: CR.crit_from(c, src, kw)      # noqa: E731
ok(low({"name": "Удар", "weapon": False, "melee": True, "unarmed": True}) == 19 and low({"name": "Меч", "weapon": True, "melee": True}) == 20, "кулаком — с 19, мечом по прочим без облика — с 20")
say = sum((does("subclass", crit, 9, n) for n in ("Азарт", "Охота на великанов")), [])
ok(any("на 18–20: рукопашным оружием, пока действует «Азарт»" in s_ for s_ in say) and any("только по великанам" in s_ or "великанам" in s_ for s_ in say), f"примерка: {say}")
plain_ = dict(F.new_subclass("fighter"), name="Просто крит", desc="Как у чемпиона.", feats=[feat(3, "Крит", b("atk", crit="19"))])
ok(hero("subclass", plain_, 3, base="fighter")["fx"]["atk"]["crit"] == 19, "крит без условий — как раньше")

# ---------------------------------------------------------------- 6. облики сверх зверей
shifter = dict(F.new_subclass("druid"), name="Круг корней", desc="Друид-растение.", dc="wis", feats=[
    feat(2, "Корни", b("shape", name="Растение", types=["plant"], cr={"by": [[1, "1/2"], [6, "2"]]})),
    feat(6, "Единорог", b("res", name="Рог", max=N(1), reset="long"), b("shape", by="ids", ids=["unicorn"], n=2, use="u2.b1"))])
hero("subclass", shifter, 9, base="druid")
shape = lambda: pl.get(f"/character/{tor['id']}/shape").get_data(as_text=True)      # noqa: E731
become = lambda ref, extra="": pl.post(f"/character/{tor['id']}/shape", data={"csrf_token": pl.t, "mode": "wild", "ref": f"srd:{ref}", "extra": extra})      # noqa: E731
plants = [m for m in B.SRD if m.get("type_key") == "plant" and not m.get("summon")]
small = next(m for m in plants if 1 <= (B.cr_value(m["cr"]) or 0) <= 2)
large = next(m for m in plants if (B.cr_value(m["cr"]) or 0) > 2)
html = shape()
ok(small["name"] in html and large["name"] not in html and "Единорог" in html, f"растения до опасности 2: «{small['name']}» есть, «{large['name']}» нет")
wild = lambda: next(r["cur"] for r in state(tor)["resources"] if r.get("key") == "wildshape")      # noqa: E731
become("unicorn", "1")
ok(state(tor)["form"]["ref"] == "srd:unicorn" and wild() == 0 and left() == 0, f"единорог: два применения облика и свой счётчик: {log(2)}")
keep(form=None)
become(small["id"], "0")
ok(not state(tor).get("form"), "применения кончились — облик не принять")
hero("subclass", shifter, 5, base="druid")
ok(small["name"] not in shape(), "на 5 уровне — только до опасности 1/2")
say = does("subclass", shifter, 9, "Корни") + does("subclass", shifter, 9, "Единорог")
ok(any("растения опасности не выше 2" in s_ for s_ in say) and any("единорог" in s_ and "−2 «Дикий облик»" in s_ and "Рог" in s_ for s_ in say), f"примерка: {say}")
ok("не похоже на опасность" in bad(dict(shifter, feats=[feat(2, "Опасность", b("shape", types=["plant"], cr="1к6"))])) and "выберите виды существ" in bad(dict(shifter, feats=[feat(2, "Опасность", b("shape"))])), "ошибки формы — словами")
cat = dict(F.new_subclass("cleric"), name="Домен кошек", desc="Жрец-кошка.", dc="wis", feats=[feat(1, "Кошка", b("shape", by="ids", ids=["lion"], n=0, mins=N(10)))])
hero("subclass", cat, 3, base="cleric")
become("lion", "0")
ok((state(tor).get("form") or {}).get("ref") == "srd:lion", f"облик есть и без «Дикого облика»: {log(2)}")
keep(form=None)

# ---------------------------------------------------------------- 7. урон сквозь защиту
armor = json.dumps({"marks": [{"id": "r1", "k": "resist", "t": "Стойкость", "dt": "fire+slash"}, {"id": "r2", "k": "resist", "t": "Лёд", "dt": "cold", "imm": 1}]}, ensure_ascii=False)
burn = lambda dt, kind="feature", sel="src-feature=Пламя": gm.post(f"/campaign/{cid_}/damage/preview", data={"csrf_token": gm.t, "actor": ME, "type": kind, "src_sel": sel, "amount": "10",      # noqa: E731
                                                                                                           "dtype": dt, "target": f"en:{ogre}"}).get_json()["rows"][f"en:{ogre}"]["total"]
drill = dict(F.new_subclass("fighter"), name="Пробойник", desc="Пробивает всё.", feats=[
    feat(3, "Пламя", b("pierce", dts=["fire"])), feat(3, "Лёд", b("stance", name="Мороз", econ="bonus", dur="10"), b("pierce", when="weapon", imm=True, need="u2.b1"))])
c = hero("subclass", drill, 9, base="fighter")
x("UPDATE combatants SET state=? WHERE id=?", (armor, ogre))
ok([burn("огонь"), burn("рубящий"), burn("холод"), burn("холод", "attack", SRC)] == [10, 5, 0, 0], "огонь проходит сквозь сопротивление, остальное — как было")
act("Лёд", mech_key=c["fx"]["stance"][0]["key"])
ok([burn("рубящий", "attack", SRC), burn("холод", "attack", SRC), burn("холод")] == [10, 10, 0], "в облике удар оружием проходит и сквозь иммунитет, умение — нет")
say = does("subclass", drill, 9, "Пламя") + does("subclass", drill, 9, "Лёд")
ok(any("сквозь сопротивление цели: огонь" in s_ for s_ in say) and any("сквозь сопротивление и иммунитет цели: любой урон, от оружия, пока действует «Мороз»" in s_ for s_ in say), f"примерка: {say}")

# ---------------------------------------------------------------- примерка не падает, пока кирпич не заполнен
from turntables import forge_rules as FR      # noqa: E402

for kind in FR.BLOCKS:
    empty = dict(F.new_subclass("wizard"), name="Пусто", feats=[feat(2, "Проба", b(kind["t"]), b("res", name="Запас", max=N(1)))])
    ok(look("subclass", empty, 5)["feats"], f"пустой кирпич «{kind['name']}» примерку не ломает")

print("ALL OK")
