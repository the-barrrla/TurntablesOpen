"""«Изменить» у книжного класса и подкласса (turntables/class_edits.py): числа, тексты, уровни, черновик, возврат к книге."""
import copy
import json
import re

from common import *
import seed
from turntables import book_numbers as BN, class_edits as CE, class_forge as F, class_options as CO, classes_data as CD, combat_rules as CR, companions as CP, dnd_data as D, explain, full_texts as FT, lss_import as L, multiclass as MC, proficiencies as P, \
    rules_screen as RS

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
AB = {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 14}


def calc(cid, lvl, sid="", **kw):
    return D.compute({"race": "human", "class": cid, "subclass": sid, "level": lvl, "abilities_base": AB, "choices": {}, **kw})


def res(cid, lvl, sid=""):
    d = {"race": "human", "class": cid, "subclass": sid, "level": lvl, "abilities_base": AB, "choices": {}}
    return {r[1]: r[2:4] for r in D.resource_presets(d, D.compute(d))}


def snap():
    """Всё, что считает сайт по книжным классам: для сверки «ничего не изменилось»."""
    out = {}
    for c in D.CLASSES:
        for sid in ["", *[s["id"] for s in c["subclasses"]][:4]]:
            for lv in (1, 5, 11, 20):
                k = calc(c["id"], lv, sid)
                out[f"{c['id']}/{sid}/{lv}"] = json.dumps([k["hp"], k["speed"], k["fx"], CD.scaling(c["id"], sid, lv), res(c["id"], lv, sid)], ensure_ascii=False, sort_keys=True, default=str)
    return out


def why(cid, lvl, name, sid=""):
    """Пояснение к числу в листе."""
    d = {"race": "human", "class": cid, "subclass": sid, "level": lvl, "abilities_base": AB, "choices": {}}
    k = D.compute(d)
    return json.dumps(explain.class_scaling({"calc": k, "data": d}, {a["id"]: D.mod(a["score"]) for a in k["abilities"]})[f"sc:{name}"], ensure_ascii=False)


def need_row(name):
    """Строка класса в таблице «Мультикласс» на ширме."""
    return next((x for p in RS.section("multiclass")["parts"] for x in p["md"].split("\n") if x.startswith(f"| {name} |")), "")


def url(cid, sid=""):
    return f"/ref/forge/book/{cid}" + (f"/{sid}" if sid else "")


def put(cid, sid, v, status="ready", c=None):
    r = (c or gm).post(url(cid, sid), data={"csrf_token": (c or gm).t, "data": json.dumps(v, ensure_ascii=False), "status": status})
    gm.get("/ref/forge")            # следующая страница: тексты подтянулись
    return r


def form(cid, sid=""):
    """Форма, какой её видит Мастер."""
    h = gm.get(url(cid, sid)).get_data(as_text=True)
    return json.loads(h.split('id="forge-init">')[1].split("</script>")[0])


def feat(v, name):
    return next(f for f in v["feats"] if f["name"] == name)


gm.get("/ref/forge")
was = snap()
ok("+2, с 9 ур. +3" in why("barbarian", 3, "Урон ярости") and "Сила 13" in need_row("Варвар"), "по книге: пояснение к урону ярости и строка мультикласса")

# ---------------------------------------------------------------- 1. форма книги сама по себе ничего не меняет
bad = []
for cid, sid in CE.CLEAN:
    got, errs = F.clean("subclass" if sid else "class", CE.base(cid, sid), sid or cid)
    if errs or not CE.empty(CE.pack(got, cid, sid)):
        bad.append((cid, sid, errs))
ok(not bad and len(CE.CLEAN) > 200, f"нетронутая форма каждого из {len(CE.CLEAN)} классов и подклассов не даёт отличий: {bad[:3]}")
full = []
for (cid, sid), rows in CE.CLEAN.items():
    for r in rows:
        ref = F.from_id(cid, sid, r)
        nums = {fd["k"]: copy.deepcopy(fd["d"]) for fd in BN.form(cid, sid, r) if fd["d"] is not None}
        got = BN.clean(cid, sid, r, nums, {"cols": set(), "res": set(), "stances": set(), "lists": {}}, lambda t: full.append((ref, t)))
        if got:
            full.append((ref, got))
ok(not full, f"форма присылает все числа книги, а лишнего в записи не остаётся: {full[:3]}")

# ---------------------------------------------------------------- 2. вход и права
ok(gm.get(url("barbarian")).status_code == 200 and gm.get(url("rogue", "assassin")).status_code == 200, "Мастер открывает правку класса и подкласса")
ok(pl.get(url("barbarian")).status_code in (302, 403) and put("barbarian", "", CE.base("barbarian"), c=pl).status_code in (302, 403) and not q("SELECT 1 FROM own_classes"), "игроку правка закрыта")
ok(gm.get(url("nobody")).status_code == 404 and gm.get(url("rogue", "nobody")).status_code == 404, "чужого класса нет: 404")
ok("/ref/forge/book/barbarian" in gm.get("/ref/classes/barbarian").get_data(as_text=True) and "/ref/forge/book/barbarian" not in pl.get("/ref/classes/barbarian").get_data(as_text=True),
   "в справочнике у класса кнопка «Изменить», у игрока её нет")
ok(gm.get("/ref/forge/book?book=rogue/assassin").headers["Location"].endswith("/ref/forge/book/rogue/assassin"), "из мастерской выбор ведёт на правку")

# ---------------------------------------------------------------- 3. черновик игру не меняет
i = form("barbarian")
v = i["v"]
ok({f["k"] for f in i["nums"]["barbarian||1|Ярость"]} >= {"uses", "reset", "dmg"} and i["book"]["name"] == "Варвар", "форма знает числа «Ярости»: сколько раз, когда вернётся, урон")
v["hit_die"] = 10
rage = feat(v, "Ярость")
rage["nums"] = {"uses": {"by": [[1, 5], [10, 7]]}, "dmg": {"by": [[1, 4], [9, 6]]}}
rage["desc"] += "\n\nПосле ярости варвар пьёт воду."
feat(v, "Безрассудная атака")["lvl"] = 4
v["feats"] = [f for f in v["feats"] if f["name"] != "Чувство опасности"]
v["feats"].append({"id": "u77", "lvl": 3, "name": "Крик стаи", "desc": "Союзники слышат вас за версту.", "econ": "", "from": "", "nums": {},
                   "blocks": [{"t": "res", "id": "b1", "name": "", "max": {"k": "n", "plus": 2}, "reset": "short"}]})
ok(put("barbarian", "", v, "draft").status_code == 302 and snap() == was, "черновик правок сохранён, в игре всё по книге")
i = form("barbarian")
ok(feat(i["v"], "Ярость")["nums"]["uses"] == {"by": [[1, 5], [10, 7]]} and i["v"]["hit_die"] == 10 and not any(f["name"] == "Чувство опасности" for f in i["v"]["feats"]), "черновик открывается с правками")
ok("Черновик правок" in gm.get("/ref/forge").get_data(as_text=True), "мастерская показывает черновик")

# ---------------------------------------------------------------- 4. в игре
look = gm.post("/ref/forge/look", data={"csrf_token": gm.t, "body": json.dumps({"kind": "class", "v": v, "rid": "barbarian", "level": 3})}).get_json()
ok(look["ok"] and not look["errors"] and any(r["name"] == "Крик стаи" for f in look["look"]["feats"] for r in f["res"]) and ["Урон ярости", "+4"] in look["look"]["table"],
   f"предпросмотр считает с новыми числами: {look['errors']} {look.get('look', {}).get('table')}")
ok(snap() == was, "предпросмотр ничего не меняет в игре")
ok(put("barbarian", "", i["v"]).status_code == 302, "правки ушли в игру")
r3, r12 = res("barbarian", 3), res("barbarian", 12)
ok(r3["Ярость"][0] == 5 and r12["Ярость"][0] == 7 and r3["Крик стаи"] == (2, "short"), f"счётчики героя: ярость 5 и 7, свой счётчик 2: {r3}")
ok(("Урон ярости", "+4") in CD.scaling("barbarian", None, 3) and ("Урон ярости", "+6") in CD.scaling("barbarian", None, 9), "урон ярости: +4 и +6")
ok("с 9 ур. +3" not in why("barbarian", 3, "Урон ярости") and "4 с 1 ур., дальше +2 на 9" in why("barbarian", 3, "Урон ярости"), "пояснение к числу — из правки: " + why("barbarian", 3, "Урон ярости")[-150:])
names = [(f[0], f[1]) for f in CD.features_up_to("barbarian", "", 20)]
ok((4, "Безрассудная атака") in names and not any(n == "Чувство опасности" for _, n in names) and (3, "Крик стаи") in names, "уровень сдвинут, убранного нет, новое есть")
ok(calc("barbarian", 1)["hp"] == 12 and D.CLASSES_BY_ID["barbarian"]["hit_die"] == 10, "кость хитов к10")
now = snap()
ok({k for k in was if was[k] != now[k]} and all(k.startswith("barbarian") for k in was if was[k] != now[k]), "другие классы не изменились")
key = "c:barbarian:1:Ярость"
ok(FT.changed(key) and FT.get(key).endswith("пьёт воду.") and FT.default(key) and "воду" not in FT.default(key), "текст помечен изменённым, книжный известен")
h = pl.get("/ref/classes/barbarian").get_data(as_text=True)
ok("пьёт воду" in h and "Изменено Мастером" in h and "Крик стаи" in h and "Чувство опасности" not in h, "справочник у игрока — с правками")
ok("Изменён" in gm.get("/ref/forge").get_data(as_text=True), "мастерская: «Изменён»")
ok(put("barbarian", "", i["v"], "draft").status_code == 400 and res("barbarian", 3)["Ярость"][0] == 5, "из игры в черновик нельзя")

# карандаш у текста правит саму запись
seen = FT.get("c:barbarian:3:Крик стаи")
with A.app.app_context():
    db = A.get_db()
    ok(F.save_text(db, "c:barbarian:3:Крик стаи", "Слышно за две версты."), "карандаш сохраняет текст в запись")
gm.get("/ref/forge")
ok(seen and FT.get("c:barbarian:3:Крик стаи") == "Слышно за две версты." and feat(form("barbarian")["v"], "Крик стаи")["desc"] == "Слышно за две версты.", "новый текст и в игре, и в форме")

# свой класс на основе изменённого берёт правки
mine = json.loads(gm.get("/ref/forge/new/class?like=barbarian").get_data(as_text=True).split('id="forge-init">')[1].split("</script>")[0])["v"]
ok(mine["hit_die"] == 10 and feat(mine, "Ярость")["nums"]["uses"] == {"by": [[1, 5], [10, 7]]}, "свой класс на основе изменённого — с теми же числами")
r = gm.post("/ref/forge/new/class", data={"csrf_token": gm.t, "data": json.dumps(dict(mine, name="Берсерк гор"), ensure_ascii=False), "status": "ready"})
own = "my-c" + str(q("SELECT MAX(id) AS n FROM own_classes")[0]["n"])
ok(r.status_code == 302 and res(own, 3)["Ярость"][0] == 5, "и в игре он считает их же")
F_del = gm.post(f"/ref/forge/{own}/delete", data={"csrf_token": gm.t})

# ---------------------------------------------------------------- 5. как в книге
ok(put("barbarian", "", {}, "archived").status_code == 302 and snap() == was, "«Вернуть как в книге»: всё считается ровно как раньше")
ok(not FT.changed(key) and "воду" not in FT.get(key) and "Изменено Мастером" not in pl.get("/ref/classes/barbarian").get_data(as_text=True), "тексты и пометки тоже")
i = form("barbarian")
ok(feat(i["v"], "Ярость")["nums"]["dmg"] == {"by": [[1, 4], [9, 6]]}, "правки остались в мастерской")
ok(put("barbarian", "", i["v"]).status_code == 302 and res("barbarian", 3)["Ярость"][0] == 5, "и возвращаются в игру одной кнопкой")
ok(put("barbarian", "", CE.base("barbarian")).status_code == 302 and snap() == was and not q("SELECT 1 FROM own_classes"), "сохранили форму как в книге: запись исчезла")

# ---------------------------------------------------------------- 6. подкласс, владения, мультикласс, название
v = form("rogue", "assassin")["v"]
f0 = v["feats"][0]
old_lvl, moved = f0["lvl"], v["feats"][-1]
moved["lvl"] = 12
v["name"], v["desc"] = "Ночной клинок", "Убивает тихо."
ok(put("rogue", "assassin", v).status_code == 302, "подкласс изменён")
s = next(s for s in D.CLASSES_BY_ID["rogue"]["subclasses"] if s["id"] == "assassin")
ok(s["name"] == "Ночной клинок" and calc("rogue", 5, "assassin")["subclass"]["name"] == "Ночной клинок" and (12, moved["name"]) in [(f[0], f[1]) for f in CD.SUBFEATURES[("rogue", "assassin")]], "название и уровень умения — новые")
v = form("fighter")["v"]
v.update(name="Воитель", main=["dex"], fixed=[x for x in v["fixed"] if x != "armor:heavy"], mc_req=["dex", "con"], mc_any=False, skill_count=3, sub_level=2, asi=[4, 8])
ok(put("fighter", "", v).status_code == 302, "класс переименован, владения и требования изменены")
c = D.CLASSES_BY_ID["fighter"]
ok(c["name"] == "Воитель" and c["primary"] == "Ловкость" and "яжёл" not in c["armor"] and c["subclass_level"] == 2 and CD.asi_levels("fighter") == [4, 8], f"поля класса: {c['primary']}, {c['armor']}")
ok("armor:heavy" not in P.rules()["class:fighter"]["fixed"] and MC.REQ["fighter"] == [("dex",), ("con",)], "владения и мультикласс")
ok("Ловкость 13, Телосложение 13" in need_row("Воитель") and not need_row("Воин"), "ширма, таблица мультикласса: " + need_row("Воитель"))
ok(L.class_word("Воин")["id"] == "fighter" and L.class_word("Воитель")["id"] == "fighter", "загрузка из LSS узнаёт класс по обоим названиям")
ok((2, c["subclass_label"]) in [(f[0], f[1]) for f in CD.FEATURES["fighter"]], "строка выбора подкласса переехала на 2 уровень")
# магия: другой порядок ячеек и список заклинаний
v = form("wizard")["v"]
v["magic"]["ability"], v["magic"]["drop"] = "cha", ["Огненный шар"]
ok(put("wizard", "", v).status_code == 302 and calc("wizard", 5)["spell"]["ability"] == "Харизма", f"волшебник колдует от Харизмы: {calc('wizard', 5)['spell']}")
ok("wizard" not in next(s for s in D.SPELLS if s["name"] == "Огненный шар")["classes"], "«Огненного шара» в списке волшебника больше нет")
for cid, sid in (("rogue", "assassin"), ("fighter", ""), ("wizard", "")):
    put(cid, sid, {}, "archived")
ok(snap() == was and D.CLASSES_BY_ID["fighter"]["name"] == "Воин" and "wizard" in next(s for s in D.SPELLS if s["name"] == "Огненный шар")["classes"], "все правки сняты: класс, подкласс и магия как в книге")

# название на «Скорость», но применяется действием: в окно «Действие» попадает; без пометки — пассивное
v = form("monk")["v"]
v["feats"] += [{"id": f"u{n}", "lvl": 1, "name": name, "desc": "Вы бежите.", "econ": econ, "from": "", "blocks": [], "nums": {}} for n, name, econ in ((91, "Скорость ветра", "action"), (92, "Скорость тени", "passive"))]
ok(put("monk", "", v).status_code == 302, "монаху добавлены два умения")
seen = [x["name"] for x in A.char_abilities({"calc": calc("monk", 3), "data": {"class": "monk", "level": 3}})]
ok("Скорость ветра" in seen and "Скорость тени" not in seen, f"умение с пометкой «действие» попадает в окно «Действие»: {seen[:6]}")
put("monk", "", {}, "archived")
ok(snap() == was, "монах снова как в книге")

# ---------------------------------------------------------------- 7. у каждого числа механики есть поле
FLAGS = set("hide one any opt always reveal free drop single once stack own_turn each keep half_any nr reaction pact turn full conc opt_dt pure imm mag fin sil noammo rage after self".split())
SKIP = {"lvl", "opts", "table", "table_die", "act.back.reaction", "act.back.pact", "die_up.was", "spell_add.lv", "trigger.temp_half"}          # уровень умения, варианты, длинные таблицы исходов


def twist(fd):
    """Другое значение поля — любое, лишь бы не книжное."""
    d, t = fd["d"], fd["t"]
    if t == "num":
        return {"k": "n", "plus": 7} if d != {"k": "n", "plus": 7} else {"k": "n", "plus": 8}
    if t == "dice":
        return ("1к4" if d != "1к4" else "1к6") if fd.get("text") else "9к9"
    if t in ("count", "int"):
        return 5 if d != 5 else 6
    if t == "six":
        return [21] * 6
    return next(str(o[0]) for o in fd["opts"] if str(o[0]) != d and o[0]) if t == "one" else d + " (правка)"


def numbers_in(v, path=()):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from numbers_in(x, path + (str(k),))
    elif isinstance(v, (list, tuple)):
        for n, x in enumerate(v):
            yield from numbers_in(x, path + (n,))
    elif v is not None and not isinstance(v, bool):
        try:
            seen = v(CO.context(11, {"str": 3, "dex": 2, "con": 2, "int": 4, "wis": 3, "cha": 1})) if callable(v) else v
        except Exception:                    # noqa: BLE001 — функции нужен целый герой: это не число
            return
        if isinstance(seen, (int, float)) and not isinstance(seen, bool) or isinstance(seen, str) and re.fullmatch(r"\d*к\d+([+-]\d+)?", seen):
            yield path, v


lost, broken, twice, ladders = {}, [], [], []
for (cid, sid), rows in CE.CLEAN.items():
    for r in rows:
        meta = r[3] if len(r) > 3 and isinstance(r[3], dict) else {}
        shown = BN.form(cid, sid, r)
        new = BN.apply(r, {fd["k"]: twist(fd) for fd in shown})
        said = [(fd.get("group"), fd["label"]) for fd in shown if fd["label"] != "И прибавить"]          # «И прибавить» стоит сразу под своими костями
        twice += [(cid, sid, r[1], x) for x in set(said) if said.count(x) > 1]
        ladders += [(cid, sid, r[1], fd["label"]) for fd in shown if isinstance(fd["d"], dict) and len(fd["d"].get("by") or []) > 11 and "haunted" != sid]
        table = {fd["k"] for fd in shown}
        for one, two in zip(CO._fx_list(meta.get("fx")), CO._fx_list(new.get("fx"))):
            have = dict(numbers_in(two))
            for path, v in numbers_in(one):
                key = ".".join(x for x in path if isinstance(x, str))
                own = key.split(".")[-1]
                bare = "by_slot" in path and not v or path[0] == "mate" and one["mate"][path[1]].get("forms") or own == "rounds" and one[path[0]][path[1]].get("until")          # ячейка без костей; у зверя из бестиария свой статблок; срок «до конца хода»
                if have.get(path) is v and not (own in FLAGS and v == 1 or key in table or own in SKIP or key in SKIP or any(x in SKIP for x in path) or bare):
                    lost.setdefault(key, []).append((cid, sid, r[1], v))
    if sid:
        try:
            F._look(cid, sid, 20, None)
        except Exception as e:               # noqa: BLE001
            broken.append((cid, sid, repr(e)))
ok(not lost, f"каждое число механики есть в форме «Изменить»: { {k: v[:2] for k, v in lost.items()} }")
ok(not twice, f"в одной группе нет двух полей с одной подписью: {twice[:4]}")
ok(not ladders, f"«2к10 + уровень» — кость и прибавка, а не лестница из 19 ступеней: {ladders[:4]}")
does = [x for f in F._look("ranger", "green_reaper", 3, None)["feats"] for x in f["does"]]
ok(any("+1к6 урона (яд) за ячейку от 1 круга" in x for x in does), f"в «Как увидит игрок» виден урон за ячейку: {does[:2]}")
ok(not broken, f"«Как увидит игрок» открывается у всех подклассов: {broken[:3]}")


def after_hit(cid, sid, lvl, name):
    """Строки «После попадания»: (кости, чем платят)."""
    src = {"weapon": 1, "melee": 1, "dmg": "1к8", "dtype": "рубящий", "name": "Меч"}
    return [(a["dice"], a["cost"]) for a in CR.data_addons(calc(cid, lvl, sid), src, {}, "", set(), {"marks": [], "tmarks": [], "toggles": {}}, slots=(1, 2, 3)) if a["name"].startswith(name)]


def nums(cid, sid, name, **kw):
    v = form(cid, sid)["v"]
    feat(v, name)["nums"].update(kw["n"])
    return put(cid, sid, v)


ok([x[0] for x in after_hit("artificer", "elemental_conduit", 9, "Оружие стихий")] == ["2к8", "3к8", "4к8"], "по книге: 2к8 за первый круг и по кости за каждый следующий")
nums("artificer", "elemental_conduit", "Оружие стихий", n={"on_hit.elemental.slot.die": "1к10", "on_hit.elemental.slot.first": {"k": "n", "plus": 3}, "on_hit.elemental.slot.cap": {"k": "n", "plus": 4}, "on_hit.elemental.slot.low": 2})
ok(after_hit("artificer", "elemental_conduit", 9, "Оружие стихий") == [("3к10", "ячейка 2 круга"), ("4к10", "ячейка 3 круга")], f"кость, число, круг и потолок — от Мастера: {after_hit('artificer', 'elemental_conduit', 9, 'Оружие стихий')}")
plus = lambda sid, cid, lvl: next(m["plus"] for m in CP.for_hero(calc(cid, lvl, sid), {}) if m.get("plus"))          # noqa: E731
ok(plus("griffon_knight", "fighter", 9) == {"ac": 2, "atk": 2, "save": 2, "hp": 20}, "грифон по книге: +2 и 20 хитов")
nums("fighter", "griffon_knight", "Верховой грифон", n={"mate.war_griffon.plus.hp": {"k": "lvl", "plus": 5}, "mate.war_griffon.plus.ac": {"k": "n", "plus": 4}})
ok(plus("griffon_knight", "fighter", 9) == {"ac": 4, "atk": 2, "save": 2, "hp": 14}, f"прибавки грифона — от Мастера: {plus('griffon_knight', 'fighter', 9)}")
nums("artificer", "creation_master", "Улучшенный боевой кулак", n={"num.inf_plus": {"k": "n", "plus": 3}})
ok(CD.scaling("artificer", "creation_master", 20), "справочник считает вещи с инфузиями после правки")
for cid, sid in (("artificer", "elemental_conduit"), ("fighter", "griffon_knight"), ("artificer", "creation_master")):
    put(cid, sid, {}, "archived")
ok(snap() == was, "архетипы снова как в книге")

# ---------------------------------------------------------------- 8. ошибки
v = form("monk")["v"]
v["saves"] = ["str"]
ok(put("monk", "", v).status_code == 400 and not CE.changed_place("monk"), "два спасброска обязательны: в игру не ушло")
gone = [r["id"] for r in q("SELECT id FROM own_classes")]
for n in gone:
    kind = "c" if q("SELECT kind FROM own_classes WHERE id = ?", (n,))[0]["kind"] == "class" else "s"
    gm.post(f"/ref/forge/my-{kind}{n}/delete", data={"csrf_token": gm.t})
ok(not q("SELECT 1 FROM own_classes") and snap() == was, "снятые правки можно удалить насовсем")
print("ALL OK")
