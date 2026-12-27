"""Свои заклинания, этап 3: особые правила в окне «Действие» —
порог и запас хитов, «только на…», КД, кость, защита, иммунитет и снятие состояния, «Каждый ход», максимум хитов,
вампиризм, прах, запрет лечения, групповой спасбросок; второй вид урона; «на основе» справочного — с его правилами;
игрок предлагает своё заклинание, Мастер возвращает, отклоняет или принимает."""
import os
import json
from common import *  # noqa: F401,F403
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2; Торин — воин pl, Элара — волшебница pl2)
from turntables import dnd_data as D
from turntables import own_spell_rules as R
from turntables import tracker as T

gm, cid = seed.gm, seed.cid
pl, pl2 = client("pl"), client("pl2")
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
BASE = {"level": "2", "school": "Воплощение", "time": "1 действие", "range": "60 фт.", "duration": "Мгновенная", "v": "1", "s": "1",
        "desc": "Своё заклинание для проверки правил.", "access": "classes", "classes": ["wizard"], "status": "ready"}


def text(r):
    return r.get_data(as_text=True)


def make(name, rules, c=gm, url="/spells/my/new", **extra):
    """Своё заклинание с правилами: rules — [{k, поле: значение}] → поля rules-<n>-<поле>."""
    form = dict(BASE, name=name, csrf_token=c.t, **extra)
    for i, r in enumerate(rules):
        for key, v in r.items():
            form[f"rules-{i}-{key}"] = v
    r = c.post(url, data=form)
    ok(r.status_code == 302, f"«{name}» сохранено ({r.status_code}: {text(r)[:300] if r.status_code != 302 else ''})")
    return next(s["id"] for s in D.SPELLS_BY_ID.values() if s.get("own") and s["name"] == name)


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


def en_reset(*ids):
    for i in ids:
        x("UPDATE combatants SET hp=hp_max, state='{}', defeated='' WHERE id=?", (i,))


def cast(spell, targets, effect="none", amount="", actor=EK, **extra):
    d = {"csrf_token": gm.t, "actor": actor, "type": "spell", "src_sel": f"src-spell={spell}" if spell else "", "desc": spell or "удар",
         "econ": "action", "effect": effect, "amount": str(amount), "target": targets if isinstance(targets, list) else [targets]}
    d.update(extra)
    r = gm.post(f"/campaign/{cid}/action", data=d)
    ok(r.status_code == 302, f"{spell}: действие записано ({r.status_code})")
    return r


def hit(targets, effect, amount, **extra):
    """Простое действие без заклинания: урон или лечение."""
    d = {"csrf_token": gm.t, "actor": TK, "type": "other", "desc": "проверка", "econ": "free", "effect": effect, "amount": str(amount),
         "target": targets if isinstance(targets, list) else [targets]}
    d.update(extra)
    gm.post(f"/campaign/{cid}/action", data=d)


def log(n=12):
    return " | ".join(r["text"] for r in q("SELECT text FROM log_entries WHERE campaign_id=? ORDER BY id DESC LIMIT ?", (cid, n)))


def turn_start(key_kind, ref):
    with A.app.test_request_context():
        row = A.get_db().execute("SELECT * FROM combatants WHERE combat_id=? AND kind=? AND " + ("id" if key_kind == "enemy" else "ref_id") + "=?",
                                 (cbid, key_kind, ref)).fetchone()
        chars = {c["id"]: c for c in A.load_characters("c.campaign_id = ?", (cid,), everyone=True)}
        pc, gmn = [], []
        A.fire_turn_event(row, "start", A.combat_order(cbid), chars, {}, A.Snapshot(), pc, gmn)
        A.get_db().commit()
        return pc + gmn


def gsave_apply():
    gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
    gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})


MAX = ctx().hp_max

# ---------------------------------------------------------------- окно создания: раздел правил и разбор формы
page = text(gm.get("/spells/my/new"))
ok("Особые правила" in page and 'id="os-rule-add"' in page and 'id="os-rule-tpl-threshold"' in page and "Только на" in page,
   "в окне — «Особые правила», «Добавить правило» и шаблоны строк")
with A.app.test_request_context():
    from werkzeug.datastructures import MultiDict
    got = R.clean_rules(MultiDict({"rules-3-k": "threshold", "rules-3-n": "60", "rules-3-then": "kill", "rules-3-only": "undead",
                                   "rules-1-k": "ac", "rules-1-n": "0", "rules-5-k": "defense", "rules-5-dt": "нет",
                                   "rules-7-k": "взлом", "rules-8-k": "die", "rules-8-die": "к20", "rules-8-sign": "-"}))
ok(got == [{"k": "threshold", "n": 60, "then": "kill", "only": "undead"}, {"k": "die", "die": "к4", "scope": "atk-save", "neg": True}],
   f"разбор правил: пустые и неверные отброшены, кость — из списка ({got})")

# ---------------------------------------------------------------- порог хитов и «только на…»
banish = make("Изгнание мёртвых", [{"k": "threshold", "n": "80", "then": "kill", "only": "undead"}], level="7")
h = A.spell_hints[banish]
ok(h["effect"] == "none" and "цель с 80 хитами или меньше умирает (только нежить)" in h["text"], f"подсказка окна «Действие»: {h['text']}")
act = text(gm.get(f"/campaign/{cid}/action?actor={EK}"))
ok(banish in act and json.dumps("80 хитами или меньше")[1:-1] in act, "подсказку получает окно «Действие» (JSON с \\u-кодами)")
ok("Сайт сделает сам:" in text(gm.get(f"/spell/{banish}")) and "Сайт сделает сам:" in text(pl.get(f"/spell/{banish}")),
   "на странице заклинания — что сайт сделает сам")
cast(banish, [f"en:{zom}", f"en:{g1}"])
ok(en(zom)[0] == 0 and en(g1)[0] == en(g1)[2], f"зомби погиб, гоблин не нежить — не тронут ({en(zom)[0]}, {en(g1)[0]})")
en_reset(zom, g1)

stun = make("Оглушающее слово", [{"k": "threshold", "n": "500", "then": "stunned"}], level="8")
fresh()
cast(stun, TK)
ok(any(c["key"] == "stunned" for c in pst()["conditions"]) and hp() == MAX, "порог с состоянием: герой ошеломлён, хиты целы")
low = make("Слабое слово", [{"k": "threshold", "n": "1", "then": "kill"}], dmg="2к6", dt="psychic")
fresh()
cast(low, TK, "damage", 6, dtype="психический")
ok(hp() == MAX - 6 and status() == "alive" and "порог «Слабое слово» не сработал" in log(), "выше порога — обычный урон, пояснение в журнале")

# ---------------------------------------------------------------- запас хитов
mist = make("Сонный туман", [{"k": "pool", "cond": "unconscious"}], level="1", duration="1 минута")
ok("запас хитов" in A.spell_hints[mist]["text"] and A.spell_hints[mist]["effect"] == "none", "запас хитов: подсказка и «Без хитов»")
gob = en(g1)[2]
cast(mist, [f"en:{g1}", f"en:{g2}", f"en:{g3}"], amount=gob * 2)
asleep = [i for i in (g1, g2, g3) if any(c["key"] == "unconscious" for c in en(i)[1]["conditions"])]
ok(len(asleep) == 2 and "запаса не хватило" in log(), f"запас {gob * 2}: усыплены двое из трёх гоблинов ({len(asleep)})")
r = [c for c in en(asleep[0])[1]["conditions"] if c["key"] == "unconscious"][0]
ok(r.get("rounds") == 10, f"срок состояния — минута заклинания ({r.get('rounds')} р.)")
en_reset(g1, g2, g3)

# ---------------------------------------------------------------- КД, кость, защита, иммунитет, «Каждый ход», максимум хитов
ward = make("Доспех рассвета", [{"k": "ac", "n": "2"}, {"k": "die", "die": "к4", "scope": "atk-save", "sign": "+"},
                                {"k": "defense", "dt": "fire", "mode": "res"}, {"k": "condimm", "cond": "frightened"},
                                {"k": "turn", "mode": "temp", "n": "4"}, {"k": "maxhp", "n": "5", "up": "5"}],
            concentration="1", duration="Концентрация, вплоть до 1 минуты", level="1")
fresh(conditions=[{"key": "frightened"}])
cast(ward, TK, slot="2", conc="1", conc_spell="Доспех рассвета")
st = pst()
ac = [e for e in st.get("ac_effects") or [] if e["key"] == "custom"]
die = [m for m in st["marks"] if m["k"] == "die"]
res = T.spell_mark(st, f"{ward}:res")
ok(ac and ac[0]["value"] == 2 and ac[0]["rounds"] == 10, f"КД +2 на минуту ({ac})")
ok(die and die[0]["die"] == "к4" and not die[0].get("neg") and die[0]["conc"]["spell"] == "Доспех рассвета", "кость +к4 — пока концентрация")
ok(res and res["dt"] == "fire" and not res.get("imm"), "сопротивление огню — метка заклинания")
ok(T.immune_by_spell(st, "frightened") == "Доспех рассвета" and not any(c["key"] == "frightened" for c in st["conditions"]),
   "иммунитет к испугу, испуг снят")
ok(st["temp"] == 4, f"«Каждый ход»: 4 временных хита сразу ({st['temp']})")
ok(mx() == MAX + 10 and hp() == MAX + 10, f"максимум хитов +5 и ещё +5 за ячейку 2 круга ({mx()}/{MAX})")
with A.app.test_request_context():
    ok("Доспех рассвета" in A.character_ac(A.get_character(torin))["how"], "КД героя считает бонус правила")
before = hp() + pst()["temp"]
hit(TK, "damage", 10, dtype="огонь")
ok(before - (hp() + pst()["temp"]) == 5, f"урон огнём 10 — половина по сопротивлению ({before} → {hp() + pst()['temp']})")
st = pst()
st["temp"] = 0
put(st)
turn_start("pc", torin)
ok(pst()["temp"] == 4 and "4 временных хита" in log(), "в начале хода цели — снова 4 временных хита")
gm.post(f"/character/{elara}/track", data={"csrf_token": gm.t, "op": "conc_end"}, headers={"X-Requested-With": "fetch"})
st = pst()
st["temp"] = 0
put(st)
turn_start("pc", torin)
ok(pst()["temp"] == 0 and not T.spell_mark(pst(), f"{ward}:temp"), "концентрация кончилась — метки сняты, хитов больше нет")

fresh()
fresh(elara)
cast(ward, TK, slot="2", conc="1", conc_spell="Доспех рассвета", **{f"half_{TK}": "1"})
ok(mx() == MAX + 10, "полезное правило действует и на спасшуюся цель")
weak = make("Иссушение", [{"k": "maxhp", "n": "-6"}, {"k": "ac", "n": "-1"}], duration="1 час", save="con")
fresh()
cast(weak, TK, **{f"half_{TK}": "1"})
ok(mx() == MAX and not pst().get("ac_effects"), "вредное правило: спасся — не действует")
cast(weak, TK)
ok(mx() == MAX - 6 and pst()["ac_effects"][0]["value"] == -1, f"не спасся — максимум −6 и КД −1 ({mx()})")
m = T.spell_mark(pst(), f"{weak}:maxhp")
wt = q("SELECT world_time FROM campaigns WHERE id=?", (cid,))[0]["world_time"]
ok((m.get("mins") == 60 and m.get("ends") == wt + 60) if wt is not None else m.get("rounds") == 600,
   f"срок «1 час»: по часам мира, без календаря — 600 раундов ({m})")

# ---------------------------------------------------------------- вампиризм, запрет лечения, прах
dark = make("Пожирающая тьма", [{"k": "drain", "part": "half"}, {"k": "noheal"}, {"k": "dust"}], dmg="2к6", dt="necrotic", atk="melee")
fresh(elara, hp=3)
cast(dark, f"en:{g1}", "damage", 6, dtype="некротический")
ok(hp(elara) == 6, f"вампиризм: Элара лечится на половину урона (3 → {hp(elara)})")
gh = en(g1)[0]
ok(T.spell_mark(en(g1)[1], f"{dark}:noheal"), "у гоблина — «не может восстанавливать хиты»")
hit(f"en:{g1}", "heal", 3)
ok(en(g1)[0] == gh and "хиты не восстанавливаются" in log(), "лечение гоблина не проходит")
en_reset(g1)
fresh()
cast(dark, TK, "damage", 999, dtype="некротический")
ok(status() == "dead" and pst().get("dust"), "прах при 0 хитов")
fresh()
fresh(elara)

regen = make("Живая роса", [{"k": "turn", "mode": "heal", "n": "2"}, {"k": "condcure", "cond": "poisoned"}], duration="1 час")
fresh(hp=MAX - 5, conditions=[{"key": "poisoned"}])
cast(regen, TK)
ok(not any(c["key"] == "poisoned" for c in pst()["conditions"]), "снять состояние: отравление снято")
turn_start("pc", torin)
ok(hp() == MAX - 3, f"«Каждый ход» +2 хита в начале хода ({hp()}/{MAX})")

# ---------------------------------------------------------------- групповой спасбросок
curse = make("Тяжёлые руки", [{"k": "die", "die": "к6", "scope": "atk", "sign": "-"}, {"k": "threshold", "n": "1000", "then": "prone", "only": "humanoid"}],
             concentration="1", duration="Концентрация, вплоть до 1 минуты", save="wis")
cast(curse, f"en:{g1}", conc="1", conc_spell="Тяжёлые руки", gs_on="1", gs_ab="wis", gs_dc="30")
gsave_apply()
st = en(g1)[1]
ok(any(m["k"] == "die" and m.get("neg") and m["die"] == "к6" for m in st["marks"]) and any(c["key"] == "prone" for c in st["conditions"]),
   "групповой спасбросок: провал — −к6 к атакам и порог с состоянием")
en_reset(g1)
wave = make("Волна голода", [{"k": "drain", "part": "half"}], dmg="2к6", dt="necrotic", save="con")
fresh(elara, hp=3)
cast(wave, [f"en:{g1}", f"en:{g2}"], "damage", 8, dtype="некротический", gs_on="1", gs_ab="con", gs_dc="30")
gsave_apply()
ok(hp(elara) == 11, f"групповой спасбросок: вампиризм лечит заклинателя сам — половина 8 + 8 урона (3 → {hp(elara)})")
ok(log().count("вампиризм, восстанавливает 8 хитов") == 1 and "впишите" not in log(), "лечение одним разом, без «впишите сами»")
gm.post(f"/campaign/{cid}/undo", data={"csrf_token": gm.t})
ok(hp(elara) == 3 and en(g1)[0] == en(g1)[2], f"отмена возвращает и хиты заклинателя ({hp(elara)})")
en_reset(g1, g2)
fresh(elara)

# ---------------------------------------------------------------- второй вид урона
flame = make("Пламя неба", [], dmg="4к6", dt="fire", dmg2="4к6", dt2="radiant", level="5", save="dex", half="1")
ok(D.SPELLS_BY_ID[flame]["part2"] == {"dmg": "4к6", "dt": "radiant"}, "второй вид урона сохранён")
h = A.spell_hints[flame]
ok(h["effect"] == "damage" and h["part"] == {"dt": "излучение", "dice": "4к6"} and "вторая строка урона" in h["text"],
   "окно «Действие» добавит вторую строку урона")
ok("4к6 огнём + 4к6 излучением" in text(gm.get("/spells/my")), "в списке — оба вида урона")
act = text(gm.get(f"/campaign/{cid}/action?actor={EK}"))
ok("DamageParts.add(a.part.dt, a.part.dice, 'own-part')" in open(os.path.join(os.path.dirname(A.__file__), "static", "action-form.js"), encoding="utf-8").read() and "action-form.js" in act, "окно «Действие» добавляет строку второго урона")
r = gm.post("/spells/my/new", data=dict(BASE, name="Кривой огонь", csrf_token=gm.t, dmg="4к6", dt="fire", dmg2="четыре", dt2="radiant"))
ok(r.status_code == 400 and "Второй вид урона" in text(r), "второй урон без костей — ошибка")

# ---------------------------------------------------------------- «на основе» справочного — с его правилами
page = text(gm.get("/spells/my/new?from=power-word-kill"))
ok('name="rules-0-k" value="threshold"' in page and 'name="rules-0-n" min="1" max="5000" value="100"' in page,
   "«Слово силы: смерть» на основе — порог 100 уже стоит")
page = text(gm.get("/spells/my/new?from=fireball"))
ok('name="rules-0-k"' not in page, "у «Огненного шара» особых правил нет")
ok('name="dmg2" value=""' in page, "и второго вида урона нет")
page = text(gm.get("/spells/my/new?from=flame-strike"))
ok('name="dmg2" value="4к6"' in page and '<option value="fire" selected' in page.split('name="dt2"')[1].split("</select>")[0],
   "«Небесный огонь» на основе — второй вид урона (огонь 4к6) уже стоит")

# ---------------------------------------------------------------- правка: правила убрали — подсказки нет
make("Изгнание мёртвых", [], url=f"/spells/my/{banish.split('-')[1]}/edit", level="7")
ok(banish not in A.spell_hints and not D.SPELLS_BY_ID[banish]["rules"], "правила убраны — сайт больше ничего не делает сам")
ok(A.spell_hints.get("power-word-kill"), "подсказки справочных заклинаний на месте")

# ---------------------------------------------------------------- игрок предлагает своё заклинание
ok("Предложить заклинание" in text(pl.get("/ref/spells")) and "Предложить на основе" in text(pl.get("/spell/fireball")),
   "игроку — «Предложить заклинание» в справочнике и на странице заклинания")
ok(pl.get("/spells/offer").status_code == 200 and "Вы пока ничего не предлагали" in text(pl.get("/spells/offer")), "пустой список предложений")
page = text(pl.get("/spells/offer/new"))
ok("Отправить Мастеру" in page and 'name="for"' in page and 'name="status"' not in page and "Торин" in page and "Элара" not in page,
   "окно игрока: «Для героя» — только свои, без «Готово?»")
form = dict(BASE, name="Искра Торина", csrf_token=pl.t, dmg="1к8", dt="lightning", level="0", access="gift", classes=[], status="ready")
form["for"] = str(elara)
r = pl.post("/spells/offer/new", data=form)
ok(r.status_code == 302, "предложение отправлено")
row = q("SELECT * FROM own_spells WHERE data LIKE '%Искра Торина%'")[0]
d, oid = json.loads(row["data"]), row["id"]
sid = f"own-{oid}"
ok(row["status"] == "draft" and d["offer"] == "pending" and d["by"] == seed.uid["pl"] and d["for"] == 0,
   "черновик ждёт Мастера; чужой герой не принят")
ok(q("SELECT 1 FROM toasts WHERE text LIKE '%предлагает заклинание «Искра Торина»%'"), "Мастеру — уведомление")
ok(D.SPELLS_BY_ID[sid] not in D.SPELLS and pl.get(f"/spell/{sid}").status_code == 404, "пока не принято, в общем списке его нет")
ok(pl2.get(f"/spells/offer/{oid}").status_code == 404, "чужое предложение другому игроку не открыть")
ok("ждёт решения Мастера" in text(pl.get("/spells/offer")), "у игрока — «ждёт решения Мастера»")
lst = text(gm.get("/spells/my"))
ok("Предложения игроков" in lst and "Искра Торина" in lst and "от pl" in lst, "у Мастера — раздел «Предложения игроков»")
page = text(gm.get(f"/spells/my/{oid}/edit"))
ok("Предложил <b>pl</b>" in page and "Вернуть на доработку" in page and ">Принять<" in page, "Мастер видит, кто предложил, и решения")
gm.post(f"/spells/my/{oid}/offer", data={"csrf_token": gm.t, "act": "return", "note": "Добавьте героя"})
ok(json.loads(q("SELECT data FROM own_spells WHERE id=?", (oid,))[0]["data"])["offer"] == "returned"
   and q("SELECT 1 FROM toasts WHERE text LIKE '%вернул на доработку%Добавьте героя%'"), "вернул на доработку — игроку уведомление с замечанием")
ok("Добавьте героя" in text(pl.get(f"/spells/offer/{oid}")), "игрок видит замечание")
form.update({"for": str(torin), "csrf_token": pl.t})
ok(pl.post(f"/spells/offer/{oid}", data=form).status_code == 302, "поправил и отправил снова")
d = json.loads(q("SELECT data FROM own_spells WHERE id=?", (oid,))[0]["data"])
ok(d["offer"] == "pending" and d["for"] == torin, "снова ждёт решения, герой — Торин")
gform = dict(BASE, name="Искра Торина", csrf_token=gm.t, dmg="1к6", dt="lightning", level="0", access="gift", classes=[], status="ready")
ok(gm.post(f"/spells/my/{oid}/edit", data=gform).status_code == 302, "Мастер поправил урон и принял")
row = q("SELECT * FROM own_spells WHERE id=?", (oid,))[0]
d = json.loads(row["data"])
gifts = json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"]).get("gift_spells") or []
ok(row["status"] == "ready" and d["offer"] == "accepted" and d["by"] == seed.uid["pl"] and sid in gifts, "принято: готово и сразу у Торина")
ok(q("SELECT 1 FROM toasts WHERE text LIKE '%принял ваше заклинание «Искра Торина» и выдал его герою Торин%'"), "игроку — уведомление о принятии")
ok(pl.get(f"/spells/offer/{oid}").status_code == 302, "принятое игрок открывает уже как заклинание")
js = pl.get("/static/spells.json")
mine = [s for s in json.loads(text(js))["spells"] if s["name"] == "Искра Торина"]
ok(mine and not any(k in mine[0] for k in ("by", "by_name", "offer", "offer_note", "for")), "в spells.json нет полей предложения")
js.close()

r = pl.post("/spells/offer/new", data=dict(form, name="Слишком сильное", dmg="20к12"))
oid2 = q("SELECT id FROM own_spells WHERE data LIKE '%Слишком сильное%'")[0]["id"]
gm.post(f"/spells/my/{oid2}/offer", data={"csrf_token": gm.t, "act": "reject", "note": "Перебор"})
ok("отклонено" in text(pl.get("/spells/offer")) and "Перебор" in text(pl.get("/spells/offer")), "отклонено — у игрока с причиной")
ok(pl.post(f"/spells/offer/{oid2}", data=dict(form, name="Слишком сильное")).status_code == 403, "отклонённое не правится")
gm.get("/spells/my")         # первый показ забирает сообщение «отклонено»
ok("Слишком сильное" not in text(gm.get("/spells/my")), "отклонённое не мешает списку Мастера")
ok(gm.post(f"/spells/my/{oid2}/offer", data={"csrf_token": gm.t, "act": "return"}).status_code == 400, "решённое второй раз не решается")
print("ALL OK")
