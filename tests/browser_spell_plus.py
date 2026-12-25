"""Прибавки умений к заклинаниям в окне «Действие», как их видит игрок: «Мучительный взрыв» и другие семь (turntables/spell_adds.py).
Лучи — сколько попало в каждого, прибавка каждому лучу или одному; одна цель из нескольких; вид урона по выбору; лечение; отметки.
Запускается отдельно: python tests/browser_spell_plus.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401
from turntables import dnd_data as D

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm = client("gm", admin=True, create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
HERO, PAL = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
OLD = json.loads(q("SELECT data FROM characters WHERE id=?", (HERO,))[0]["data"])
AB = {"str": 10, "dex": 14, "con": 14, "int": 18, "wis": 18, "cha": 18}
of = lambda en: next(s for s in D.SPELLS if s["en"].lower() == en.lower())      # noqa: E731
sid = lambda en: of(en)["id"]      # noqa: E731


def hero(cls, sub, lvl, spells, **choices):
    ids = [sid(s) for s in spells]
    d = dict(OLD, **{"class": cls, "subclass": sub, "level": lvl, "race": "tiefling", "subrace": "", "feats": [], "choices": choices, "abilities_base": AB, "own_nums": {},
                     "spell_ids": ids, "prepared_ids": ids})
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), HERO))
    with A.app.test_request_context():
        st = A.load_char_state(HERO)
        st["conc"], st["slots_used"] = None, {}
        A.save_char_state(HERO, st)
        A.get_db().commit()
    return {a["id"]: D.mod(a["score"]) for a in D.compute(d)["abilities"]}


hero("wizard", "evocation", 10, ["Fireball"])
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [HERO, PAL], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"}])})
g1, g2, g3 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
G1, G2, G3, ME, EL = f"en:{g1}", f"en:{g2}", f"en:{g3}", f"pc:{HERO}", f"pc:{PAL}"
x("UPDATE combatants SET initiative=20 WHERE kind='pc' AND ref_id=?", (HERO,))
errors = []
hp = lambda k: q("SELECT hp FROM combatants WHERE id=?", (k[3:],))[0]["hp"]      # noqa: E731

with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")
    ctx = b.new_context(viewport={"width": 1180, "height": 820}, device_scale_factor=1.5, reduced_motion="reduce", has_touch=True, service_workers="block")
    ctx.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '.check-modal { display: none !important; }'; document.head.append(s); })")
    p = ctx.new_page()
    p.set_default_timeout(9000)
    p.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
    p.goto(BASE + "/login"); p.fill("[name=username]", "pl"); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter"); p.wait_for_load_state("load")

    act = lambda a, v: (p.locator(f'[data-a="{a}"][data-v="{v}"]:visible').first.click(), p.wait_for_timeout(120))      # noqa: E731
    val = lambda n: p.evaluate("n => { const e = document.getElementById('action-form').elements[n]; return e && !e.disabled ? e.value : null; }", n)      # noqa: E731
    seen = lambda s: p.locator(s + ":visible").count()      # noqa: E731
    say = lambda: " ".join(p.inner_text("#aw-say").split())      # noqa: E731
    hint = lambda: " ".join(p.inner_text("#spell-nums-hint").split())      # noqa: E731
    row = lambda k: p.locator(f'.aw-row[data-k="{k}"]')      # noqa: E731
    per = lambda k: " ".join(row(k).locator(".aw-per").inner_text().split())      # noqa: E731
    num = lambda k: p.locator(f'[data-per="{k}"]')      # noqa: E731

    def cast(en, *keys):
        x("UPDATE combatants SET hp=200, hp_max=200 WHERE kind='enemy'")
        p.goto(f"{BASE}/campaign/{cid}/action?actor={ME}")
        p.wait_for_function("document.querySelector('.aw.is-ready')")
        p.wait_for_timeout(120)
        p.click(".aw-tabs label:has(input[value=spell])"); p.wait_for_timeout(120)
        p.click(f'[data-sel="src-spell"][data-v="{sid(en)}"]'); p.wait_for_timeout(200)
        for k in keys:
            if not p.locator(f'.aw-t[data-k="{k}"]:visible').count():
                p.click("[data-a=allies]:visible")
            p.click(f'.aw-t[data-k="{k}"]'); p.wait_for_timeout(120)
        p.wait_for_timeout(180)

    def shot(name):
        if OUT:
            p.evaluate("document.querySelectorAll('.flash, .toast').forEach(e => e.remove())")
            p.screenshot(path=f"{OUT}/{name}.png")

    def hit(d1="15"):
        p.fill("#atk-d1", d1); p.click("#atk-go"); p.wait_for_selector(".atk-verdict"); p.wait_for_timeout(250)

    def send():
        p.click("#action-submit"); p.wait_for_timeout(200); p.wait_for_load_state("load"); p.wait_for_timeout(200)

    # -------------------------------------------------- «Мучительный взрыв»: каждому лучу
    m = hero("warlock", "fiend", 11, ["Eldritch Blast"], invocation=["agonizing_blast"])
    cast("Eldritch Blast", G1, G2)
    ok("Лучей: 3" in hint() and f"Мучительный взрыв: +{m['cha']} каждому лучу." in hint() and say() == "Отметьте, сколько попало", f"три луча: {hint()}")
    ok(not seen(".feat-tip"), "второй раз о том же не говорим")
    act("dart", f"{G1}:1"); act("dart", f"{G1}:1"); act("dart", f"{G2}:1")
    ok(p.locator(f'[data-a=dart][data-v="{G2}:1"]').is_disabled() and "Попало: 3 из 3." in p.inner_text("#aw-each"), "больше трёх не отметить")
    ok("2к10" in per(G1) and f"+ {2 * m['cha']}" in per(G1) and f"+ {m['cha']}" in per(G2), f"два луча — прибавка дважды: {per(G1)}; {per(G2)}")
    num(G1).fill("11"); num(G2).fill("6"); p.wait_for_timeout(200)
    ok((val(f"amt_{G1}"), val(f"amt_{G2}")) == (str(11 + 2 * m["cha"]), str(6 + m["cha"])), "складывает сайт")
    shot("agonizing")
    send()
    ok((hp(G1), hp(G2)) == (200 - 11 - 2 * m["cha"], 200 - 6 - m["cha"]), f"и записывает: {hp(G1)}, {hp(G2)}")
    cast("Eldritch Blast", G1); act("dart", f"{G1}:1"); act("dart", f"{G1}:-1")
    p.click("#action-submit"); ok("Или запишите так" in p.inner_text("#aw-say") + p.inner_text("#aw-sl"), "ни один не попал — можно записать и так")

    # -------------------------------------------------- «Родство со стихией»
    m = hero("sorcerer", "draconic", 9, ["Fireball", "Scorching Ray", "Chromatic Orb", "Ice Storm", "Ray of Frost"], dragon_ancestor=["red"], metamagic=["transmuted", "quickened"])
    C = m["cha"]
    cast("Scorching Ray", G1, G2)
    act("dart", f"{G1}:1"); act("dart", f"{G2}:1"); act("dart", f"{G2}:1")
    ok(f"+ {C}" in per(G1) and "4к6" in per(G2) and "+" not in per(G2), f"«Палящий луч»: одному лучу, не каждому: {per(G1)}; {per(G2)}")
    ok(f"Родство со стихией: +{C} одному лучу." in hint(), hint())
    shot("affinity-rays")
    cast("Fireball", G1, G2); p.fill("#aw-n", "28"); p.wait_for_timeout(200)
    ok(val("amount") == str(28 + C) and not seen("#aw-one") and f"Кто провалит: {28 + C}" in p.inner_text("#aw-each"), "«Огненный шар»: бросок один на всех — прибавка всем")
    cast("Chromatic Orb", G1); hit()
    ok("если вид урона — огонь" in hint() and p.locator("#aw-op").is_hidden(), f"«Цветной шарик»: вид ещё не выбран: {hint()}")
    p.fill("#aw-n", "14")
    pick = lambda ru: (p.evaluate("v => { const s = document.getElementById('dtype'); s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", ru), p.wait_for_timeout(250))      # noqa: E731
    pick("огонь")
    ok(val("amount") == str(14 + C) and "уже прибавлено" in hint(), f"выбрали огонь — прибавилось: {val('amount')}")
    shot("affinity-orb")
    pick("холод")
    ok(val("amount") == "14" and p.locator("#aw-op").is_hidden(), "выбрали холод — прибавки нет")
    cast("Ray of Frost", G1); hit(); p.fill("#aw-n", "9"); p.wait_for_timeout(150)
    ok(val("amount") == "9", "«Луч холода» красному дракону — без прибавки")
    if p.locator("#mm label:has(input[value=transmuted])").count():
        p.click("#mm label:has(input[value=transmuted])"); p.wait_for_timeout(200)
        p.evaluate("() => { const s = document.getElementById('mm_dt'); s.value = 'fire'; s.dispatchEvent(new Event('change', {bubbles: true})); }"); p.wait_for_timeout(250)
        ok(val("amount") == str(9 + C), f"«Преобразованное заклинание»: холод стал огнём — прибавилось: {val('amount')}")
    hero("sorcerer", "draconic", 9, ["Ice Storm"], dragon_ancestor=["silver"])
    cast("Ice Storm", G1)
    parts = p.evaluate("[...document.querySelectorAll('.dmg-part')].map(d => [d.querySelector('label span').textContent, d.querySelector('[name=part_n]').value, d.querySelector('[name=part_dt]').value])")
    ok(parts == [["Выпало на 4к6", "", "холод"], ["Родство со стихией", str(C), "холод"]], f"«Град»: прибавка — холоду, а не дробящему: {parts}")

    # -------------------------------------------------- «Усиленное воплощение»
    m = hero("wizard", "evocation", 10, ["Fireball", "Magic Missile"])
    cast("Magic Missile", G1, G2); act("dart", f"{G1}:1"); act("dart", f"{G1}:1"); act("dart", f"{G2}:1")
    p.fill("#aw-n", "3"); p.wait_for_timeout(150)
    one = 3 + 1 + m["int"]
    ok(p.inner_text("#aw-tot") == str(one) and "каждой стреле" in hint() and (val(f"amt_{G1}"), val(f"amt_{G2}")) == (str(2 * one), str(one)), f"«Волшебная стрела»: бросок один, прибавка каждой стреле: {val(f'amt_{G1}')}, {val(f'amt_{G2}')}")
    shot("evocation")
    was = hp(G1), hp(G2)
    send()
    ok((was[0] - hp(G1), was[1] - hp(G2)) == (2 * one, one), f"так и записалось: {was[0] - hp(G1)}, {was[1] - hp(G2)}")

    # -------------------------------------------------- «Сияющая душа»: одной из целей
    m = hero("warlock", "celestial", 9, ["Fireball", "Guiding Bolt", "Flame Strike", "Burning Hands"])
    C = m["cha"]
    cast("Guiding Bolt", G1); hit(); p.fill("#aw-n", "12"); p.wait_for_timeout(150)
    ok(val("amount") == str(12 + C) and val("one_to") is None, "цель одна — прибавилось сразу")
    cast("Burning Hands", G1, G2, G3); p.fill("#aw-n", "10"); p.wait_for_timeout(200)
    ok(val("amount") == "10" and p.inner_text("#aw-oneh") == f"Кому +{C}" and f"Сияющая душа: +{C} одной цели" in hint() and p.locator("#aw-onet button").count() == 3 and val("one_to") == G1, "целей три — кому, выбирают")
    act("one", G2)
    p.click('label:has(input[name=gs_how][value="0"])'); p.click(f'.aw-row[data-k="{G2}"] .aw-half'); p.click(f'.aw-row[data-k="{G3}"] .aw-half'); p.wait_for_timeout(200)
    got = [t.strip() for t in p.locator(".aw-got:visible").all_inner_texts()]
    ok(got == ["10", str((10 + C) // 2), "5"], f"спаслась — пополам вместе с прибавкой: {got}")
    ok(f"Гоблин 2: ещё {C} (Сияющая душа)" in p.inner_text(".aw-right"), "и строка для лога говорит, кому")
    shot("radiant")
    send()
    ok([200 - hp(k) for k in (G1, G2, G3)] == [10, (10 + C) // 2, 5], f"так и записалось: {[200 - hp(k) for k in (G1, G2, G3)]}")

    # -------------------------------------------------- отметки изобретателя
    m = hero("artificer", "artillerist", 5, ["Fire Bolt", "Cure Wounds"])
    cast("Fire Bolt", G1); hit()
    box = "[data-spadd=arcane_firearm]"
    lab = lambda: p.inner_text("#aw-nl")      # noqa: E731
    ok(seen(box) and p.is_checked(box + " input") and lab() == "Выпало на 2к10+1к8" and not seen(".dmg-part"), f"1к8 — в том же броске, отметка стоит: {lab()}")
    shot("firearm")
    p.click(box); p.wait_for_timeout(200)
    ok(lab() == "Выпало на 2к10", "сняли отметку — кости нет"); p.click(box); p.wait_for_timeout(200)
    cast("Fire Bolt", G1); p.click("#atk-manual"); act("man", "crit"); p.wait_for_timeout(200)
    ok(lab() == "Выпало на 4к10+2к8", f"крит: и эта кость вдвое: {lab()}")
    cast("Scorching Ray", G1, G2); act("dart", f"{G1}:1"); act("dart", f"{G1}:1"); act("dart", f"{G2}:1")
    ok("4к6+1к8" in per(G1) and "1к8" not in per(G2), f"лучи: 1к8 — одному: {per(G1)}; {per(G2)}")
    cast("Cure Wounds", EL); ok(not seen(box), "к лечению это умение не относится")
    m = hero("artificer", "alchemist", 5, ["Fire Bolt", "Cure Wounds"])
    cast("Cure Wounds", EL); p.fill("#aw-n", "5"); p.wait_for_timeout(150)
    ok(val("amount") == str(5 + 2 * m["int"]) and seen("[data-spadd=alchemical_savant_heal]") and not seen("[data-spadd=alchemical_savant]"), f"«Учёный алхимик», лечение: модификатор и ещё раз Интеллект: {val('amount')}")
    shot("alchemist")
    p.click("[data-spadd=alchemical_savant_heal]"); p.wait_for_timeout(200)
    ok(val("amount") == str(5 + m["int"]), "без инструментов — только модификатор")
    cast("Fire Bolt", G1); hit(); p.fill("#aw-n", "9"); p.wait_for_timeout(150)
    ok(val("amount") == str(9 + m["int"]), "и к урону огнём")

    # -------------------------------------------------- «Спиритическая фокусировка» и «Поборник жизни»
    m = hero("bard", "spirits", 6, ["Healing Word", "Shatter"])
    cast("Healing Word", EL)
    ok(p.inner_text("#aw-nl") == "Выпало на 1к4+1к6", f"лечение: ещё 1к6 в том же броске: {p.inner_text('#aw-nl')}")
    shot("spirits")
    cast("Shatter", G1, G2); ok(lab() == "Выпало на 3к8+1к6", f"урон: {lab()}")
    m = hero("cleric", "life", 17, ["Cure Wounds", "Mass Cure Wounds", "Heal", "Mass Heal", "Sacred Flame"])
    cast("Mass Cure Wounds", EL, ME); p.fill("#aw-n", "14"); p.wait_for_timeout(150)
    ok(val("amount") == str(14 + m["wis"] + 7), f"«Множественное лечение ран» 5 круга: 14 + МДР + 2 + 5: {val('amount')}")
    shot("life")
    act("slot", "7"); ok(val("amount") == str(14 + m["wis"] + 9), "ячейка 7 круга — прибавка больше")
    cast("Heal", EL); ok(p.input_value("#aw-n") == "78" and "Поборник жизни: +8" in hint(), f"«Полное исцеление»: 70 + 8: {p.input_value('#aw-n')}")
    act("slot", "7"); ok(p.input_value("#aw-n") == "89", f"7 кругом: 80 + 9: {p.input_value('#aw-n')}")
    cast("Mass Heal", EL, ME); num(EL).fill("100"); num(ME).fill("50"); p.wait_for_timeout(200)
    ok((val(f"amt_{EL}"), val(f"amt_{ME}")) == ("111", "61"), f"«Множественное полное исцеление»: каждой доле ещё 2 + 9: {per(EL)}")
    shot("life-mass")
    ok(not errors, f"ошибок на странице нет: {errors}")
    b.close()
srv.shutdown()
print("ALL OK")
