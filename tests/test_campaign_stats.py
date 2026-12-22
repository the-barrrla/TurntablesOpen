"""Статистика кампании: урон и криты из действий боя, броски к20, спасброски от смерти и заклинания из лога,
звания, выбор сессии. Видят все участники — в ней нет врагов, заметок Мастера и чисел, раскрывающих хиты врагов."""
import json
import re
from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import campaign_stats as CS
from turntables import dnd_data as D

# ---------- без базы: разбор строк лога ----------
H = [{"id": 1, "name": "Торин"}, {"id": 2, "name": "Тор"}]
got = {}


def bucket(h, ses):
    return got.setdefault((h["name"], ses), CS.blank())


def row(text, kind="info", ses=1, gm_only=0, undo=None, undone=0, ts="2026-12-11 20:00:00", private_to=None):
    return {"text": text, "kind": kind, "session_number": ses, "gm_only": gm_only, "undo": undo, "undone": undone, "ts": ts,
            "user_id": 1, "private_to": private_to}


bolt = next(sp for sp in D.SPELLS if sp["name"] == "Огненный снаряд")
heads = CS.read_log([
    row("🎲 Торин: Атлетика — к20: 14 +5 = 19", "check"),
    row("🎲 Тор: Скрытность с помехой — к20: 14 и 3 → 3 +2 = 5", "check"),
    row("🎯 Торин → Гоблин 1 (Длинный меч): к20 20 +5 = 25 против КД 15 — критическое попадание", "combat", gm_only=1),
    row("🎯 Гоблин 1 → Торин (Скимитар): к20 2 +4 = 6 против КД 18 — промах", "combat", gm_only=1),
    row("🎲 Торин: Восприятие — 9 +2 = 11 — провал (Сл 15)", "scene", gm_only=1),
    row("Инициатива: Тор 7 (к20: 5), Торин 15 (к20: 13), Гоблин 1 9", "combat"),
    row("Торин: спасбросок от смерти — выпало 1 — два провала (успехов 0, провалов 2)", "track"),
    row("Торин: спасбросок от смерти — выпало 8 + 2 = 10 — успех (успехов 1, провалов 2)", "combat"),
    row("Торин: спасбросок от смерти — выпало 20! Приходит в себя с 1 хитом", "combat"),
    row("Торин: проверка концентрации Сл 10 пройдена: выпало 11, итог 13", "track"),
    row("Торин: получает 7 урона → хиты 21/28", "track", undo="[]"),
    row("Торин: хиты упали до 0 — без сознания, начинаются спасброски от смерти."),
    row("Торин: Огненный снаряд, действием → Гоблин 1 — 6 урона (огонь)", "action", undo="[]"),
    row("Торин: Огненный снаряд + Скрытая атака (ячейка 1 круга) → Гоблин 1 — 9 урона", "action", undo="[]"),
    row("Торин: Удар мечом → Гоблин 1 — 4 урона", "action", undo="[]"),
    row("Тор: Огненный снаряд → Тайный Жрец — 30 урона", "action", undo="[]", undone=1, ts="2026-12-11 20:05:00"),
    row("Торин: получает 30 урона → хиты 0/28", ts="2026-12-11 20:05:00"),          # последствие отменённого действия
    row("Торин: получает 2 урона → хиты 19/28", "track", undo="[]", ts="2026-12-11 20:06:00"),
    row("Торин: получает 99 урона → хиты 0/28", "track", undo="[]", undone=1),
    row("✎ Торин: тайная заметка — выпало 3, итог 5", "note", gm_only=1),
], H, bucket)
t, tr = got[("Торин", 1)], got[("Тор", 1)]
ok(sorted(t["d20"]) == [1, 8, 11, 13, 14, 20, 20] and sorted(tr["d20"]) == [3, 5],
   "к20: проверка, атака героя, инициатива, концентрация, спасброски от смерти; «Тор» не путается с «Торин»")
ok(t["death"] == {"n": 3, "ok": 2, "fail": 1, "nat20": 1, "nat1": 1}, "спасброски от смерти: успехи, провалы, 20 и 1")
ok(t["taken_log"] == 9 and t["downs"] == 1, "полученный урон — без отменённого и без последствий отменённого действия")
ok(t["spells"] == {bolt["id"]: 2} and not tr["spells"], "заклинания — по названию из справочника; отменённое не считается")
ok(len(heads) == 1 and heads[0][1].startswith("Тор: Огненный снаряд"), "отменённые действия запомнены — по ним отсеиваются события боя")
ok(CS.spell_of("Удар мечом → Гоблин") is None and CS.spell_of("огненный снаряд; состояние: горит")["id"] == bolt["id"], "заклинание узнаётся по началу записи")

ok(t["atk"] == 1 and t["atk_hit"] == 1 and t["slots"] == {1: 1}, "меткость — по броскам атаки героя (не врага); ячейка — из записи действия")

# ---------- без базы: меткость, ячейки, добыча, опыт, уровни, отдых ----------
got.clear()
parties = {}
H3 = H + [{"id": 3, "name": "Элара"}]
CS.read_log([
    row("🎯 Торин → Гоблин 1 (Длинный меч): к20 3 +5 = 8 против КД 15 — промах; с помехой: темнота", "combat", gm_only=1),
    row("🎯 Торин → Гоблин 1 (Длинный меч): к20 15 +5 = 20 против КД 15 — попадание", "combat", gm_only=1),
    row("🎯 Тор → Гоблин 1 (Лук): к20 14 и 7 → 14 +5 = 19 (КД цели неизвестен) — попадание", "combat", gm_only=1),
    row("Элара: Огненный шар (ячейка 3 круга) · действием → Гоблин 1 — 20 урона (огонь)", "action", undo="[]"),
    row("Элара: реакция — Щит (ячейка 1 круга)", "combat"),
    row("Тор: Мистический заряд (ячейка договора (2 круг)) → Гоблин 1 — 9 урона", "action", undo="[]"),
    row("Элара: Огненный шар (ячейка 3 круга) → Гоблин 2 — 30 урона", "action", undo="[]", undone=1),
    row("Элара: тратит ячейку 2 круга → осталось 1/3", "track", private_to=5),
    row("В общую добычу: «Длинный лук» ×3, «Свеча», «Меч +1 (5 зм)», +3 пм, +6 зм, −2 см", "item", undo="[]"),
    row("Деньги в общей добыче: +1 зм, −5 см → 1 пм 2 зм", "item", undo="[]"),
    row("Мастер выдаёт Торин: «Зелье лечения» ×2, 5 зм 3 см", "item", undo="[]"),
    row("Торин забирает из добычи «Длинный лук» ×2", "item", undo="[]"),
    row("Тор получает из добычи «Свеча»", "item", undo="[]"),
    row("Элара забирает из добычи «Меч +1 (5 зм)»", "item", undo="[]", undone=1),
    row("Добыча распределена (с разменом): Торин: 5 зм; Торин: «Кольцо» ×1; Элара: «Карта» ×1; Элара: 3 см", "item", undo="[]"),
    row("⬆ Повышение уровня: Торин (3 → 4)", "levelup"),
    row("⬆ Торин: 4 уровень — хиты +7 (к10: 6, ТЕЛ +1)", "levelup", undo="[]"),
    row("⬆ Тор: 2 уровень — хиты +5", "levelup", undo="[]", undone=1),
    row("✦ Опыт: +1\u00a0200 каждому — Торин, Элара (за дракона)", undo="[]"),
    row("☕ Короткий отдых: Торин, Элара", "rest", undo="[]"),
    row("☕ Короткий отдых завершён", "rest"),
    row("🌙 Долгий отдых: Торин, Элара, Тор", "rest", undo="[]", ses=2),
], H3, bucket, lambda ses: parties.setdefault(ses, CS.party_blank()))
t, tr, te = (CS.total([got[(n, 1)]]) for n in ("Торин", "Тор", "Элара"))
ok((t["atk"], t["atk_hit"], t["atk_pct"], tr["atk_pct"]) == (2, 1, 50, 100) and te["atk"] == 0, "меткость: попадания и промахи окна броска атаки")
ok(te["slots"] == {3: 1, 1: 1} and te["slot_text"] == "1 круга, 3 круга" and tr["slots"] == {2: 1},
   "ячейки: действие, реакция, ячейка договора; отменённое и отмеченное на листе (видит только хозяин) не считаются")
ok((t["loot"], tr["loot"], te["loot"]) == (3, 1, 1), "взято из добычи: выдано Мастером, забрано, по ведомости; «Тор» не путается с «Торин»")
p1 = parties[1]
ok(p1["found"] == 4 and p1["found_cp"] == 3000 + 600 + 100 + 530, f"найдено: 4 вещи и монеты (только прибавленные, «5 зм» в названии не в счёт): {p1}")
ok(t["levels"] == [4] and tr["levels"] == [] and t["xp"] == 1200 and te["xp"] == 1200 and t["xp_text"] == "1\u00a0200",
   "новый уровень — по завершённому повышению, отменённое не в счёт; опыт каждому")
ok((p1["short"], p1["long"], parties[2]["long"]) == (1, 0, 1) and p1["xp"] == [{"each": 1200, "n": 2, "why": "за дракона"}],
   "отдых отряда — по началу отдыха, «завершён» не второй отдых; начисления опыта с причиной")
ok(CS.money(4230) == "42 зм" and CS.money(530) == "5 зм 3 см" and CS.money(123456) == "1\u00a0235 зм" and CS.hours_text(200) == "3 ч 20 мин"
   and CS.hours_text(45) == "45 мин" and CS.hours_text(120) == "2 ч", "монеты и время — коротко и по-русски")
base = CS.total([CS.blank()])
r1 = (H[0], dict(base, atk=8, atk_hit=6, atk_pct=75, atk_miss=2, slot_n=4, loot=1))
r2 = (H[1], dict(base, atk=5, atk_hit=2, atk_pct=40, atk_miss=3, slot_n=1, loot=3))
ts = {x["name"]: x for x in CS.titles([r1, r2], "кампании", True, True)}
ok(ts["Снайпер"]["who"] == "Торин" and "75% атак в цель (6 из 8)" in ts["Снайпер"]["text"] and ts["Мимо цели"]["who"] == "Тор",
   "«Снайпер» и «Мимо цели» — по доле попаданий")
ok(ts["Неутомимый чародей"]["who"] == "Торин" and ts["Хомяк отряда"]["who"] == "Тор", "«Неутомимый чародей» и «Хомяк отряда»")
few = {x["name"] for x in CS.titles([(H[0], dict(r1[1], atk=4, atk_pct=50, atk_miss=2)), r2], "кампании", True, True)}
ok("Снайпер" not in few and "Мимо цели" in few, "мало бросков атаки — доли не сравниваются, «Мимо цели» по числу промахов")
items = [{"n": 1, "taken": 9, "dealt": 30, "rolls": 6, "avg": 12.5, "fights": 1, "minutes": 200},
         {"n": 2, "taken": 14, "dealt": 30, "rolls": 5, "avg": 8.0, "fights": 2, "minutes": 150},
         {"n": 3, "taken": 14, "dealt": 0, "rolls": 2, "avg": 20.0, "fights": 0, "minutes": None}]
bs = {b["name"]: b for b in CS.compare(items, True)}
ok(bs["Самая кровавая"]["who"] == "сессии 2 и 3" and bs["Самая разгромная"]["who"] == "сессии 1 и 2" and bs["Самая удачливая"]["who"] == "сессия 1"
   and bs["Самая невезучая"]["who"] == "сессия 2" and bs["Самая долгая"]["text"] == "за столом 3 ч 20 мин" and bs["Больше всего боёв"]["who"] == "сессия 2",
   f"сессии рядом: самые-самые (мало бросков — не сравнивается): {bs}")
ok("Самая разгромная" not in {b["name"] for b in CS.compare(items, False)}, "урон врагам по сессиям скрыт, если игрок не видит чисел хитов врагов")

got.clear()
ev = {"combat_id": 1, "ses": 1, "actor": "Торин", "actor_side": "party", "target": "Тайный Жрец", "target_key": "en:5", "target_side": "enemy",
      "effect": "damage", "amount": 12, "crit": 1, "defeated": 1, "dtype": "рубящий", "label": "Длинный меч", "created_at": "2026-12-11 20:10:00"}
CS.read_events([ev, dict(ev, amount=5, crit=0, defeated=0),
                dict(ev, actor="Тор", target="Торин", target_key="pc:1", target_side="party", amount=3),
                dict(ev, actor="Гоблин 1", actor_side="enemy", target="Торин", target_key="pc:1", target_side="party", amount=4),
                dict(ev, actor="Тор", effect="heal", target="Торин", target_key="pc:1", target_side="party", amount=6),
                dict(ev, actor="Тор", amount=30, created_at="2026-12-11 20:04:59"),            # отменённое действие
                dict(ev, actor="Тор", amount=2, created_at="2026-12-11 20:04:59")], H, bucket, heads)   # в ту же секунду, но другое
t, tr = CS.total([got[("Торин", 1)]]), CS.total([got[("Тор", 1)]])
ok(t["dealt"] == 17 and t["crits"] == 1 and t["kills"] == 1 and t["best"]["amount"] == 12 and t["taken"] == 7,
   "события боя: урон врагам, криты, поверженные, лучший удар, полученный урон")
ok(tr["friendly"] == 3 and tr["healed"] == 6 and tr["dealt"] == 2, "урон союзнику — «по своим», лечение — лекарю, отменённый удар не считается")
rows = [(H[0], dict(t, rolls=6, avg=13.5, nat20=1, nat1=1)), (H[1], dict(tr, rolls=5, avg=4.2, nat20=0, nat1=2))]
ts = {x["name"]: x for x in CS.titles(rows, "сессии", True, True)}
ok(ts["Гроза врагов"]["who"] == "Торин" and "17" in ts["Гроза врагов"]["text"] and "Тайный Жрец" in ts["Удар сессии"]["text"],
   "звания Мастеру — с числами и целью удара")
ok(ts["Самый невезучий кубик сессии"]["who"] == "Тор" and ts["Любимец костей"]["who"] == "Торин", "самый невезучий кубик — по среднему на к20")
tp = {x["name"]: x for x in CS.titles(rows, "сессии", False, False)}
ok("17" not in tp["Гроза врагов"]["text"] and "12" not in tp["Удар сессии"]["text"] and "Тайный Жрец" not in json.dumps(tp, ensure_ascii=False),
   "звания игрокам — без чисел урона по врагам и без имён врагов")
few = {x["name"]: x for x in CS.titles([(H[0], dict(t, rolls=2, avg=10.5, nat20=1, nat1=1))], "кампании", True, True)}
ok("Любимец костей" not in few and "единиц на к20: 1" in few["Самый невезучий кубик кампании"]["text"], "мало бросков — среднее не сравнивается, звание по единицам")

# ---------- сессия 1: бой, броски, заклинания ----------
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
out = client("stranger")
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
url = f"/campaign/{cid}/stats"
ok("Считать пока нечего" in gm.get(url).get_data(as_text=True), "пустая кампания — понятная заглушка")
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Длинный меч', 'weapon', 1, 3, ?, 0, ?)",
          (torin, json.dumps({"equipped": True, "srd": "longsword", "damage": "1к8", "dtype": "рубящий"}, ensure_ascii=False), A.now()))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps(
    [{"enemy_pick": "Гоблин", "enemy_name": "Тайный Жрец", "enemy_count": "1", "hp_mode": "custom", "enemy_hp": "77"},
     {"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
en = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants WHERE kind='enemy'")}
priest, goblin = en["Тайный Жрец"], en["Гоблин"]
rows = {r["ref_id"]: r["id"] for r in q("SELECT id, ref_id FROM combatants WHERE kind='pc'")}
gm.post(f"/campaign/{cid}/combat/initiative", data={"csrf_token": gm.t, f"ini_{rows[torin]}": "15", f"roll_{rows[torin]}": "13",
                                                    f"ini_{rows[elara]}": "9", f"roll_{rows[elara]}": "7"})


def act(c, actor, target, effect, amount, desc="Удар", kind="attack", **extra):
    d = {"csrf_token": c.t, "actor": actor, "type": kind, "desc": desc, "effect": effect, "econ": "action", "target": target, "amount": str(amount)}
    d.update(extra)
    return c.post(f"/campaign/{cid}/action", data=d)


def atk(d1, target):
    return pl.post(f"/campaign/{cid}/attack/roll", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "target": f"en:{target}",
                                                        "src": f"src-weapon={sword}", "d1": str(d1)}).get_json()


j = atk(20, priest)                               # Торин: крит по Жрецу на 21
ok(j["ok"] and j["crit"], "бросок атаки с натуральной 20 — крит")
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "src_sel": f"src-weapon={sword}",
                                        "desc": "Длинный меч", "econ": "action", "effect": "damage", "amount": "21", "atk_id": str(j["id"])})
j = atk(1, priest)                                # и промах на единице
pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": f"pc:{torin}", "type": "attack", "effect": "damage", "amount": "5",
                                        "atk_id": str(j["id"])})
for n in (6, 9):                                  # Элара дважды колдует «Огненный снаряд» по Жрецу
    act(pl2, f"pc:{elara}", f"en:{priest}", "damage", n, desc="Огненный снаряд", kind="spell")
act(pl2, f"pc:{elara}", f"pc:{torin}", "heal", 4, desc="Лечащее слово", kind="spell")
act(gm, f"en:{goblin}", f"pc:{torin}", "damage", 5, desc="Скимитар")              # гоблин бьёт Торина
gm.post(f"/character/{elara}/track", data={"csrf_token": gm.t, "op": "damage", "n": "3"})       # «−3» на плитке Элары
act(pl2, f"pc:{elara}", f"en:{goblin}", "damage", 50, desc="Огненный снаряд", kind="spell")     # это действие Элара отменит
ok(pl2.post(f"/campaign/{cid}/undo", data={"csrf_token": pl2.t}).status_code == 302
   and q("SELECT undone FROM log_entries WHERE kind='action' ORDER BY id DESC LIMIT 1")[0]["undone"] == 1, "действие отменено")
ok(q("SELECT l.undone FROM combat_events e JOIN log_entries l ON l.id = e.log_id WHERE e.amount = 50")[0]["undone"] == 1,
   "удар отменённого действия связан с его записью в логе — в счёт не идёт")
pl2.post(f"/character/{elara}/check", data={"csrf_token": pl2.t, "key": "sk:arcana", "d1": "4"}, headers={"X-Requested-With": "fetch"})
gm.post(f"/campaign/{cid}/note", data={"csrf_token": gm.t, "text": "Жрец на самом деле вампир", "gm_only": "1"})
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "set_hp", "n": "0"})
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "death_roll", "roll": "6", "bonus": "0"})
gm.post(f"/character/{torin}/track", data={"csrf_token": gm.t, "op": "death_roll", "roll": "20", "bonus": "0"})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "end"})
ok(q("SELECT session_number FROM combat_reports")[0]["session_number"] == 1, "бой завершён в сессии 1")
ok(q("SELECT 1 FROM log_entries WHERE gm_only = 1 AND text LIKE '%вампир%'"), "заметка Мастера записана только для него")

x("UPDATE campaigns SET enemy_hp_vis = 'hidden' WHERE id = ?", (cid,))
g = gm.get(url).get_data(as_text=True)


def card(html, name):
    """Карточка героя на странице — от её заголовка до следующей карточки."""
    m = re.search(r'<section class="card st-hero" aria-label="%s">(.*?)</section>' % re.escape(name), html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1))) if m else ""


ct, ce = card(g, "Торин"), card(g, "Элара")
ok("Нанёс урона 21" in ct and "Получил урона 5" in ct and "21 — Длинный меч по Тайный Жрец крит" in ct, f"Торин у Мастера: урон, лучший удар с целью: {ct}")
ok("критов: 1" in ct and "бросков: 5" in ct and "в среднем 12,0" in ct and "«20»: 2" in ct and "«1»: 1" in ct,
   "Торин: крит, пять бросков к20 (две атаки, инициатива, два спасброска от смерти), две двадцатки и единица")
ok("Спасброски от смерти 2 : успехов 1, провалов 1" in ct and "Падал до 0 хитов 1 раз" in ct, f"Торин: спасброски от смерти и падение: {ct}")
ok("Нанёс урона 15" in ce and "Получил урона 3" in ce and "Вылечил в бою 4" in ce, f"Элара: 6 + 9 урона (отменённые 50 не в счёт), 3 получено, 4 вылечено: {ce}")
ok("Огненный снаряд × 2" in ce and "бросков: 2" in ce, "Элара: «Огненный снаряд» дважды, два броска к20 (инициатива и проверка)")
ok("Гроза врагов" in g and "Удар кампании" in g and "Мастер критов" in g and "Двадцатка!" in g and "На волосок от смерти" in g, "звания на странице")
ok("Частые заклинания" in g and "Откуда эти числа" in g, "частые заклинания и пояснение, откуда числа")
ok(f'href="{url}?session=1"' in g and "Вся кампания" in g, "выбор: вся кампания или сессия")

# ---------- игрок: то же, но без тайного ----------
p = pl.get(url)
ph = p.get_data(as_text=True)
ok(p.status_code == 200 and "Торин" in ph and "Элара" in ph, "игрок видит статистику отряда")
ok("Тайный Жрец" in g and "Тайный Жрец" not in ph and "Гоблин" not in ph, "имён врагов у игрока нет (у Мастера — есть)")
ok("вампир" not in ph and "вампир" not in g and "КД" not in ph, "заметки Мастера и КД в статистику не попадают")
ok("Числа урона по врагам скрыты" in ph and "Нанёс урона 21" not in card(ph, "Торин") and "58%" in card(ph, "Торин"),
   f"хиты врагов скрыты — у игрока доля урона вместо числа: {card(ph, 'Торин')}")
ok("21 —" not in card(ph, "Торин") and "Длинный меч" in card(ph, "Торин") and "36 урона" not in ph, "лучший удар и «Гроза врагов» — без чисел")
ok("Получил урона 5" in card(ph, "Торин") and "Огненный снаряд × 2" in card(ph, "Элара"), "свой урон, броски и заклинания игрок видит")
x("UPDATE campaigns SET enemy_hp_vis = 'numbers' WHERE id = ?", (cid,))
ph = pl.get(url).get_data(as_text=True)
ok("Нанёс урона 21" in card(ph, "Торин") and "Числа урона по врагам скрыты" not in ph and "Тайный Жрец" not in ph,
   "Мастер показывает хиты врагов числами — числа урона видны, имён врагов всё равно нет")
ok(out.get(url).status_code == 403, "посторонний статистику не видит")

# ---------- сессия 2 и выбор сессии ----------
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "stop"})
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "2"})
pl.post(f"/character/{torin}/check", data={"csrf_token": pl.t, "key": "sk:athletics", "d1": "17"}, headers={"X-Requested-With": "fetch"})
s1, s2 = gm.get(url + "?session=1").get_data(as_text=True), gm.get(url + "?session=2").get_data(as_text=True)
ok("Статистика сессии 1" in s1 and "Нанёс урона 21" in card(s1, "Торин") and "Удар сессии" in s1, "сессия 1 — свой счёт и «Удар сессии»")
ok("бросков: 1" in card(s2, "Торин") and "Нанёс урона 0" in card(s2, "Торин") and card(s2, "Элара") == "" and "Пока без записей: Элара" in s2,
   "сессия 2 — только её бросок; герой без записей назван отдельно")
ok("бросков: 6" in card(gm.get(url).get_data(as_text=True), "Торин"), "вся кампания — обе сессии вместе")
ok(gm.get(url + "?session=9").status_code == 404, "нет такой сессии — 404")
prep = x("INSERT INTO sessions (campaign_id, number, title, updated_at, status, prep) VALUES (?, 7, 'Тайный финал', ?, 'planned', '{\"x\": 1}')", (cid, A.now()))
ok("Тайный финал" not in pl.get(url).get_data(as_text=True) and pl.get(url + "?session=7").status_code == 404, "подготовленная сессия в статистике не видна")

# ---------- меткость, ячейки, добыча, опыт, отдых; сессии рядом и летопись ----------
r = act(pl2, f"pc:{elara}", "", "none", 0, desc="Волшебная стрела", kind="spell", slot="1")
ok(q("SELECT 1 FROM log_entries WHERE kind = 'action' AND text LIKE 'Элара: Волшебная стрела%ячейка 1 круга%'"),
   f"действие с ячейкой записано: {[r['text'] for r in q('SELECT text FROM log_entries ORDER BY id DESC LIMIT 2')]}")
gm.post(f"/campaign/{cid}/loot", data={"csrf_token": gm.t, "action": "add", "name": "Длинный лук", "qty": "2", "c_gp": "7"})
bow = q("SELECT id FROM loot WHERE name = 'Длинный лук'")[0]["id"]
pl.post(f"/campaign/{cid}/loot", data={"csrf_token": pl.t, "action": "take", "lid": bow, "chid": torin, "qty": "1"})
gm.post(f"/campaign/{cid}/xp", data={"csrf_token": gm.t, "award": "0", "pc": [torin, elara], "total": "300", "why": "за мост"})
gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [torin, elara]})
gm.post(f"/rest/{q('SELECT MAX(id) i FROM rests')[0]['i']}/close", data={"csrf_token": gm.t})
ok(q("SELECT 1 FROM log_entries WHERE text LIKE '✦ Опыт: +150 каждому%'") and q("SELECT 1 FROM log_entries WHERE text LIKE '🌙 Долгий отдых%'"),
   "опыт и долгий отдых записаны")
x("UPDATE sessions SET started_at = '2026-12-11 18:00:00', finished_at = '2026-12-11 21:20:00', world_start = ?, world_end = ?"
  " WHERE campaign_id = ? AND number = 1", (10 * 1440 + 8 * 60, 12 * 1440 + 20 * 60, cid))
g = gm.get(url).get_data(as_text=True)
flat = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", g))
ct, ce = card(g, "Торин"), card(g, "Элара")
ok("Меткость в цель 1 из 2 ( 50% )" in ct and "Из добычи 1 вещь" in ct and "Рост +150 опыта" in ct, f"Торин: меткость, добыча, опыт: {ct}")
ok("Ячейки 1 : 1 круга" in ce and "Рост +150 опыта" in ce, f"Элара: ячейка и опыт: {ce}")
ok("атак в цель (1 из 2)" in flat and "ячейка заклинаний потрачена" in flat and "вещь в добыче · монет на 7 зм" in flat, "плитки отряда: меткость, ячейки, добыча")
ok("Сессии рядом" in g and "Самая кровавая сессия 1" in flat and "Урон врагам" in g, "сессии рядом: таблица и самые-самые")
ok("Летопись отряда" in g and "За столом 3 ч 20 мин" in flat and "прошло 2 дня 12 часов" in flat, f"летопись: время за столом и в мире")
ok("Отдых долгий" in flat and "Опыт +150 каждому (за мост)" in flat and "Нашли 1 вещь, монет на 7 зм" in flat and "Бои 1 бой, 1 раунд" in flat,
   "летопись: отдых, опыт, найденное, бои")
ok("Хомяк отряда" in g and "Неутомимый чародей" in g, "новые звания на странице")
s2 = gm.get(url + "?session=2").get_data(as_text=True)
ok("Летопись сессии" in s2 and "Сессии рядом" not in s2 and "идёт уже" in s2, "одна сессия: своя летопись, без сравнения; идущая сессия — «идёт уже»")
x("UPDATE sessions SET started_at = '2026-11-03 14:00:00' WHERE campaign_id = ? AND number = 2", (cid,))
ok("идёт уже" not in gm.get(url + "?session=2").get_data(as_text=True), "сессию забыли закончить (идёт дольше суток) — время за столом не показывается")
x("UPDATE campaigns SET enemy_hp_vis = 'hidden' WHERE id = ?", (cid,))
ph = pl.get(url).get_data(as_text=True)
ok("Сессии рядом" in ph and "Урон врагам" not in ph and "Самая разгромная" not in ph and "Летопись отряда" in ph, "игроку: сессии и летопись — без урона по врагам")
ok("Тайный Жрец" not in ph and "КД" not in ph and "вампир" not in ph, "в новых разделах — ни врагов, ни КД, ни заметок Мастера")

# ---------- ссылки ----------
home_gm, home_pl = gm.get("/").get_data(as_text=True), pl.get("/").get_data(as_text=True)
ok(f'href="{url}"' in home_gm and "Статистика кампании" in home_gm, "плитка «Статистика кампании» в панели Мастера")
ok(f'href="{url}?session=1"' in home_gm and f'href="{url}?session=1"' in home_pl, "у рекапа сессии — ссылка на её статистику (и у игрока)")
sid = q("SELECT id FROM sessions WHERE campaign_id = ? AND number = 1", (cid,))[0]["id"]
ok(f'{url}?session=1' in gm.get(f"/campaign/{cid}/session/{sid}").get_data(as_text=True), "в редакторе рекапа — ссылка на статистику сессии")
ok(f'href="{url}"' in gm.get(f"/campaign/{cid}/combats").get_data(as_text=True), "ссылка со страницы «Итоги боёв»")
ok("/stats" not in gm.get("/tv/state").get_data(as_text=True), "на телевизор статистика не выводится")
print("ALL OK")
