"""Метамагия в окне «Действие» в настоящем браузере: плашки под заклинанием, один вариант, «Ускоренное» — бонусным действием,
«Непреодолимое» спрашивает цель, «Преобразованное» — вид урона; на телефоне ничего не вылезает.
Запускается отдельно: python tests/browser_metamagic.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
threading.Thread(target=make_server("127.0.0.1", 5047, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = "http://127.0.0.1:5047", sys.argv[1] if len(sys.argv) > 1 else ""
gm, pl2 = client("gm", admin=True, create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
SP = ["fireball", "haste", "fire-bolt", "hold-person", "mage-armor"]
d.update({"race": "human", "subrace": "standard", "class": "sorcerer", "subclass": "wild", "level": 17, "abilities_base": {"str": 8, "dex": 14, "con": 14, "int": 10, "wis": 12, "cha": 16},
          "feats": ["metamagic_adept"], "spell_ids": SP, "prepared_ids": SP,
          "choices": {"metamagic": ["quickened", "heightened", "empowered", "transmuted", "careful", "twinned"]}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"}])})
rows = q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")
x("UPDATE combatants SET initiative=20 WHERE kind='pc' AND ref_id=?", (elara,))
x("UPDATE combatants SET initiative=1 WHERE NOT (kind='pc' AND ref_id=?)", (elara,))
errors = []
STATE = """(() => { const f = document.getElementById('action-form'), vis = (e) => !!e && e.getClientRects().length > 0;
  return {opts: [...document.querySelectorAll('.mm-opt')].filter(vis).map(l => l.textContent.replace(/\\s+/g, ' ').trim()),
          on: [...document.querySelectorAll('.mm-opt input:checked')].map(i => i.value), econ: (f.querySelector('input[name=econ]:checked') || {}).value,
          high: vis(document.getElementById('mm-high-field')) ? document.getElementById('mm_high').value : '', dt: vis(document.getElementById('mm-dt-field')) ? document.getElementById('mm_dt').value : '',
          does: document.getElementById('mm-does').textContent, box: vis(document.getElementById('mm')), over: document.documentElement.scrollWidth - innerWidth}; })()"""

with sync_playwright() as p:
    try:
        b = p.chromium.launch()
    except Exception:
        b = p.chromium.launch(channel="msedge")
    for w, h in ((1440, 1000), (375, 812)):
        ctx = b.new_context(viewport={"width": w, "height": h}, reduced_motion="reduce", device_scale_factor=2 if w < 500 else 1)
        pg = ctx.new_page()
        pg.set_default_timeout(15000)
        pg.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
        pg.goto(BASE + "/login")
        pg.fill("[name=username]", "pl2"); pg.fill("[name=password]", "secret12"); pg.press("[name=password]", "Enter")
        pg.wait_for_load_state("load")
        pg.goto(f"{BASE}/campaign/{cid}/action?actor=pc:{elara}&ty=spell&pick=src-spell%3Dfireball")
        pg.wait_for_selector("#mm", state="visible")
        pg.add_style_tag(content=".check-modal { display: none !important; }")       # окно «Инициатива» и подобные — не про это
        S = lambda: pg.evaluate(STATE)      # noqa: E731
        tap = lambda k: pg.locator(f".mm-opt:has(input[value={k}])").click()      # noqa: E731
        s = S()
        ok(s["opts"] and not any("Удвоенное" in o for o in s["opts"]) and any("Аккуратное" in o for o in s["opts"]), f"{w}: огненный шар — {s['opts']}")
        tap("quickened"); s = S()
        ok(s["on"] == ["quickened"] and s["econ"] == "bonus", f"{w}: «Ускоренное» — бонусным действием")
        for r in rows[:2]:
            pg.evaluate("(k) => { const i = document.querySelector(`input[name=target][value='${k}']`); i.checked = true; i.dispatchEvent(new Event('change', {bubbles: true})); }", f"en:{r['id']}")
        tap("heightened"); s = S()
        ok(s["on"] == ["heightened"] and s["econ"] == "action" and s["high"] == f"en:{rows[0]['id']}", f"{w}: другой вариант снимает прежний, спрашивает, кому помеха: {s}")
        tap("empowered"); s = S()
        ok(sorted(s["on"]) == ["empowered", "heightened"] and "до 3 костей" in s["does"], f"{w}: «Усиленное» остаётся вместе: {s['does']}")
        ok(s["over"] <= 0, f"{w}: ничего не вылезает вбок")
        if OUT:
            pg.locator("#mm").scroll_into_view_if_needed()
            pg.evaluate("document.getElementById('aw-picked').scrollIntoView({block: 'start'}); scrollBy(0, -90)")
            pg.wait_for_timeout(300)
            pg.screenshot(path=f"{OUT}/mm-{w}.png")
        tap("transmuted"); s = S()
        ok(s["dt"] and s["dt"] != "fire", f"{w}: «Преобразованное» предлагает другой вид урона: {s['dt']}")
        if OUT:
            pg.screenshot(path=f"{OUT}/mm-{w}-dt.png")
        ctx.close()
    b.close()
ok(not errors, f"ошибок в консоли нет: {errors}")
print("ALL OK")
