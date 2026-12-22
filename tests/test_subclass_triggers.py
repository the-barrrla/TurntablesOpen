"""триггеры событий подклассов (turntables/subclass_triggers.py, tracker.zero_guard).
Падение до 0: «Бессмертный страж» — 1 хит, «Ярость превыше смерти» — в сознании, «Сила могилы» — напоминание с Сл.
Ход: «Уцелевший» лечит в начале своего хода; «Святой нимб» и «Аура покорения» — в начале хода врага; «Сумеречное
святилище» — в конце хода союзника. Заклинания: «Построение заклинаний», «Мощный заговор», «Перегрузка», «Мрачная
жатва» (и после спасброска группы), «Высшее исцеление», «Благословенный целитель», «Голос авторитета», «Гравитационный
колодец». «Ликвидация» — ▲ по тем, кто ещё не ходил в первом раунде."""
import json

from common import *
import seed  # noqa: F401

from turntables import dnd_data as D
from turntables import tracker as T

AB = {"str": 14, "dex": 14, "con": 14, "int": 16, "wis": 16, "cha": 16}
calc = lambda cls, sub, lvl: D.compute({"race": "human", "level": lvl, "class": cls, "subclass": sub, "abilities_base": AB})

# ---------- трекер: хиты падают до 0 ----------
anc = calc("paladin", "ancients", 15)
presets = [("undying_sentinel", "Бессмертный страж", 1, "long")]
cx = T.Ctx("Ода", hp_max=100, calc=anc, presets=presets)
s = T.normalize({"hp": 5})
n_ = []
T.damage(s, cx, 10, n_)
ok(s["hp"] == 1 and s["resources"][0]["cur"] == 0 and "остаётся 1 хит" in " ".join(n_), f"Бессмертный страж: 1 хит вместо 0 — {n_}")
T.damage(s, cx, 10, n_)
ok(s["hp"] == 0 and any(c["key"] == "unconscious" for c in s["conditions"]), "второй раз до долгого отдыха — 0 хитов, без сознания")
s = T.normalize({"hp": 5})
T.damage(s, cx, 120, n_)
ok(s["death"]["f"] == 3, "урон с запасом на максимум хитов — мгновенная смерть, «Бессмертный страж» не спасает")

zea = T.Ctx("Гром", hp_max=100, calc=calc("barbarian", "zealot", 14))
s = T.normalize({"hp": 5, "toggles": {"rage": True}})
n_ = []
T.damage(s, zea, 10, n_)
ok(s["hp"] == 0 and not any(c["key"] == "unconscious" for c in s["conditions"]) and "Ярость превыше смерти" in " ".join(n_),
   "Ярость превыше смерти: 0 хитов в ярости — в сознании")
s = T.normalize({"hp": 5})
T.damage(s, zea, 10, [])
ok(any(c["key"] == "unconscious" for c in s["conditions"]), "без ярости — обычное падение")

sha = T.Ctx("Тень", hp_max=40, calc=calc("sorcerer", "shadow", 3), presets=[("strength_grave", "Сила могилы", 1, "long")])
s = T.normalize({"hp": 4})
n_ = []
T.damage(s, sha, 12, n_)
ok("Сила могилы" in " ".join(n_) and "Сл 17" in " ".join(n_) and s["hp"] == 0, f"Сила могилы: напоминание, Сл 5 + урон — {n_}")

# ---------- в бою ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий", "proficient": True}, ensure_ascii=False), A.now()))
SPELLS = ["fireball", "acid-splash", "magic-missile", "blight", "cure-wounds", "bless", "sacred-flame"]


def become(ch, cls, sub, lvl):
    d = json.loads(q("SELECT data FROM characters WHERE id=?", (ch,))[0]["data"])
    d.update({"class": cls, "subclass": sub, "level": lvl, "abilities_base": AB, "spell_ids": SPELLS, "prepared_ids": SPELLS})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), ch))
    if q("SELECT 1 FROM character_state WHERE character_id=?", (ch,)):
        s_ = json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"])
        s_.update(resources=[], marks=[], slots_used={}, hp=None, conditions=[], death={"s": 0, "f": 0})
        s_.pop("overchannel", None)
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), ch))
    x("UPDATE combatants SET econ='{}'")


st = lambda ch: json.loads((q("SELECT data FROM character_state WHERE character_id=?", (ch,)) or [{"data": "{}"}])[0]["data"])


def set_st(ch, **kw):
    s_ = st(ch)
    s_.update(kw)
    if q("SELECT 1 FROM character_state WHERE character_id=?", (ch,)):
        x("UPDATE character_state SET data=? WHERE character_id=?", (json.dumps(s_, ensure_ascii=False), ch))
    else:
        x("INSERT INTO character_state (character_id, data, updated_at) VALUES (?, ?, ?)", (ch, json.dumps(s_, ensure_ascii=False), A.now()))


res = lambda ch, key: next((r_ for r_ in st(ch).get("resources") or [] if r_.get("key") == key), None)
log = lambda n=8: " | ".join(r_["text"] for r_ in q(f"SELECT text FROM log_entries ORDER BY id DESC LIMIT {n}"))

become(torin, "rogue", "assassin", 3)
become(elara, "wizard", "evocation", 14)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "4", "hp_mode": "std"}])})
rows = q("SELECT id, kind, ref_id FROM combatants ORDER BY id")
ini = {r["id"]: (20 if r["ref_id"] == torin and r["kind"] == "pc" else 15 if r["kind"] == "pc" else 10 - i) for i, r in enumerate(rows)}
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{k}": str(v) for k, v in ini.items()}, csrf_token=gm.t))
gobs = [r["id"] for r in rows if r["kind"] == "enemy"]
G1, G2, G3, G4 = (f"en:{g}" for g in gobs)          # G4 доживёт до начала своего хода

# Ликвидация: первый раунд, гоблин ещё не ходил — ▲
info = pl.get(f"/campaign/{cid}/attack/info?actor=pc:{torin}&target={G1}&src=src-weapon={sword}").get_json()
ok(any(r_["id"] == "assassinate" and r_["side"] == "adv" for r_ in info["reasons"]), f"Ликвидация: ▲ по не ходившему — {info['reasons']}")


def turn_of(key):
    for _ in range(8):
        order = q("SELECT id, kind, ref_id FROM combatants ORDER BY initiative DESC, id")
        t = q("SELECT turn FROM combats")[0]["turn"]
        r_ = order[t % len(order)]
        if (f"pc:{r_['ref_id']}" if r_["kind"] == "pc" else f"en:{r_['id']}") == key:
            return
        gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})


def cast(spell, slot, targets, **kw):
    x("UPDATE combatants SET econ='{}'")
    return pl2.post(f"/campaign/{cid}/action", data=dict({"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "spell",
                                                          "src_sel": f"src-spell={spell}", "desc": spell, "econ": "action",
                                                          "slot": slot, "target": targets}, **kw))


# Построение заклинаний: «Огненный шар» по Торину и гоблину — Торин не задет
cast("fireball", "3", [f"pc:{torin}", G1], effect="damage", amount="20", dtype="огонь", gs_on="1", gs_ab="dex", gs_half="1")
gs = json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
ok([r_["key"] for r_ in gs["rows"]] == [G1], f"Построение заклинаний: в спасброске только гоблин — {[r_['key'] for r_ in gs['rows']]}")
ok("не задеты: Торин" in log(), f"в логе: {log()}")
gm.post(f"/gsave/{q('SELECT id FROM group_saves ORDER BY id DESC')[0]['id']}/gm", data={"csrf_token": gm.t, "action": "cancel"})
x("UPDATE group_saves SET status='applied'")

# Мощный заговор: «Брызги кислоты» без «половины при успехе» — половина всё равно
cast("acid-splash", "", [G1], effect="damage", amount="4", dtype="кислота", gs_on="1", gs_ab="dex")
gs = json.loads(q("SELECT data FROM group_saves ORDER BY id DESC")[0]["data"])
ok(gs["half"] and "Мощный заговор" in log(), "Мощный заговор: у заговора — половина при успехе")
x("UPDATE group_saves SET status='applied'")

# Перегрузка: первый раз без вреда, второй — 2к12 за круг себе
page = pl2.get(f"/campaign/{cid}/action?actor=pc:{elara}").get_data(as_text=True)
ok('id="overchannel"' in page, "в окне — галочка «Перегрузка»")
cast("magic-missile", "1", [G3], effect="damage", amount="15", dtype="силовое поле", overchannel="1")
ok(res(elara, "overchannel")["cur"] == 0 and "без вреда" in log(), f"Перегрузка: первый раз без вреда — {log(4)}")
cast("magic-missile", "1", [G3], effect="damage", amount="15", dtype="силовое поле", overchannel="1")
ok(st(elara).get("overchannel") == 1 and "2к12 некротического" in log(), f"второй раз — 2к12 за круг себе: {log(4)}")
cast("magic-missile", "1", [G2], effect="damage", amount="3", dtype="силовое поле")
ok(st(elara).get("overchannel") == 1, "без галочки — не считается")

# Мрачная жатва: убила гоблина «Волшебной стрелой» 1 круга — +2 хита
become(elara, "wizard", "necromancy", 8)
set_st(elara, hp=10)
cast("magic-missile", "1", [G2], effect="damage", amount="30", dtype="силовое поле")
ok(st(elara)["hp"] == 12 and "Мрачная жатва" in log(), f"Мрачная жатва: убит гоблин — +2: {st(elara)['hp']} | {log(4)}")
# и через спасбросок группы: «Увядание» 4 круга (некромантия) — +12
set_st(elara, hp=10)
cast("blight", "4", [G1], effect="damage", amount="40", dtype="некротический", gs_on="1", gs_ab="con", gs_half="1")
gid = q("SELECT id FROM group_saves ORDER BY id DESC")[0]["id"]
ok(json.loads(q("SELECT data FROM group_saves WHERE id=?", (gid,))[0]["data"]).get("reap") == 12, "в спасброске — «Мрачная жатва» 3 × 4")
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "all_fail"})
gm.post(f"/gsave/{gid}/gm", data={"csrf_token": gm.t, "action": "apply"})
ok(st(elara)["hp"] == 22, f"после спасброска гоблин убит — Элара +12: {st(elara)['hp']} | {log(5)}")

# Высшее исцеление и Благословенный целитель: «Лечащее слово»… «Лечение ран» 1 круга — максимум 8 + МДР 3 + 2 + 1
become(elara, "cleric", "life", 17)
set_st(elara, hp=10)
set_st(torin, hp=1)
cast("cure-wounds", "1", [f"pc:{torin}"], effect="heal", amount="5")
ok(st(torin)["hp"] == 15 and "Высшее исцеление" in log(), f"Высшее исцеление: 14 вместо 5 — {st(torin)['hp']} | {log(5)}")
ok(st(elara)["hp"] == 13 and "Благословенный целитель" in log(), f"Благословенный целитель: +3 себе — {st(elara)['hp']}")

# Голос авторитета и Гравитационный колодец — напоминания
become(elara, "cleric", "order", 3)
cast("bless", "1", [f"pc:{torin}"], effect="none")
ok("«Голос авторитета»: Торин может сразу реакцией атаковать" in log(), f"Голос авторитета: {log(4)}")
become(elara, "wizard", "graviturgy", 6)
cast("magic-missile", "1", [G3], effect="damage", amount="2", dtype="силовое поле")
ok("Гравитационный колодец" in log(), "Гравитационный колодец: напоминание сдвинуть цель")

# Уцелевший: в начале хода Торина при хитах не выше половины — +5 + ТЕЛ
become(torin, "fighter", "champion", 18)
turn_of(f"pc:{elara}")
set_st(torin, hp=10)
turn_of(f"pc:{torin}")
tc = D.compute(json.loads(q("SELECT data FROM characters WHERE id=?", (torin,))[0]["data"]))
up = tc["fx"]["trigger"][0]["heal"]          # 5 + ТЕЛ героя (у Торина — с расовой прибавкой)
ok(up == 5 + int(next(a_ for a_ in tc["abilities"] if a_["id"] == "con")["mod"]), f"Уцелевший: 5 + ТЕЛ = {up}")
ok(st(torin)["hp"] == 10 + up and f"«Уцелевший» — +{up} хитов" in log(12), f"Уцелевший: +5 + ТЕЛ в начале хода — {st(torin)['hp']} | {log(12)}")
turn_of(f"pc:{elara}")
turn_of(f"pc:{torin}")
ok(st(torin)["hp"] == 10 + 2 * up, "и снова в следующем раунде")

# Святой нимб: в начале хода врага — напоминание Мастеру (поля боя нет)
become(torin, "paladin", "devotion", 20)
turn_of(f"pc:{torin}")
x("UPDATE combatants SET econ='{}'")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "feature", "src_sel": "src-feature=Святой нимб",
                                         "desc": "Святой нимб", "econ": "action", "effect": "none"})
ok(any(m_.get("sp") == "holy_nimbus" for m_ in st(torin).get("marks") or []), "Святой нимб включён")
turn_of(G4)
gm_log = " | ".join(r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC LIMIT 6"))
ok("«Святой нимб» (Торин): Гоблин 4 начинает ход — если между ними не больше 30 фт., 10 урона (излучение)" in gm_log, f"Мастеру: {gm_log}")

# Аура покорения: только испуганному врагу
become(torin, "paladin", "conquest", 7)
turn_of(f"pc:{torin}")
turn_of(G4)
gm_log = " | ".join(r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC LIMIT 6"))
ok("Аура покорения" not in gm_log, "неиспуганному — ничего")
gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": f"pc:{torin}", "type": "other", "desc": "Испуг", "econ": "action",
                                         "effect": "none", "cond": "frightened", "cond_dur": "rounds", "cond_rounds": "10",
                                         "target": [G4]})
turn_of(f"pc:{torin}")
turn_of(G4)
gm_log = " | ".join(r_["text"] for r_ in q("SELECT text FROM log_entries WHERE gm_only=1 ORDER BY id DESC LIMIT 6"))
ok("«Аура покорения» (Торин): Гоблин 4 начинает ход — если между ними не больше 10 фт., 3 урона (психический); скорость 0" in gm_log, f"испуганному — напоминание: {gm_log}")

# Сумеречное святилище: в конце хода Торина — кость временных хитов
become(elara, "cleric", "twilight", 2)
turn_of(f"pc:{elara}")
x("UPDATE combatants SET econ='{}'")
pl2.post(f"/campaign/{cid}/action", data={"csrf_token": pl2.t, "actor": f"pc:{elara}", "type": "feature",
                                          "src_sel": "src-feature=Божественный канал: сумеречное святилище",
                                          "desc": "Сумеречное святилище", "econ": "action", "effect": "none"})
turn_of(f"pc:{torin}")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
ok("«Сумеречное святилище» (Элара): Торин заканчивает ход — если между ними не больше 30 фт., 1к6 + 2 временных хитов" in log(12), f"святилище: {log(12)}")
print("ALL OK")
