"""Заклинания, которые сайт применяет сам (turntables/spell_effects.py): смерть и 0 хитов, максимум хитов, снятие
состояний, запас и порог хитов, эффекты каждого хода, лечение за счёт урона, сопротивления, «Порча» и прочее."""
import os
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, Торин — воин-дварф, Элара — волшебница-эльф)
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
TK, EK = f"pc:{torin}", f"pc:{elara}"
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"},
                                                                {"enemy_pick": "Зомби", "enemy_count": "1", "hp_mode": "std"}])})
E = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
g1, g2, g3, zom = E["Гоблин 1"], E["Гоблин 2"], E["Гоблин 3"], E["Зомби"]
cbid = q("SELECT id FROM combats WHERE campaign_id=?", (cid,))[0]["id"]


def pst(chid=torin):
    return T.normalize(json.loads((q("SELECT data FROM character_state WHERE character_id=?", (chid,)) or [{"data": "{}"}])[0]["data"]))


def put(st, chid=torin):
    x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, '') ON CONFLICT(character_id) DO UPDATE SET data=excluded.data",
      (chid, json.dumps(st, ensure_ascii=False)))


def fresh(chid=torin, **kw):
    st = T.normalize({})
    st.update(kw)
    put(st, chid)
    x("UPDATE characters SET status='alive' WHERE id=?", (chid,))


def ctx(chid=torin):
    with A.app.test_request_context():
        return A.char_ctx(A.get_character(chid))


def hp(chid=torin):
    return T.current_hp(pst(chid), ctx(chid))


def mx(chid=torin):
    return T.max_hp(pst(chid), ctx(chid))


def status(chid=torin):
    return q("SELECT status FROM characters WHERE id=?", (chid,))[0]["status"]


def en(i):
    r = q("SELECT * FROM combatants WHERE id=?", (i,))[0]
    return r["hp"], T.normalize(json.loads(r["state"] or "{}")), r["hp_max"]


def en_reset(i):
    x("UPDATE combatants SET hp=hp_max, state='{}', defeated='' WHERE id=?", (i,))


def cast(spell, targets, effect="none", amount="", actor=EK, **extra):
    d = {"csrf_token": gm.t, "actor": actor, "type": "spell", "src_sel": f"src-spell={spell}" if spell else "", "desc": spell or "удар",
         "econ": "action", "effect": effect, "amount": str(amount), "target": targets if isinstance(targets, list) else [targets]}
    d.update(extra)
    r = gm.post(f"/campaign/{cid}/action", data=d)
    ok(r.status_code == 302, f"{spell}: действие записано ({r.status_code})")
    return r


def log(n=12):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


def track(chid=torin, **d):
    gm.post(f"/character/{chid}/track", data=dict(csrf_token=gm.t, **d), headers={"X-Requested-With": "fetch"})


def turn_start(key_kind, ref):
    """Начало хода участника (как при «Следующий ход»)."""
    with A.app.test_request_context():
        row = A.get_db().execute("SELECT * FROM combatants WHERE combat_id=? AND kind=? AND " + ("id" if key_kind == "enemy" else "ref_id") + "=?",
                                 (cbid, key_kind, ref)).fetchone()
        chars = {c["id"]: c for c in A.load_characters("c.campaign_id = ?", (cid,), everyone=True)}
        pc, gmn = [], []
        A.fire_turn_event(row, "start", A.combat_order(cbid), chars, {}, A.Snapshot(), pc, gmn)
        A.get_db().commit()
        return pc + gmn


MAX = ctx().hp_max

# ---------------------------------------------------------------- 1. смерть и 0 хитов
fresh(hp=0, conditions=[{"key": "unconscious"}])
cast("spare-the-dying", TK)
ok(pst()["death"] == {"s": 3, "f": 0}, "«Уход за умирающим»: три успеха — стабилизирован")
fresh()
cast("spare-the-dying", TK)
ok("у цели есть хиты" in log(), "«Уход за умирающим» на живого с хитами — объяснение")
cast("spare-the-dying", f"en:{zom}")
ok("нежить" in log(), "«Уход за умирающим» не действует на нежить")

fresh()
cast("death-ward", TK)
ok(T.spell_mark(pst(), "death-ward"), "«Защита от смерти»: метка на цели")
track(op="damage", n="999")
ok(hp() == 1 and status() == "alive" and not T.spell_mark(pst(), "death-ward"), f"удар на 999: остался 1 хит, заклинание кончилось — {hp()}")
track(op="damage", n="5")
ok(hp() == 0 and pst()["death"]["f"] == 0, "второй удар — уже обычные 0 хитов")

fresh()
cast("disintegrate", TK, "damage", 999, dtype="силовое поле")
ok(status() == "dead" and pst().get("dust"), "«Распад» до 0 хитов: погиб и обращён в прах")
html = gm.get(f"/campaign/{cid}/party").get_data(as_text=True)
ok("(обращён в прах)" in html, "на карточке — «Погиб (обращён в прах)»")
cast("revivify", TK)
ok(status() == "dead" and "остался прах" in log(), "«Возрождение» праху не помогает")
cast("true-resurrection", TK)
ok(status() == "alive" and hp() == MAX and not pst().get("dust"), "«Истинное воскрешение» поднимает и из праха")
fresh()
cast("death-ward", TK)
cast("disintegrate", TK, "damage", 999, dtype="силовое поле")
ok(status() == "alive" and hp() == 1, "«Защита от смерти» спасает и от «Распада»")

fresh()
cast("power-word-kill", TK)
ok(status() == "dead" and pst()["death"]["f"] == 3, f"«Слово силы: смерть»: герой с {MAX} хитами погибает")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(status() == "alive" and hp() == MAX, "«Отменить» возвращает героя")
cast("death-ward", TK)
cast("power-word-kill", TK)
ok(status() == "alive" and "мгновенная смерть не подействовала" in log(), "«Защита от смерти» отменяет «Слово силы: смерть»")
cast("power-word-kill", f"en:{g1}")
ok(en(g1)[0] == 0, "гоблин от «Слова силы: смерть» — 0 хитов")
en_reset(g1)

# «Нетленные останки»: минута «Возрождения» больше не идёт
fresh(hp=0, death={"s": 0, "f": 3})
x("UPDATE characters SET status='dead' WHERE id=?", (torin,))
x("UPDATE combats SET round=3 WHERE id=?", (cbid,))
x("UPDATE combatants SET extra=? WHERE combat_id=? AND kind='pc' AND ref_id=?", (json.dumps({"died_round": 1}), cbid, torin))
cast("gentle-repose", TK)
ok(pst().get("repose") and json.loads(q("SELECT extra FROM combatants WHERE combat_id=? AND kind='pc' AND ref_id=?", (cbid, torin))[0]["extra"])["repose_round"] == 3,
   "«Нетленные останки»: счёт остановлен на 3-м раунде")
x("UPDATE combats SET round=40 WHERE id=?", (cbid,))
cast("revivify", TK)
ok(status() == "alive" and hp() == 1, "«Возрождение» через 40 раундов, но под «Нетленными останками» — встаёт")
x("UPDATE combats SET round=1 WHERE id=?", (cbid,))
x("UPDATE combatants SET extra='{}' WHERE combat_id=? AND kind='pc'", (cbid,))

fresh(hp=0, death={"s": 0, "f": 3})
x("UPDATE characters SET status='dead' WHERE id=?", (torin,))
cast("reincarnate", TK)
ok(status() == "alive" and hp() == MAX and "к100" in log(), "«Реинкарнация»: полные хиты и напоминание о расе")

# ---------------------------------------------------------------- 2. максимум хитов
fresh()
cast("aid", TK, slot="")
ok(mx() == MAX + 5 and hp() == MAX + 5, f"«Подмога» 2-го круга: +5 к максимуму и хитам — {hp()}/{mx()}")
x("UPDATE characters SET data=json_set(data, '$.level', 5) WHERE id=?", (elara,))
st = pst(); st["hp"] = 10; put(st)
cast("aid", TK)          # без ячейки — 2-й круг, не сильнее прежней
ok(mx() == MAX + 5 and hp() == 10, "повтор той же «Подмоги» не складывается")
with A.app.test_request_context():
    gm_tv = A.tracker_view(A.get_character(torin))
ok(gm_tv["hp_max"] == MAX + 5, "карточка героя показывает максимум с «Подмогой»")
track(op="long_rest")
ok(mx() == MAX and not T.spell_mark(pst(), "aid"), "долгий отдых (8 часов) заканчивает «Подмогу»")
fresh()
if q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"] is None:
    x("UPDATE campaigns SET world_time=0 WHERE id=?", (cid,))
cast("death-ward", TK)
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "300"})
ok(T.spell_mark(pst(), "death-ward"), "через 5 часов «Защита от смерти» ещё действует")
gm.post(f"/campaign/{cid}/time", data={"csrf_token": gm.t, "action": "add", "minutes": "200"})
ok(not T.spell_mark(pst(), "death-ward") and "закончилось «Защита от смерти»" in log(), "через 8 часов по часам мира — закончилась")
fresh()
cast("aid", TK)
track(op="short_rest")
ok(mx() == MAX + 5, "короткий отдых «Подмогу» не снимает")

cast("aid", f"en:{g2}")
h, st, hm = en(g2)
ok(h == hm + 5, f"«Подмога» на гоблине: {h} хитов при максимуме {hm}")
cast("", f"en:{g2}", "damage", 2, actor=TK, type="other", dtype="дробящий")
ok(en(g2)[0] == hm + 3, f"урон по гоблину с «Подмогой» не возвращает «полные хиты» — {en(g2)[0]}")
en_reset(g2)

fresh(conditions=[{"key": "poisoned"}])
cast("heroes-feast", TK, "heal", 10)
ok(mx() == MAX + 10 and hp() == MAX + 10 and not any(c["key"] == "poisoned" for c in pst()["conditions"]),
   "«Пир героев»: +10 к максимуму и хитам, отравление снято")
cast("", TK, "none", actor=f"en:{g1}", type="other", cond="frightened")
ok(not any(c["key"] == "frightened" for c in pst()["conditions"]) and "иммунитет" in log(), "после «Пира героев» испугать нельзя")
cast("", TK, "damage", 8, actor=f"en:{g1}", type="other", dtype="яд")
ok(hp() == MAX + 10, "иммунитет к яду от «Пира героев»")
track(op="long_rest")
ok(mx() == MAX + 10, "«Пир героев» (24 часа) переживает долгий отдых")

fresh()
cast("harm", TK, "damage", 999, dtype="некротический")
ok(hp() == 1 and mx() == 1 and status() == "alive", f"«Поражение»: хиты не ниже 1, максимум уменьшен — {hp()}/{mx()}")
cast("lesser-restoration", TK, restore="disease")
ok(mx() == MAX, "«Малое восстановление» снимает болезнь — максимум вернулся")
fresh()
cast("harm", TK, "damage", 6, dtype="некротический", **{f"half_{TK}": "1"})
ok(hp() == MAX - 3 and mx() == MAX, "спасся от «Поражения» — половина урона, максимум прежний")

# ---------------------------------------------------------------- 3. снятие состояний
fresh(conditions=[{"key": "poisoned"}, {"key": "blinded"}])
cast("lesser-restoration", TK, restore="blinded")
conds = {c["key"] for c in pst()["conditions"]}
ok(conds == {"poisoned"}, f"«Малое восстановление»: снята выбранная слепота, отравление осталось — {conds}")
cast("lesser-restoration", TK)
ok(not pst()["conditions"], "без выбора — снимает то, что есть")
fresh(exhaustion=2, conditions=[{"key": "petrified"}])
cast("greater-restoration", TK, restore="exhaustion")
ok(pst()["exhaustion"] == 1 and any(c["key"] == "petrified" for c in pst()["conditions"]), "«Высшее восстановление»: истощение −1")
cast("greater-restoration", TK, restore="petrified")
ok(not pst()["conditions"], "«Высшее восстановление»: окаменение снято")

fresh(hp=5, conditions=[{"key": "blinded"}, {"key": "deafened"}])
cast("heal", TK, "heal", 70)
ok(hp() == MAX and not pst()["conditions"], "«Полное исцеление»: полные хиты, слепота и глухота сняты")
fresh(hp=0, conditions=[{"key": "unconscious"}, {"key": "stunned"}, {"key": "prone"}])
cast("power-word-heal", TK, "heal")
ok(hp() == MAX and {c["key"] for c in pst()["conditions"]} == {"prone"} and "реакцией встать" in log(),
   "«Слово силы: исцеление»: все хиты, ошеломление снято, встать — реакцией")

fresh()
cast("bestow-curse", TK, conc="1", conc_spell="Проклятие")
ok(T.spell_mark(pst(), "bestow-curse"), "«Проклятие» — метка на цели")
cast("remove-curse", TK)
ok(not T.spell_mark(pst(), "bestow-curse") and "проклятие снято" in log(), "«Снятие проклятия» снимает её")

fresh(conditions=[{"key": "frightened", "rounds": 3}, {"key": "charmed"}])
cast("calm-emotions", TK, conc="1", conc_spell="Умиротворение")
st = pst()
ok(not st["conditions"] and T.spell_mark(st, "calm-emotions"), "«Умиротворение» подавило испуг и очарование")
notes = []
c_ = ctx()
for _ in range(10):
    T.tick_round(st, c_, notes)
ok({c["key"] for c in st["conditions"]} == {"charmed"}, "заклинание кончилось: очарование без срока вернулось, испуг на 3 раунда — нет")

# ---------------------------------------------------------------- 4. по запасу и порогу хитов
fresh()
x("UPDATE characters SET status='alive' WHERE id=?", (elara,))
cast("sleep", [f"en:{g1}", f"en:{g2}", f"en:{g3}", f"en:{zom}"], amount=15, actor=TK)
asleep = [i for i in (g1, g2, g3, zom) if any(c["key"] == "unconscious" for c in en(i)[1]["conditions"])]
ok(len(asleep) == 2 and zom not in asleep, f"«Усыпление» с запасом 15: уснули два гоблина по 7 хитов, зомби — нет ({asleep})")
ok("нежить" in log(20) and "запаса не хватило" in log(20), "в журнале — почему не уснули остальные")
cast("", f"en:{asleep[0]}", "damage", 1, actor=TK, type="other", dtype="дробящий")
ok(not any(c["key"] == "unconscious" for c in en(asleep[0])[1]["conditions"]), "урон будит спящего")
cast("sleep", EK, amount=40, actor=TK)
ok(not any(c["key"] == "unconscious" for c in pst(elara)["conditions"]) and "Наследие фей" in log(), "эльфа не усыпить")
for i in (g1, g2, g3):
    en_reset(i)

cast("color-spray", [f"en:{g1}", f"en:{g2}"], amount=10, actor=TK)
blind = [i for i in (g1, g2) if any(c["key"] == "blinded" for c in en(i)[1]["conditions"])]
ok(len(blind) == 1, "«Сверкающие брызги» с запасом 10 — ослеплён один гоблин")
en_reset(g1); en_reset(g2)

cast("power-word-stun", f"en:{g1}")
c1 = next(c for c in en(g1)[1]["conditions"] if c["key"] == "stunned")
ok(c1["save"]["ab"] == "con" and c1["save"]["when"] == "end", "«Слово силы: ошеломление»: ошеломлён, спасбросок ТЕЛ в конце хода")
en_reset(g1)
fresh()
cast("divine-word", [f"en:{g1}", TK])
ok(en(g1)[0] == 0, "«Божественное слово»: гоблин с 7 хитами умирает")
keys = {c["key"] for c in pst()["conditions"]}
ok((keys == {"deafened", "blinded", "stunned"}) if MAX <= 30 else bool(keys), f"герой с {MAX} хитами: {keys}")
en_reset(g1)

# ---------------------------------------------------------------- 5. каждый ход
fresh()
fresh(elara)
cast("heroism", TK, conc="1", conc_spell="Героизм")
ok(T.spell_mark(pst(), "heroism")["add"] == 3, "«Героизм»: модификатор Интеллекта Элары (+3)")
turn_start("pc", torin)
ok(pst()["temp"] == 3, "в начале хода — 3 временных хита")
cast("", TK, "none", actor=f"en:{g1}", type="other", cond="frightened")
ok(not any(c["key"] == "frightened" for c in pst()["conditions"]), "под «Героизмом» испугать нельзя")
track(elara, op="conc_end")
tn = turn_start("pc", torin)
ok(not T.spell_mark(pst(), "heroism") and any("закончилось «Героизм»" in n for n in tn), "концентрация кончилась — «Героизм» снят в начале хода")

fresh(hp=10)
cast("regenerate", TK, "heal", 20)
ok(hp() == 30 if MAX >= 30 else hp() == MAX, "«Регенерация»: лечение сразу")
st = pst(); st["hp"] = 10; put(st)
turn_start("pc", torin)
ok(hp() == 11, "в начале хода +1 хит")

fresh(elara, hp=5)
cast("vampiric-touch", f"en:{zom}", "damage", 10, dtype="некротический", conc="1", conc_spell="Прикосновение вампира")
ok(hp(elara) == 10, f"«Прикосновение вампира»: Элара восстановила половину урона — {hp(elara)}")
html = gm.get(f"/campaign/{cid}/action?actor={EK}").get_data(as_text=True)
ok("conc: " + json.dumps("прикосновение вампира") in html, "окно знает, что Элара уже концентрируется (повтор без ячейки)")
ok("Сайт сделает сам" in open(os.path.join(os.path.dirname(A.__file__), "static", "action-form.js"), encoding="utf-8").read() and '"power-word-kill"' in html, "в окне — подсказка «Сайт сделает сам»")
en_reset(zom)

fresh(hp=5)
fresh(elara)
cast("life-transference", TK, "heal", 5)
ok(hp() == 15 and hp(elara) == ctx(elara).hp_max - 5, f"«Передача жизни»: Торин +10, Элара −5 — {hp()}, {hp(elara)}")

fresh(hp=5)
fresh(elara)
for _ in range(3):
    cast("healing-spirit", TK, "heal", 1, conc="1", conc_spell="Исцеляющий дух")
m = T.spell_mark(pst(elara), "healing-spirit")
ok(m and m["uses"] == 1, f"«Исцеляющий дух»: из 4 лечений осталось одно — {m}")
cast("healing-spirit", TK, "heal", 1)
ok(not T.spell_mark(pst(elara), "healing-spirit") and "исчезает" in log(), "четвёртое лечение — дух исчезает")

# ---------------------------------------------------------------- 6. сопротивления
fresh()
fresh(elara)
cast("protection-from-energy", TK, pe_dt="fire", conc="1", conc_spell="Защита от энергии")
cast("", TK, "damage", 10, actor=f"en:{g1}", type="other", dtype="огонь")
ok(hp() == MAX - 5, "«Защита от энергии» (огонь): урон огнём вдвое меньше")
fresh()
cast("stoneskin", [TK, f"en:{zom}"], conc="1", conc_spell="Каменная кожа")
cast("", TK, "damage", 10, actor=f"en:{g1}", type="other", dtype="рубящий")
ok(hp() == MAX - 5, "«Каменная кожа»: немагический рубящий вдвое меньше")
zh = en(zom)[0]
cast("", f"en:{zom}", "damage", 10, actor=TK, type="other", dtype="дробящий")
ok(en(zom)[0] == zh - 5, "«Каменная кожа» работает и на враге")
en_reset(zom)
fresh(conditions=[{"key": "poisoned"}])
cast("protection-from-poison", TK)
cast("", TK, "damage", 10, actor=f"en:{g1}", type="other", dtype="яд")
ok(hp() == MAX - 5 and not pst()["conditions"], "«Защита от яда»: отравление снято, яд вдвое меньше")

# «Прыжок»: метка на минуту, блок «Тело» в листе утраивает прыжки (turntables/explore_plus.py)
fresh()
sheet = lambda: gm.get(f"/character/{torin}").get_data(as_text=True)
with A.app.test_request_context():
    st_ = next(a_["score"] for a_ in A.load_characters("c.id = ?", (torin,), everyone=True)[0]["calc"]["abilities"] if a_["id"] == "str")
ok(f"{st_} фт. с разбега" in sheet() and "×3" not in sheet().split('id="body"')[-1][:4000], "без «Прыжка» — обычные прыжки")
cast("jump", TK)
jm = [m for m in pst()["marks"] if m["k"] == "spell" and m.get("sp") == "jump"]
ok(jm and jm[0].get("rounds") == 10 and jm[0].get("mins") == 1, "«Прыжок»: метка заклинания на минуту (10 раундов)")
ok(f"{st_ * 3} фт. с разбега" in sheet() and "«Прыжок» (действует): ×3" in sheet(), "пока действует — прыжок в длину ×3, видно в «Откуда это число»")
fresh()
ok(f"{st_} фт. с разбега" in sheet() and f"{st_ * 3} фт. с разбега" not in sheet(), "заклинание кончилось — числа вернулись")

# ---------------------------------------------------------------- 7. «Порча»
fresh()
fresh(elara)
cast("bane", TK, conc="1", conc_spell="Порча")
die = [m for m in pst()["marks"] if m["k"] == "die"]
ok(die and die[0].get("neg") == 1, "«Порча»: кубик −к4 на герое")
ex = gm.get(f"/character/{torin}/roll-extras").get_json()
ok(ex["dice"] and ex["dice"][0]["neg"], "в окне броска кубик помечен как вычитаемый")
r = gm.post(f"/character/{torin}/roll-extras/use", data={"csrf_token": gm.t, "what": f"mark:{die[0]['id']}", "value": "3"}).get_json()
ok(r["ok"] and "отнимает к4" in r["text"] and "−3" in r["text"], f"бросок: {r.get('text')}")
cast("bane", f"en:{g1}", conc="1", conc_spell="Порча", gs_on="1", gs_ab="cha", gs_dc="13")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(any(m["k"] == "die" and m.get("neg") for m in en(g1)[1]["marks"]), "«Порча» со спасброском: провалившему гоблину — −к4")
en_reset(g1)

# «Распад» и «Поражение» через групповой спасбросок
fresh()
cast("disintegrate", TK, "damage", 999, dtype="силовое поле", gs_on="1", gs_ab="dex", gs_dc="15")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(status() == "dead" and pst().get("dust"), "«Распад» со спасброском: провал — прах")
fresh()
cast("harm", TK, "damage", 999, dtype="некротический", gs_on="1", gs_ab="con", gs_dc="15")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(hp() == 1 and mx() == 1 and status() == "alive", "«Поражение» со спасброском: не ниже 1, максимум уменьшен")

# ---------------------------------------------------------------- 8. прочее
fresh(hp=5)
fresh(elara)
cast("chill-touch", TK, "damage", 2, dtype="некротический")
track(op="heal", n="10")
ok(hp() == 3 and "не восстанавливаются" in log(), "«Леденящее прикосновение»: лечение не действует")
turn_start("pc", elara)
track(op="heal", n="10")
ok(hp() == 13, "с начала хода Элары лечение снова работает")

fresh(hp=1)
fresh(elara)
cast("beacon-of-hope", TK, conc="1", conc_spell="Маяк надежды")
cast("cure-wounds", TK, "heal", 3)
ok(hp() == 1 + 8 + 3, f"«Маяк надежды»: «Лечение ран» — максимум 1к8 + 3 = 11 — хиты {hp()}")

# враг колдует: в окне есть заклинания с автоматикой
html = gm.get(f"/campaign/{cid}/action?actor=en:{g1}").get_data(as_text=True)
ok('id="src-spell"' in html and "Слово силы: смерть" in html, "враг может выбрать «Слово силы: смерть» в окне «Действие»")
fresh()
cast("power-word-kill", TK, actor=f"en:{g1}")
ok(status() == "dead", "«Слово силы: смерть» от врага убивает героя")
fresh()

print("ALL OK")
