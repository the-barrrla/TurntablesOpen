"""«Аура ненависти» паладина-клятвопреступника (turntables/auras.py): прибавка к урону рукопашным оружием ему, нежити и исчадиям — своим и
врагам. Вид врага остаётся тайной Мастера: игрок не узнаёт его ни по метке, ни по кнопке, ни по записи в логе."""
from forge_kit import *  # noqa: F401,F403
from turntables import auras as AU
from vtt_util import J, add, new_field

pl, pl2 = client("pl", create=False), client("pl2", create=False)
HERO = dict(AB, cha=16)          # человек: +1 → 17, модификатор +3
wear(tor, **{"class": "paladin", "subclass": "oathbreaker", "level": 7, "abilities_base": HERO})
wear(ela, **{"class": "wizard", "level": 9, "spell_ids": ["summon-undead"], "prepared_ids": ["summon-undead"]})
npc = lambda name, race: x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, ?, ?, '[\"name\"]', 1, 1, ?, ?)",          # noqa: E731
                           (cid_, name, json.dumps({"ac": "14", "hp": "20", "race": race}), A.now(), A.now()))
hand, lich = npc("Рагнар", "человек"), npc("Морт", "нежить, бывший эльф")
gm.post("/bestiary/new", data={"csrf_token": gm.t, "name": "Костяной страж", "type": "нежить", "size": "Средний", "ac": "13", "hp": "20",
                               "actions": "Коготь. Рукопашная атака оружием: +4 к попаданию, досягаемость 5 фт., одна цель. Попадание: 5 (1к6 + 2) рубящего урона."})
own = q("SELECT id FROM monsters ORDER BY id DESC LIMIT 1")[0]["id"]
post(f"/campaign/{cid_}/session/live", action="start", number="1")
post(f"/campaign/{cid_}/players-act")
T_, E_ = f"pc:{tor['id']}", f"pc:{ela['id']}"


def ask(fn):
    with A.app.test_request_context():
        A.session["uid"] = q("SELECT id FROM users WHERE username='gm'")[0]["id"]
        return fn()


hate = lambda key: ask(lambda: [(AU.label(r), n, r["sure"]) for r, n in AU.best(AU.reaching(AU.mate(cid_, key)), "melee")])          # noqa: E731
near = lambda c, key, on=1: c.post(f"/campaign/{cid_}/aura/near", data={"csrf_token": c.t, "who": key, "owner": tor["id"], "on": str(on)}).status_code          # noqa: E731
party = lambda c: c.get(f"/campaign/{cid_}/party").get_data(as_text=True)          # noqa: E731

# ---------------------------------------------------------------- 1. бой без поля: метку и кнопку на враге видит только Мастер
gm.post(f"/campaign/{cid_}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [tor["id"], ela["id"]], "npc": [hand, lich],
                                          "enemies": json.dumps([{"enemy_pick": n, "enemy_count": "1", "hp_mode": "std"} for n in ("Скелет", "Бес", "Гоблин", "Костяной страж")])})
gm.post(f"/campaign/{cid_}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - n) for n, r in enumerate(q("SELECT id FROM combatants ORDER BY id"))}, csrf_token=gm.t))
en = lambda name: f"en:{q('SELECT id FROM combatants WHERE name LIKE ?', (name + '%',))[0]['id']}"          # noqa: E731
S_, I_, G_, O_ = [en(n) for n in ("Скелет", "Бес", "Гоблин", "Костяной страж")]
ok([hate(k) for k in (S_, I_, O_, f"npc:{lich}")] == [[("Аура ненависти (Торин)", 3, False)]] * 4, f"нежить, исчадие, свой враг Мастера и НПС-нежить: {[hate(k) for k in (S_, I_, O_, f'npc:{lich}')]}")
ok(hate(G_) == [] and hate(E_) == [] and hate(f"npc:{hand}") == [], "гоблину, союзнице и НПС-человеку ненависть ничего не даёт")
ok(ask(lambda: AU.save(AU.mate(cid_, S_), "wis"))["n"] == 0 and not ask(lambda: AU.save(AU.mate(cid_, S_), "wis"))["notes"], "«Аура защиты» врагу-скелету не помогает")
g, p = party(gm), party(pl2)
ok(f'data-who="{S_}"' in g and f'data-who="{I_}"' in g and f'data-who="{G_}"' not in g, "у Мастера кнопка «Торин рядом» — у нежити и исчадия, у гоблина её нет")
ok(g.count("Аура ненависти (Торин)") >= 4 and "Аура ненависти (" not in p, "игрок по метке не узнает, что враг или НПС отряда — нежить")
ok("Аура ненависти" not in json.dumps(pl2.get("/live").get_json(), ensure_ascii=False), "и в живых окнах — тоже")
ok(near(pl2, S_) == near(pl2, G_) == 403, "и по ответу на чужое «Рядом» — тоже: скелету и гоблину отказ одинаковый")


def swing(who, to, src=1, c=gm):
    return c.post(f"/campaign/{cid_}/attack/roll", data={"csrf_token": c.t, "actor": who, "target": to, "src": f"src-monster={src}", "d1": "19", "d2": "18", "picked": "1"},
                  headers={"X-Requested-With": "fetch"}).get_json()


def bonus(who, to, src=1, c=gm):
    j = swing(who, to, src, c)
    return j, [a for a in j.get("addons") or [] if "Аура ненависти" in a["name"]]


_, a = bonus(S_, E_)
ok(len(a) == 1 and a[0]["dice"] == "3" and a[0]["ok"] and not a[0].get("on") and "если не дальше 10 фт." in a[0]["cost"], f"далеко или рядом, неизвестно: строка есть, но не отмечена: {a}")
ok(near(gm, S_) == 200, "Мастер нажал «Торин рядом» у скелета")
j, a = bonus(S_, E_)
ok(len(a) == 1 and a[0]["on"] and a[0]["one"] and a[0]["dtype"] == "колющий", f"рядом: +3 отмечено сразу, вид урона — как у меча, крит число не удваивает: {a}")
seen = q("SELECT MAX(id) n FROM log_entries")[0]["n"]
post(f"/campaign/{cid_}/action", actor=S_, type="attack", src_sel="src-monster=1", desc="Короткий меч", econ="free", effect="damage", amount="5", dtype="колющий",
     atk_id=str(j["id"]), target=E_, addon=[a[0]["id"]], part_n="3", part_dt="колющий", part_cm="0")
new = q("SELECT text, gm_only FROM log_entries WHERE id > ?", (seen,))
ok(any("Аура ненависти" in r["text"] and r["gm_only"] for r in new) and not any("Аура ненависти" in r["text"] and not r["gm_only"] for r in new), f"в логе ауру видит только Мастер: {[dict(r) for r in new]}")
ok(any(re.search(r"\b8\b", r["text"]) for r in new), f"урон 5 и 3: {[r['text'] for r in new]}")
_, a = bonus(S_, E_, 2)
ok(not any(x_["ok"] for x_ in a), f"лук — не рукопашное оружие: {a}")
_, a = bonus(G_, E_)
ok(a == [], "удар гоблина — без добавки")

# ---------------------------------------------------------------- 2. сам паладин, второй клятвопреступник, облик нежити
x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
  (tor["id"], json.dumps({"damage": "1к8", "dtype": "рубящий", "equipped": True, "props": ["versatile"], "versatile": "1к10"}, ensure_ascii=False), A.now()))
blade = ask(lambda: A.actor_options(T_, cid_))["weapons"][0]
ok(blade["damage"] == "1к8+6" and blade["versatile"] == "1к10+6" and ["Аура ненависти", "+3"] in blade["dmg_how"], f"у паладина +3 уже в уроне меча: {blade['damage']}, {blade['dmg_how']}")
ok(hate(T_) == [], "и второй раз своя аура не предлагается")
wear(ela, **{"class": "paladin", "subclass": "oathbreaker", "level": 18, "abilities_base": dict(AB, cha=19)})          # +5 и 30 фт.
ok(hate(S_) == [("Аура ненависти (Торин)", 3, True)] or hate(S_)[0][1] == 3, "две ауры не складываются: действует та, что точно достаёт")
near(gm, S_, 0)
ok(hate(S_) == [("Аура ненависти (Элара)", 5, False)], f"обе неизвестно где — большая: {hate(S_)}")
wear(ela, **{"class": "druid", "level": 7})
with A.app.app_context():
    s = A.load_char_state(ela["id"])
    s["form"] = {"kind": "wild", "ref": "srd:zombie", "name": "Зомби", "hp": 22, "hp_max": 22, "ac": 8, "speed": "20 фт."}
    A.save_char_state(ela["id"], s)
    A.get_db().commit()
ok(hate(E_) == [("Аура ненависти (Торин)", 3, False)], f"героиня в облике нежити — под аурой: {hate(E_)}")

# ---------------------------------------------------------------- 3. поле боя и призванная нежить
wear(ela, **{"class": "wizard", "level": 9, "spell_ids": ["summon-undead"], "prepared_ids": ["summon-undead"]})
pl2.post(f"/campaign/{cid_}/companion/deploy", data={"csrf_token": pl2.t, "ch": ela["id"], "key": "summon-undead"})
row = q("SELECT * FROM combatants WHERE extra LIKE '%owner%'")
ok(len(row) == 1, "дух нежити призван")
D_ = f"en:{row[0]['id']}"
mid = new_field(gm, cid_, "Склеп", w=1400, h=980, name="Склеп 20x14.png", publish=True)          # клетка 70 px = 5 фт.
C = lambda cx, cy: {"x": cx * 70 + 35, "y": cy * 70 + 35}          # noqa: E731
(t1,), (t2,), (t3,) = add(gm, mid, [["pc", tor["id"]]], **C(4, 5)), add(gm, mid, [["cb", int(S_[3:])]], **C(5, 5)), add(gm, mid, [["cb", int(D_[3:])]], **C(4, 6))
ok(hate(S_) == hate(D_) == [("Аура ненависти (Торин)", 3, True)], f"на поле расстояние считает сайт: {hate(S_)}, {hate(D_)}")
ok("Аура ненависти" in party(pl2) and f'data-who="{D_}"' not in party(pl2), "на своём духе игрок ауру видит, кнопка на поле не нужна")
seen = pl2.get(f"/map/{mid}/state").get_json()
ok([t["key"] for t in seen["tokens"] if t.pop("auras", None)] == [T_] and "Аура ненависти" not in json.dumps(seen, ensure_ascii=False).replace(D_, ""),
   "круг ауры — у паладина, про скелета поле игрока молчит")
x("UPDATE vtt_tokens SET x=? WHERE id=?", (C(12, 5)["x"], t2))
ok(hate(S_) == [], "скелет в 40 фт. — ауры нет")
wear(tor, **{"class": "paladin", "subclass": "oathbreaker", "level": 18, "abilities_base": HERO})
x("UPDATE vtt_tokens SET x=? WHERE id=?", (C(10, 5)["x"], t2))
ok(hate(S_) == [("Аура ненависти (Торин)", 3, True)], "с 18 уровня аура — 30 фт.")
with A.app.app_context():
    s = A.load_char_state(tor["id"])
    s["conditions"] = [{"key": "unconscious", "rounds": None}]
    A.save_char_state(tor["id"], s)
    A.get_db().commit()
ok(hate(S_) == [] and hate(D_) == [], "паладин без сознания — ауры нет")
print("ALL OK")
