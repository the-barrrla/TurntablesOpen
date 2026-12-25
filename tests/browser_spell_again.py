"""Повтор заклинания под своей концентрацией в окне «Действие»: ячейку не просит, кости — по кругу, которым наложили.
Запускается отдельно: python tests/browser_spell_again.py [папка для снимков]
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


def used():
    with A.app.test_request_context():
        return A.load_char_state(HERO)["slots_used"]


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
    lab = lambda: p.inner_text("#aw-nl")      # noqa: E731

    # -------------------------------------------------- повтор под своей концентрацией: без ячейки, но тем же кругом
    hero("wizard", "evocation", 9, ["Flaming Sphere", "Fireball", "Vampiric Touch"])
    cast("Flaming Sphere", G1); act("slot", "4"); p.fill("#aw-n", "13"); p.wait_for_timeout(150)
    ok(lab() == "Выпало на 4к6", f"наложили 4 кругом: {lab()}")
    p.click('label:has(input[name=gs_how][value="0"])'); p.wait_for_timeout(150)
    send()
    x("UPDATE combatants SET econ='{}' WHERE kind='pc'")
    cast("Flaming Sphere", G1, G2)
    ok(lab() == "Выпало на 4к6" and not seen("#aw-slot-row") and not seen("#cast-way-field") and val("slot") == "", f"следующий ход: ячейку не просит, кости те же: {lab()}")
    ok("(4 круг): повтор без ячейки" in p.inner_text(".aw-main"), "и говорит, каким кругом держите")
    p.click('label:has(input[name=gs_how][value="0"])'); p.fill("#aw-n", "15"); p.wait_for_timeout(200)
    ok("Спишется" not in p.inner_text(".aw-right"), "ничего не спишется")
    shot("again")
    send()
    ok((hp(G1), hp(G2)) == (185, 185) and used() == {"4": 1}, f"записалось, ячейка ушла одна: {hp(G1)}, {hp(G2)}, {used()}")
    cast("Fireball", G1); ok(lab() == "Выпало на 8к6" and val("slot") == "3" and seen("#aw-slot-row"), "другое заклинание — со своей ячейкой")
    cast("Vampiric Touch", G1); act("slot", "5"); hit(); p.fill("#aw-n", "17"); p.wait_for_timeout(150); send()
    x("UPDATE combatants SET econ='{}' WHERE kind='pc'")
    cast("Vampiric Touch", G1); hit()
    ok(lab() == "Выпало на 5к6", f"«Прикосновение вампира» на следующем ходу: {lab()}")
    ok(p.inner_text("#spell-auto-hint").lower().count("повтор") == 1, f"о повторе — один раз: {p.inner_text('#spell-auto-hint')}")
    shot("again-touch")
    ok(not errors, f"ошибок на странице нет: {errors}")
    b.close()
srv.shutdown()
print("ALL OK")
