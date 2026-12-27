"""Мастерская классов (turntables/class_forge.py): свой класс и подкласс от формы до листа и боя; книжные классы не меняются."""
import json

from common import *
import seed
from turntables import speeds as SP
from turntables import class_forge as F, class_links as CL, class_options as CO, classes_data as C, dnd_data as D, forge_rules as R, inventory as I, multiclass as MC

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
camp = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
tor = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]


def b(t, **kw):
    return {"t": t, "id": kw.pop("id", "b1"), **kw}


def feat(lvl, name, *blocks, desc="Текст для игрока.", **kw):
    return {"lvl": lvl, "name": name, "desc": desc, "blocks": [dict(x, id=f"b{i}") for i, x in enumerate(blocks, 1)], **kw}


def store(kind, v, status="ready", rid=None, c=None):
    r = (c or gm).post(f"/ref/forge/{rid}" if rid else f"/ref/forge/new/{kind}", data={"csrf_token": (c or gm).t, "data": json.dumps(v, ensure_ascii=False), "status": status})
    return r


def ask(url, body):
    return gm.post(url, data={"csrf_token": gm.t, "body": json.dumps(body, ensure_ascii=False)})


def last():
    r = q("SELECT id, kind FROM own_classes ORDER BY id DESC LIMIT 1")[0]
    return F.PREFIX[r["kind"]] + str(r["id"])


def calc(cid, lvl, sid="", **kw):
    data = {"race": "dwarf", "class": cid, "subclass": sid, "level": lvl, "abilities_base": {"str": 16, "dex": 14, "con": 14, "int": 10, "wis": 15, "cha": 8}, "choices": kw.pop("choices", {}), **kw}
    return D.compute(data)


book = {c["id"]: json.dumps([D.compute({"class": c["id"], "level": n, "abilities_base": {a: 14 for a in R.SHORT}})["speed"] for n in (1, 5, 11)]) for c in D.CLASSES}
names = [c["name"] for c in D.CLASSES]

# ---------------------------------------------------------------- 1. вход и права
ok(gm.get("/ref/forge").status_code == 200 and pl.get("/ref/forge").status_code in (302, 403), "мастерская открывается Мастеру, игроку — нет")
for url in ("/ref/forge/new/class", "/ref/forge/new/subclass", "/ref/forge/new/class?like=monk", "/ref/forge/new/subclass?like=rogue/assassin"):
    ok(gm.get(url).status_code == 200, f"форма открывается: {url}")
ok(store("class", F.new_class(), c=pl).status_code in (302, 403) and not q("SELECT 1 FROM own_classes"), "игрок сохранить класс не может")

# ---------------------------------------------------------------- 2. свой класс с нуля
keeper = dict(F.new_class(), name="Страж маяка", icon="u-sun", desc="Хранит огонь, который не гаснет.", main=["wis"], hit_die=10, saves=["con", "wis"],
              fixed=["armor:light", "armor:medium", "armor:shield", "weapon:simple", "weapon:longsword"], skill_count=2, skill_list=["perception", "insight", "survival"], sub_label="Огонь маяка",
              sub_level=3, choices=[{"n": 1, "pool": ["artisan"]}], mc_req=["wis"], mc_fixed=["armor:light"],
              cols=[{"name": "Кость света", "vals": ["1к4", "", "", "", "1к6", "", "", "", "", "", "1к8"]}],
              feats=[feat(1, "Искра маяка", b("res", max={"k": "prof", "plus": 0}, reset="long"), b("hit", when="weapon", per="turn", dice={"col": "Кость света"}, dt="излучение", use="u1.b1"), id="u1"),
                     feat(2, "Луч", b("res", name="Лучи", max={"by": [[2, 1], [6, 2]]}, reset="short"),
                          b("act", econ="action", effect="damage", dice={"by": [[2, "2к6"], [9, "4к6"]]}, plus="wis", dt="огонь", save="dex", dc="wis", half=True, area="линия 30 фт.", use="u2.b1"), id="u2"),
                     feat(3, "Закалка", b("num", what="hp_lvl", v={"k": "n", "plus": 1}), b("num", what="fly", v={"k": "n", "plus": 30}), b("num", what="burrow", v={"k": "n", "plus": 15}), b("def", resist=["fire"], conds=["blinded"])),
                     feat(4, "Светлый взгляд", b("note", rows=[{"to": "sk:perception", "text": "при свете — с преимуществом"}]), b("prof", fixed=["skill:perception", "tool:navigators-tools"], expert_n=1)),
                     feat(5, "Дополнительная атака", b("atk", n="2")),
                     feat(6, "Тропы света", b("pick", name="Тропа", n={"by": [[6, 1], [10, 2]]}, items=[
                         {"name": "Тёплый свет", "desc": "Лечит.", "blocks": [b("num", what="speed", v=10)]},
                         {"name": "Резкий свет", "desc": "Слепит.", "blocks": [b("act", econ="bonus", effect="none", save="con", cond="blinded", dur="end")]}])),
                     feat(7, "Стена света", b("stance", econ="bonus", dur="10", resist=["necrotic"], ac=2, adv=["sv:wis"])),
                     feat(9, "Отсвет", b("react", effect="reduce", on="ally", dice="1к10", plus="wis"), b("trig", on="zero", do="one", use="u1.b1")),
                     feat(10, "Песнь дозора", b("spells", way="always", rows=[{"lvl": 10, "names": ["Щит веры", "Благословение"]}]), b("grow", name="Дозорных", v={"by": [[10, "3"], [15, "5"]]}))])
res = store("class", keeper)
ok(res.status_code == 302, "класс из всех кирпичей сохраняется без ошибок: " + re.sub(r"\s+", " ", " ".join(re.findall(r'class="cf-err[^"]*"[^>]*>(.*?)</', res.get_data(as_text=True), re.S)))[:400])
cid = last()
ok([c["name"] for c in D.CLASSES] == names + ["Страж маяка"], "класс стоит в списке после книжных")
one = calc(cid, 1)
ok(one["hp"] == 10 + 3 and one["class_name"] == "Страж маяка", "хиты по своей кости к10")
six = calc(cid, 6)
ok(C.attacks(cid, "", 4) == 1 and C.attacks(cid, "", 5) == 2, "две атаки с 5 уровня")
ok(six["hp"] == 10 + 5 * 6 + 6 * 3 + 6, "+1 хит за уровень от «Закалки»")
res_ = {r[1]: r[2] for r in D.resource_presets({"class": cid, "level": 6}, six)}
ok(res_.get("Искра маяка") == 3 and res_.get("Лучи") == 2, f"счётчики растут с уровнем и мастерством: {res_}")
hit = next(h for h in six["fx"]["on_hit"] if h["src"] == "Искра маяка")
ok(hit["dice"] == "1к6" and hit["res"] == "c1_u1_b1", "кость урона — из столбца таблицы уровней, тратит свой счётчик")
act = next(a for a in six["fx"]["act"] if a["name"] == "Луч")
ok(act["dice"] == "2к6+2" and act["dc"] == 8 + 3 + 2, f"действие: кости с прибавкой и Сл 13: {act['dice']} {act['dc']}")
ok("огонь" in " ".join(six["fx"]["resist"]) and "ослеп" in " ".join(six["fx"]["immune"]).lower(), f"сопротивление и иммунитет: {six['fx']['resist']} {six['fx']['immune']}")
ok(any("30 фт." in m for m in six["fx"]["move"]), "полёт")
ways = {m["k"]: m["ft"] for m in SP.reckon(SP.of_hero(six))["modes"]}
ok(ways["fly"] == 30 and ways["burrow"] == 15, f"полёт и копание из мастерской — отдельные скорости героя: {ways}")
ok("c1_u6_b1" in six["slots"] and six["slots"]["c1_u6_b1"]["n"] == 1 and calc(cid, 10)["slots"]["c1_u6_b1"]["n"] == 2, "свой выбор: одна тропа на 6 уровне, две на 10")
picked = calc(cid, 6, choices={"c1_u6_b1": ["v1"]})
ok(picked["speed"] == six["speed"] + 10, "вариант выбора со своей механикой: скорость +10")
ten = calc(cid, 10)
ok({"Щит веры", "Благословение"} <= {s["name"] for s in ten["spells"]} or ten["fx"].get("always"), "заклинания умения приходят сами")
ok(dict(C.scaling(cid, "", 11, {a: 0 for a in R.SHORT}))["Кость света"] == "1к8" and dict(C.scaling(cid, "", 15, {a: 0 for a in R.SHORT}))["Дозорных"] == "5", "столбцы таблицы и «Растёт с уровнем» видны в листе")
ok(MC.REQ[cid] == [("wis",)] and MC.PROF[cid][0] == ["armor:light"], "мультикласс: требование и владения")

# ---------------------------------------------------------------- 3. страницы с этим классом
ok(cid in pl.get("/character/new").get_data(as_text=True), "класс есть в создании героя")
ok("Страж маяка" in pl.get("/ref/classes").get_data(as_text=True) and pl.get(f"/ref/classes/{cid}").status_code == 200, "и в справочнике")
d = json.loads(q("SELECT data FROM characters WHERE id=?", (tor,))[0]["data"])
for lvl in (1, 3, 6, 10, 20):
    d2 = {**d, "class": cid, "subclass": "", "level": lvl, "choices": {}, "spell_ids": [], "prepared_ids": []}
    d2.pop("class_path", None)
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d2, ensure_ascii=False), tor))
    for url in (f"/character/{tor}", f"/character/{tor}/edit", f"/character/{tor}/print"):
        r = gm.get(url)
        ok(r.status_code in (200, 302), f"{url} на {lvl} уровне: {r.status_code}")
    if lvl in (1, 3, 6):
        gm.post(f"/campaign/{camp}/levelup", data={"csrf_token": gm.t, "pc": [tor]})
        lid = q("SELECT id FROM levelups ORDER BY id DESC LIMIT 1")[0]["id"]
        r = gm.get(f"/levelup/{lid}")
        ok(r.status_code == 200 and "Страж маяка" in r.get_data(as_text=True), f"повышение {lvl} → {lvl + 1}")
        gm.post(f"/levelup/{lid}/cancel", data={"csrf_token": gm.t})

# ---------------------------------------------------------------- 4. удалить и в черновик нельзя, пока есть герой
r = gm.post(f"/ref/forge/{cid}/delete", data={"csrf_token": gm.t}, follow_redirects=True).get_data(as_text=True)
ok("Удалить нельзя" in r and cid in D.CLASSES_BY_ID, "класс героя не удаляется")
ok(store("class", keeper, "draft", cid).status_code == 400, "и в черновик не уходит")
ok(store("class", keeper, "archived", cid).status_code == 302 and D.CLASSES_BY_ID[cid].get("off") and calc(cid, 6)["hp"] == six["hp"], "архив: у героя всё работает")
from turntables import book_rules as BR, briefs, levelup_view, lss_import, reference, zero_flow
ref_ids = lambda: [i["id"] for i in reference.classes_items({})]      # noqa: E731
with A.app.test_request_context():
    camp = A.rules_of({})
    own = next(c for c in D.CLASSES if c["id"] == cid)
    ok(cid in camp["classes_banned"] and cid not in camp["classes_off"] and cid not in ref_ids() and cid not in [c["id"] for c in zero_flow.options(camp)["class"]]
       and cid not in reference.CLASS and lss_import.class_word(own["name"]) is None, "архив: нигде не предлагается — справочник, записки, загрузка файла")
    ok(not BR.problems(camp, None, own, None) and all(i["id"] != cid for i in BR.page()["rb_items"]), "и лист не ругается, и в настройках кампании его нет")
ok(store("class", keeper, "ready", cid).status_code == 302 and not D.CLASSES_BY_ID[cid].get("off"), "вернули из архива")
with A.app.test_request_context():
    ok(cid in ref_ids() and cid not in A.rules_of({})["classes_banned"] and lss_import.class_word(own["name"])["id"] == cid
       and any(i["id"] == cid and i["kind"] == "class" for i in BR.page()["rb_items"]), "снова в справочнике и в настройках кампании")
page = gm.get(f"/ref/classes/{cid}").get_data(as_text=True)
ok(f"/ref/forge/{cid}" in page and "</svg> Своё</span>" in page, "справочник: «Изменить» у своего класса")
ok("/ref/forge/new/subclass?like=rogue/thief" in gm.get("/ref/classes/rogue").get_data(as_text=True).replace("%2F", "/"), "справочник: «Свой на основе» у книжного подкласса")

# ---------------------------------------------------------------- 5. свой подкласс: у книжного и у своего класса
shade = dict(F.new_subclass("rogue"), name="Полуночник", desc="Стрелок из темноты.", feats=[
    feat(3, "Чёрный порох", b("prof", fixed=["weapon:martial"]), b("res", max=2, reset="short"), b("hit", when="ranged", per="turn", save="dex", dc="dex", cond="prone", until="start", use="u1.b2"), id="u1"),
    feat(9, "Ликвидация", **{"from": "rogue|assassin|3|Ликвидация"})])
ok(store("subclass", shade).status_code == 302, "подкласс плута сохраняется")
sid = last()
ok(any(s["id"] == sid for s in D.CLASSES_BY_ID["rogue"]["subclasses"]), "подкласс стоит у плута")
r3 = calc("rogue", 9, sid)
ok(r3["subclass"]["name"] == "Полуночник" and any(h.get("save") for h in r3["fx"]["on_hit"]), "спасбросок цели после выстрела")
ok(CL.level("rogue", sid, 9, "rogue", "Ликвидация", "assassin") == 9 and not CL.level("rogue", sid, 8, "rogue", "Ликвидация", "assassin"), "взятое из книги умение действует со своего уровня")
fire = dict(F.new_subclass(cid), name="Белый огонь", desc="Светит дальше всех.", feats=[feat(3, "Белое пламя", b("num", what="init", v={"k": "wis", "plus": 0}))])
ok(store("subclass", fire).status_code == 302 and calc(cid, 3, last())["initiative"] != calc(cid, 3)["initiative"], "подкласс своего класса: инициатива от Мудрости")
own_sub = last()
r = gm.post(f"/ref/forge/{cid}/delete", data={"csrf_token": gm.t}, follow_redirects=True).get_data(as_text=True)
ok("Удалить нельзя" in r, "класс со своими подклассами не удаляется")

# ---------------------------------------------------------------- 6. магия
mage = dict(F.new_class(), name="Хранитель рун", main=["int"], saves=["int", "wis"], hit_die=6, skill_count=2, skill_list=["arcana", "history"],
            magic=dict(F.new_magic(), kind="own", ability="int", prep="prepared", cantrips={"by": [[1, 2]]}, slots={"by": [[1, "2"], [3, "3/1"], [9, "4/3/2"]]}, lists=["wizard"], schools=["Воплощение"],
                       add=["Лечение ран"]), feats=[feat(1, "Руны", b("expanded", rows=[{"lvl": 1, "names": ["Благословение"]}]))])
ok(store("class", mage).status_code == 302, "класс со своей таблицей ячеек сохраняется")
mid = last()
ok(D.spell_slots(mid, "", 3)[0] == [3, 1] and D.max_spell_level(mid, "", 9) == 3 and D.spell_slots(mid, "", 2)[0] == [2], "ячейки — по своей таблице")
mine = {s["name"] for s in D.SPELLS if mid in s["classes"]}
ok("Огненный шар" in mine and "Лечение ран" in mine and "Щит" not in mine, "список: воплощение волшебника плюс добавленное")
ok(gm.get(f"/ref/classes/{mid}").status_code == 200, "страница класса с магией")
pact = dict(mage, name="Должник", magic=dict(mage["magic"], kind="pact", prep="known", known={"by": [[1, 2], [5, 6]]}, schools=[]))
ok(store("class", pact).status_code == 302 and D.spell_slots(last(), "", 5)[1], "магия договора")
drop = last()

# ---------------------------------------------------------------- 7. на основе книжных: те же числа, что у книжного
for bid in [c["id"] for c in D.CLASSES if not c.get("own")]:
    v, errors = F.clean("class", F.like_class(bid))
    ok(not errors, f"{bid}: форма «на основе» без ошибок: {errors[:3]}")
    with A.app.app_context():
        rid = F.save(A.get_db(), "class", v, "ready")
    for lvl in (1, 5, 11, 20):
        base = {"race": "dwarf", "level": lvl, "abilities_base": {"str": 15, "dex": 15, "con": 14, "int": 13, "wis": 13, "cha": 12}}
        a_, b_ = D.compute({"class": bid, **base}), D.compute({"class": rid, **base})
        same = lambda c_, i: (c_["hp"], str(I.armor_class([], c_)), c_["speed"], c_["initiative"], C.attacks(i, "", lvl), D.spell_slots(i, "", lvl), sorted((r[1], r[2], r[3]) for r in D.resource_presets({"class": i, **base}, c_)), (c_.get("spell") or {}).get("dc"))
        ok(same(a_, bid) == same(b_, rid), f"{bid} и его копия на {lvl} уровне: {same(a_, bid)} / {same(b_, rid)}")
    table = lambda i: {k: n for k, n in C.scaling(i, "", 11, {a: 2 for a in R.SHORT}) if n != "0" and "входят в известные" not in k}
    ok(table(bid) == table(rid), f"{bid}: строки «Растёт с уровнем» те же")
    r = gm.post(f"/ref/forge/{rid}/delete", data={"csrf_token": gm.t})
    ok(rid not in D.CLASSES_BY_ID and rid not in C.FEATURES and rid not in CL.TAKEN, f"{bid}: копия удалена без следа")

# ---------------------------------------------------------------- 8. ошибки формы и предпросмотр
bad = dict(F.new_class(), name="Воин", feats=[feat(1, "Пустое", b("hit"), desc="")])
r = store("class", bad)
page = r.get_data(as_text=True)
ok(r.status_code == 400 and "уже есть" in page and "впишите урон" in page and "главную характеристику" in page, "ошибки названы по местам")
ok(store("class", dict(bad, name="Недописанный"), "draft").status_code == 302 and last() not in D.CLASSES_BY_ID, "недописанное хранится черновиком и в игру не идёт")
r = ask("/ref/forge/look", {"kind": "class", "v": keeper, "rid": cid, "level": 10}).get_json()
ok(r["ok"] and r["look"]["feats"] and "my-c0" not in D.CLASSES_BY_ID and not CO.OPTIONS.get("c0_u6_b1"), "предпросмотр считает и убирает за собой")
r = ask("/ref/forge/look", {"kind": "class", "v": {"name": "x"}, "level": 3}).get_json()
ok(r["errors"], "предпросмотр пустой формы называет, чего не хватает")
ok(ask("/ref/forge/take", {"refs": ["rogue||1|Скрытая атака"]}).get_json()["feats"][0]["name"] == "Скрытая атака", "взять из книги")

# ---------------------------------------------------------------- 9. карандаш правит саму запись
from turntables import full_texts as FT
with A.app.app_context():
    FT.save(A.get_db(), f"c:{cid}:2:Луч", "full", "Новый текст луча.", 1)
ok(next(f for f in C.FEATURES[cid] if f[1] == "Луч")[2] == "Новый текст луча." and "Новый текст луча." in q("SELECT data FROM own_classes WHERE id=1")[0]["data"], "правка с листа ложится в запись мастерской")

# ---------------------------------------------------------------- 10. «Как применяется» выбрано в форме — текст не угадывается
kinds = [e for e, _ in R.ECON if e]
v, errors = F.clean("subclass", dict(F.new_subclass("rogue"), name="Проба применения", feats=[feat(3, f"Проба {e}", econ=e, desc="Реакцией вы сильны.") for e in kinds] + [feat(3, "Проба текста", desc="Реакцией вы сильны.")]))
ok(not errors, f"форма принята: {errors[:3]}")
with A.app.app_context():
    sid = F.save(A.get_db(), "subclass", v, "ready")
got = {f[1]: C.activation(f[1], f[2], f[3]) for f in C.features_up_to("rogue", sid, 3) if f[1].startswith("Проба")}
ok(got == {**{f"Проба {e}": e for e in kinds}, "Проба текста": "reaction"}, f"умение применяется, как выбрал Мастер: {got}")

# заглавная буква в начале фразы ничего не меняет
said = {"Бонусным действием вы поёте.": "bonus", "Вы поёте. Бонусным действием вы умолкаете.": "bonus", "Действием вы поёте.": "action", "Реакцией вы поёте.": "reaction",
        "Раз за короткий отдых вы поёте.": "special", "Вы поёте.": "passive"}
ok({t: C.activation("Проба", t) for t in said} == said, "«Бонусным действием…» в начале фразы — бонусное, «Реакцией…» — реакция")

# ---------------------------------------------------------------- 11. книжные классы не изменились
now = {c["id"]: json.dumps([D.compute({"class": c["id"], "level": n, "abilities_base": {a: 14 for a in R.SHORT}})["speed"] for n in (1, 5, 11)]) for c in D.CLASSES if not c.get("own")}
ok(now == book, "книжные классы считаются как прежде")
print("ALL OK")
