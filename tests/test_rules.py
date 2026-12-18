"""Правила D&D 5e (2014) в расчётах и повышении уровня — по аудиту правил."""
import json
from common import *
from turntables import classes_data as C  # noqa: E402
from turntables import dnd_data as D  # noqa: E402
from turntables import inventory  # noqa: E402
from turntables import tracker  # noqa: E402
from werkzeug.datastructures import MultiDict  # noqa: E402

gm = client("gm", admin=True)
cid = q("SELECT id FROM campaigns LIMIT 1")[0]["id"]


def calc(**data):
    return D.compute(A.clean_character_data(data))


def score(cal, ab):
    return next(a["score"] for a in cal["abilities"] if a["id"] == ab)


def levelup(data, form):
    """Повышение через настоящий обработчик: (код ответа, сохранённые данные, расчёт)."""
    ch = x("INSERT INTO characters (campaign_id, owner_id, name, data, created_at, updated_at, updated_by)"
           " VALUES (?, 1, 'Проба', ?, ?, ?, 1)", (cid, json.dumps(A.clean_character_data(data)), A.now(), A.now()))
    lid = x("INSERT INTO levelups (campaign_id, character_id, from_level, created_at) VALUES (?, ?, ?, ?)",
            (cid, ch, data["level"], A.now()))
    # недобор заклинаний здесь не проверяется (это test_choice_debts) — «выберу позже»
    r = gm.post(f"/levelup/{lid}", data={"csrf_token": gm.t, "hp_mode": "avg", "defer_choices": "1", **form})
    saved = json.loads(q("SELECT data FROM characters WHERE id = ?", (ch,))[0]["data"])
    return r.status_code, saved, D.compute(saved)


def plan(data):
    d = A.clean_character_data(data)
    return A.levelup_plan({"id": 0, "name": "Проба", "data": d, "calc": D.compute(d), "owner_id": 1})


# R06 — увеличение характеристик не выше 20
wiz = {"class": "wizard", "subclass": "evocation", "level": 3}
code, _, cal = levelup({**wiz, "abilities_base": {"int": 20}}, {"asi_mode": "plus2", "a1": "int"})
ok(code == 200 and cal["level"] == 3 and score(cal, "int") == 20, "R06: «+2» к ИНТ 20 отклонено — уровень не повышен")
code, _, cal = levelup({**wiz, "abilities_base": {"int": 19}}, {"asi_mode": "plus2", "a1": "int"})
ok(code == 200 and score(cal, "int") == 19, "R06: «+2» к ИНТ 19 отклонено (было бы 21)")
code, _, cal = levelup({**wiz, "abilities_base": {"int": 19}}, {"asi_mode": "plus11", "a1": "int", "a2": "con"})
ok(code == 302 and cal["level"] == 4 and score(cal, "int") == 20 and score(cal, "con") == 11, "R06: «+1/+1» к ИНТ 19 — ровно 20")
code, _, cal = levelup({**wiz, "abilities_base": {"int": 18}}, {"asi_mode": "plus2", "a1": "int"})
ok(code == 302 and score(cal, "int") == 20, "R06: «+2» к ИНТ 18 — 20")
code, _, cal = levelup({**wiz, "abilities_base": {"str": 20}}, {"asi_mode": "feat", "feat": "athlete", "feat_asi": "str"})
ok(code == 200 and cal["level"] == 3, "R06: +1 от «Атлета» к СИЛ 20 отклонён — можно взять ЛОВ")
code, saved, cal = levelup({**wiz, "abilities_base": {"str": 20}}, {"asi_mode": "feat", "feat": "athlete", "feat_asi": "dex"})
ok(code == 302 and score(cal, "dex") == 11 and "athlete" in saved["feats"], "R06: «Атлет» с +1 к ЛОВ — принят")

# R08 — «Дикий чемпион»
for lv, want in ((19, 20), (20, 24)):
    cal = calc(**{"class": "barbarian", "level": lv, "abilities_base": {"str": 20, "con": 20}})
    ok(score(cal, "str") == want and score(cal, "con") == want, f"R08: варвар {lv} ур. с СИЛ/ТЕЛ 20 — {want}")
cal = calc(**{"class": "barbarian", "level": 20, "abilities_base": {"str": 16, "con": 22}})
ok(score(cal, "str") == 20 and score(cal, "con") == 24, "R08: +4, но не выше 24")
hp20 = calc(**{"class": "barbarian", "level": 20, "abilities_base": {"con": 20}})["hp"]
ok(hp20 == 12 + 7 + 19 * (7 + 7), "R08: хиты считаются с ТЕЛ 24 (+7 за уровень)")

# R09 — «Тайны магии» входят в известные по таблице (у барда уже выбрано всё положенное — долгов нет)
def bard_spells(cantrips, known, max_level):
    return [s["id"] for s in D.SPELLS if "bard" in s["classes"] and s["level"] == 0][:cantrips] + \
        [s["id"] for s in D.SPELLS if "bard" in s["classes"] and 1 <= s["level"] <= max_level][:known]
p = plan({"class": "bard", "subclass": "valor", "level": 9, "spell_ids": bard_spells(3, 12, 5)})
ok(p["new_spells"] == 0 and p["new_cantrips"] == 1 and ("magic_secrets", 2) in [(k["set"], k["need"]) for k in p["picks"]],
   "R09: бард 9 → 10 — только 2 «Тайны магии», обычных заклинаний сверх таблицы нет")
p = plan({"class": "bard", "subclass": "lore", "level": 5, "spell_ids": bard_spells(3, 8, 3)})
ok(p["new_spells"] == 1 and ("lore_secrets", 2) in [(k["set"], k["need"]) for k in p["picks"]],
   "R09: Коллегия знаний 5 → 6 — 1 обычное и 2 «Дополнительные тайны» сверх")
sc = dict(C.scaling("bard", "valor", 10, {}))
ok(sc["Известных заклинаний"] == "12" and sc["Тайны магии (входят в известные по таблице)"] == "2", "R09: в листе 12 обычных + 2 тайны = 14")
ok(D.client_data()["spell_counts"]["known"]["bard"][17] == 16, "R09: конструктор барда 18 ур. — 16 обычных (22 − 6 тайн)")

# R10 — «Тьма» теневого чародея
names = lambda cal: {s["en"] for s in cal["spells"]}  # noqa: E731
ok("Darkness" not in names(calc(**{"class": "sorcerer", "subclass": "shadow", "level": 2})), "R10: на 2 ур. «Тьмы» ещё нет")
ok("Darkness" in names(calc(**{"class": "sorcerer", "subclass": "shadow", "level": 3})), "R10: с 3 ур. «Тьма» в заклинаниях")

# R11 — спасбросок от смерти с бонусом
def death(roll, bonus, f=0):
    st = tracker.normalize({"hp": 0, "death": {"s": 0, "f": f}})
    notes = []
    tracker.apply(st, tracker.Ctx("Монах", hp_max=30), A._OpForm(op="death_roll", roll=str(roll), bonus=str(bonus)), notes)
    return st, " ".join(notes)
st, log = death(5, 5)
ok(st["death"] == {"s": 1, "f": 0} and "5 + 5 = 10" in log, "R11: 5 + 5 = 10 — успех, в логе сумма")
st, _ = death(9, 0)
ok(st["death"]["f"] == 1, "R11: 9 без бонуса — провал")
st, _ = death(1, 10)
ok(st["death"]["f"] == 2, "R11: 1 на кубике — два провала при любом бонусе")
st, _ = death(12, -3)
ok(st["death"]["f"] == 1, "R11: 12 − 3 = 9 — провал")
ok(calc(**{"class": "monk", "level": 14})["death_save_n"] == 5 and calc(**{"class": "monk", "level": 13})["death_save_n"] == 0,
   "R11: «Алмазная душа» (14 ур.) даёт бонус мастерства к спасброску от смерти")

# R12 — подготовка изобретателя: половина уровня вниз
for lv, want in ((1, "3"), (3, "4"), (4, "5"), (20, "13")):
    got = dict(C.scaling("artificer", "alchemist", lv, {"int": 3}))["Готовите заклинаний"]
    ok(got == want, f"R12: изобретатель {lv} ур. с ИНТ +3 готовит {want}")

# R13 — пассивные с компетентностью
cal = calc(**{"class": "rogue", "level": 5, "skills": ["insight", "investigation"], "expertise": ["insight", "investigation"]})
ok(cal["passive_insight"] == 16 and cal["passive_investigation"] == 16, "R13: плут 5 с компетентностью — пассивные 16 и 16")
cal = calc(**{"class": "bard", "level": 2})
ok(cal["passive_insight"] == 11, "R13: «Мастер на все руки» входит в пассивную Проницательность")

# R14 — вписанный вручную максимум хитов растёт
code, saved, cal = levelup({**wiz, "level": 2, "hp_max": "20"}, {})
ok(code == 302 and saved["hp_max"] == "24" and cal["hp"] == 24, "R14: ручной максимум 20 + прибавка 4 = 24")
code, saved, cal = levelup({**wiz, "level": 2, "hp_max": "20"}, {"hp_manual": "auto"})
ok(code == 302 and not saved.get("hp_max") and cal["hp"] == 14, "R14: «перейти на расчёт сайта» — максимум по расчёту")

# R15 — пропущенные заклинания есть в каталоге
for en in ["Arcane Gate", "Blade Ward", "Blinding Smite", "Chromatic Orb", "Cloud of Daggers", "Conjure Volley", "Cordon of Arrows",
           "Friends", "Hail of Thorns", "Lightning Arrow", "Power Word Heal", "Swift Quiver", "Telepathy", "Thorn Whip",
           "Thunderous Smite", "Tsunami", "Witch Bolt", "Absorb Elements"]:
    assert D.spell_by_en(en), en
ok(len(D.SPELLS_BY_ID) == len(D.SPELLS), "R15: 18 заклинаний добавлены, id не повторяются")
ok(f"В списке {len(D.SPELLS)} заклинаний" in gm.get("/character/new").get_data(as_text=True), "конструктор показывает настоящее число заклинаний")

# R22 — «Доспех магической силы» доступен со 2 ур.
ok("armor_magical_strength" in [i["id"] for i in plan({"class": "artificer", "subclass": "alchemist", "level": 1})["infusions"]],
   "R22: «Доспех магической силы» — среди инфузий 2-го уровня")

# R30 — «Архидруид»
res = lambda lv: dict((k, m) for k, _, m, _ in D.resource_presets({"class": "druid", "level": lv}, calc(**{"class": "druid", "level": lv})))  # noqa: E731
ok(res(19)["wildshape"] == 2 and res(20)["wildshape"] == 99, "R30: друид 20 ур. — дикий облик без ограничений (∞)")

# R34 — смысл кратких описаний
txt = {f[1]: f[2] for f in C.FEATURES["barbarian"] + C.FEATURES["druid"]}
ok("в этом ходу совершаете рукопашные атаки оружием, использующие Силу, с преимуществом" in txt["Безрассудная атака"], "R34: «Безрассудная атака» — на все рукопашные атаки по Силе в ходу")
ok("но не можете обеспечить материальные компоненты" in txt["Заклинания зверя"], "R34: «Заклинания зверя» — без материальных компонентов")

# R35 — снаряжение Книги игрока
gear = {g["name"] for g in inventory.EQUIPMENT["gear"]}
for n in ["Рюкзак", "Спальник", "Трутница", "Бурдюк", "Инструменты кузнеца", "Лютня", "Набор травника",
          "Магическая фокусировка: сфера", "Священный символ: реликварий", "Фокусировка друидов: тисовая палочка", "Набор путешественника"]:
    assert n in gear, n
ok(len({g["id"] for g in inventory.EQUIPMENT["gear"]}) == len(inventory.EQUIPMENT["gear"]) == len(gear), "R35: снаряжение без повторов id и названий")
pack = inventory.catalog_form("набор путешественника")
ok(pack and "Рюкзак, спальник" in pack["notes"] and pack["weight"] == "59", "R35: набор из справочника — с составом в заметках и весом")
# R19 — школы Мистического рыцаря и Мистического ловкача
byen = lambda en: D.spell_by_en(en)["id"]  # noqa: E731
def lu_spells(sub, lv, have=()):
    return {sp["id"]: sp for sp in plan({"class": "fighter" if sub == "eldritch" else "rogue", "subclass": sub, "level": lv,
                                         "spell_ids": list(have)})["spells"]}
ek4 = lu_spells("eldritch", 3, [byen("Shield"), byen("Detect Magic")])   # свободный выбор 3 ур. уже занят Обнаружением магии
ok(ek4 and all(s["level"] == 0 or s["school"] in ("Ограждение", "Воплощение") for s in ek4.values()),
   "R19: рыцарь 3 → 4 — без свободного выбора только ограждение/воплощение (и заговоры)")
ok(byen("Magic Missile") in ek4 and byen("Sleep") not in ek4 and byen("Identify") not in ek4,
   "R19: рыцарю предлагают Волшебную стрелу, но не Усыпление и Опознание")
ok(byen("Fire Bolt") in ek4 and byen("Mage Hand") in ek4, "R19: заговоры рыцаря — любых школ")
at4 = lu_spells("arcane_trickster", 3, [byen("Charm Person"), byen("Identify")])
ok(byen("Sleep") in at4 and byen("Disguise Self") in at4 and byen("Shield") not in at4 and byen("Magic Missile") not in at4,
   "R19: ловкачу — очарование/иллюзия, не ограждение/воплощение")
ek8 = lu_spells("eldritch", 7, [byen("Shield")])
ok(byen("Sleep") in ek8 and ek8[byen("Sleep")].get("exception"), "R19: на 8 ур. появляется свободный выбор, спелл помечен «исключение»")
ek8b = lu_spells("eldritch", 7, [byen("Shield"), byen("Sleep"), byen("Detect Magic")])
ok(byen("Identify") not in ek8b, "R19: исключения исчерпаны (3 и 8 ур. заняты) — другие школы закрыты")
st = D.third_school_status("eldritch", 7, [byen("Shield"), byen("Sleep")])
ok(st["free"] == 1 and st["left"] == 0 and st["off"] == [byen("Sleep")], "R19: счётчик исключений рыцаря 8 ур.")
st = D.third_school_status("eldritch", 7, [byen("Shield"), byen("Sleep"), byen("Identify")])
ok(st["left"] == 0 and len(st["off"]) == 2, "R19: избыток исключений виден в счётчике")
ok(D.third_school_status("wizard", 7, []) is None, "R19: у других подклассов ограничения нет")
base = {"class": "fighter", "subclass": "eldritch", "level": 3, "abilities_base": {"int": 16},
        "choices": {"fstyle": ["defense"]}}   # боевой стиль взят на 1 ур., иначе повышение отклоняется по другой причине
code, saved, cal = levelup({**base, "spell_ids": [byen("Shield"), byen("Detect Magic")]}, {"asi_mode": "plus2", "a1": "int", "spell": [byen("Sleep")]})
ok(code == 302 and byen("Sleep") not in saved["spell_ids"], "R19: POST с Усыплением у рыцаря 3 → 4 — заклинание не принято (отбрасывается)")
code, saved, cal = levelup({**base, "spell_ids": [byen("Shield"), byen("Detect Magic")]}, {"asi_mode": "plus2", "a1": "int", "spell": [byen("Magic Missile")]})
ok(code == 302 and byen("Magic Missile") in saved["spell_ids"], "R19: POST с Волшебной стрелой принят")
# R20, R28 — квоты по кругам у особых выборов
def opts(set_id, data):
    d = A.clean_character_data(data)
    return {o["id"] for o in A.pick_options(set_id, {}, D.compute(d), d)}
bk = [byen("Shield"), byen("Magic Missile"), byen("Sleep"), byen("Fireball"), byen("Counterspell"), byen("Haste")]
w18 = {"class": "wizard", "subclass": "evocation", "level": 18, "spell_ids": bk}
o1, o2, o3 = opts("spell_mastery", w18), opts("spell_mastery2", w18), opts("signature", w18)
ok(o1 == {byen("Shield"), byen("Magic Missile"), byen("Sleep")}, "R20: «Мастерство заклинателя», 1 круг — только из книги")
ok(all(D.SPELLS_BY_ID[x]["level"] == 1 for x in o1) and all(D.SPELLS_BY_ID[x]["level"] == 2 for x in o2) and byen("Fireball") not in o1 | o2,
   "R20: круги не смешиваются, не из книги не предлагается")
ok(o3 == {byen("Fireball"), byen("Counterspell"), byen("Haste")}, "R20: «Фирменные заклинания» — 3 круг из книги")
ok(not opts("spell_mastery", {**w18, "spell_ids": []}), "R20: пустая книга — выбора нет")
am = {"class": "cleric", "subclass": "arcana", "level": 17}
ok(all(D.SPELLS_BY_ID[x]["level"] == lv for st_, lv in (("arcana_mastery", 6), ("arcana_mastery7", 7), ("arcana_mastery8", 8), ("arcana_mastery9", 9))
       for x in opts(st_, am)), "R28: «Мастерство магии» — по набору на каждый круг 6, 7, 8, 9")
ok(sum(p["n"] for f in C.features_at("cleric", "arcana", 17) if f[3] for p in f[3].get("picks", []) if p["set"].startswith("arcana_mastery")) == 4,
   "R28: всего четыре заклинания — по одному на круг")
# R29 — «Стихийный адепт» можно брать повторно с другим видом урона
w7 = {"class": "wizard", "subclass": "evocation", "level": 7, "feats": ["elemental_adept"], "choices": {"elemental_type": ["fire"]}}
ok(A.clean_character_data({**w7, "feats": ["elemental_adept", "elemental_adept", "alert"]})["feats"].count("elemental_adept") == 2,
   "R29: повторы «Стихийного адепта» сохраняются, прочие черты не дублируются")
ok(A.clean_character_data({"feats": ["alert", "alert"]})["feats"] == ["alert"], "R29: обычные черты по-прежнему без повторов")
code, saved, cal = levelup(w7, {"asi_mode": "feat", "feat": "elemental_adept", "feat_elem": "fire"})
ok(code == 200 and cal["level"] == 7, "R29: тот же вид урона повторно отклонён")
code, saved, cal = levelup(w7, {"asi_mode": "feat", "feat": "elemental_adept", "feat_elem": "cold"})
ok(code == 302 and saved["feats"].count("elemental_adept") == 2 and saved["choices"]["elemental_type"] == ["fire", "cold"],
   "R29: второй «Стихийный адепт» с холодом принят")
ok(sorted(cal["chosen"]["elemental_type"]) == ["cold", "fire"] and cal["slots"]["elemental_type"]["n"] == 2, "R29: у каждого экземпляра — своя стихия")
print("ALL OK")
