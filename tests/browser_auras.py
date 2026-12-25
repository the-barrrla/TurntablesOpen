"""Ауры в браузере: кнопка «Торин рядом» в трекере и в списке боя, подсказки в окнах спасброска, новые поля части «Аура».
Планшет лёжа и стоя, телефон, большой экран. Запускается отдельно: python tests/browser_auras.py [папка для снимков]"""
import json
import logging
import sys
import threading

OUT = (sys.argv + [""])[1]
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed
from turntables import class_forge as F

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT = 5074
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid = f"http://127.0.0.1:{PORT}", seed.cid
errors = []
gm = client("gm", admin=True, create=False)
ids = {r["name"]: r["id"] for r in q("SELECT id, name FROM characters")}
AB = {"str": 16, "dex": 12, "con": 14, "int": 10, "wis": 12, "cha": 16}
for n, d in (("Торин", {"class": "paladin", "subclass": "devotion", "level": 10}),
             ("Элара", {"class": "wizard", "level": 7, "spell_ids": ["find-familiar", "fly"], "prepared_ids": ["find-familiar", "fly"]})):
    x("UPDATE characters SET data=? WHERE id=?", (json.dumps({"race": "human", "subrace": "standard", "background": "sage", "abilities_base": AB, "choices": {}, **d}), ids[n]))
hand = x("INSERT INTO npcs (campaign_id, name, data, revealed, listed, companion, created_at, updated_at) VALUES (?, 'Рагнар', '{\"ac\": \"14\", \"hp\": \"20\"}', '[\"name\"]', 1, 1, ?, ?)",
         (cid, A.now(), A.now()))
x("UPDATE users SET tutorial_seen=1")
post = lambda url, c=gm, **d: c.post(url, data={"csrf_token": c.t, **d}, headers={"X-Requested-With": "fetch"})          # noqa: E731
post(f"/campaign/{cid}/session/live", action="start", number="1")
post(f"/campaign/{cid}/players-act")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [ids["Торин"], ids["Элара"]], "npc": [hand],
                                         "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}])})
pl2 = client("pl2", create=False)
post(f"/campaign/{cid}/companion/deploy", pl2, ch=ids["Элара"], key="familiar", ref="raven")
gm.post(f"/campaign/{cid}/combat/initiative", data=dict({f"ini_{r['id']}": str(20 - n) for n, r in enumerate(q("SELECT id FROM combatants ORDER BY id"))}, csrf_token=gm.t))
raven, goblin = [q("SELECT id FROM combatants WHERE name LIKE ?", (f"%{n}%",))[0]["id"] for n in ("Ворон", "Гоблин")]
E_, H_, R_ = f"pc:{ids['Элара']}", f"npc:{hand}", f"en:{raven}"


def enter(b, who, w, h, touch=True):
    p = b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch and w < 900, reduced_motion="reduce", service_workers="block").new_page()
    p.set_default_timeout(15000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(BASE + "/login"); p.fill("[name=username]", who); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter")
    p.wait_for_load_state("load")
    return p


def shot(p, name):
    if OUT:
        p.wait_for_timeout(300)
        p.screenshot(path=os.path.join(OUT, name + ".png"))


def show(loc):
    loc.evaluate("e => e.scrollIntoView({block: 'center', behavior: 'instant'})")


def fits(p, what):
    wide = p.evaluate("document.documentElement.scrollWidth - innerWidth")
    ok(wide <= 0, f"{what}: вбок не вылезает ({wide})")


def near(p, key, name, on):
    """Нажать кнопку участника и дождаться, что она сменилась сама, без перезагрузки."""
    k = f"[data-aura-near][data-who='{key}']:visible"
    p.locator(k, has_text=f"{name} {'рядом' if on else 'далеко'}").first.click()
    p.locator(k, has_text=f"{name} {'далеко' if on else 'рядом'}").first.wait_for()


def size(p, sel, touch):
    b = p.locator(sel).first.bounding_box()
    need = p.evaluate("parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--touch')) * (/rem/.test(getComputedStyle(document.documentElement).getPropertyValue('--touch')) ? parseFloat(getComputedStyle(document.documentElement).fontSize) : 1)") if touch else 24
    ok(b["height"] >= need - 1, f"кнопка под палец: {b['height']:.0f} из {need:.0f}")


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    for w, h, t in ((1180, 820, True), (820, 1180, True), (375, 780, True), (1440, 900, False)):
        p = enter(b, "pl2", w, h, t)
        p.goto(BASE + f"/campaign/{cid}/party")
        k = f".mark-list [data-aura-near][data-who='{E_}']:visible"
        p.locator(k).first.wait_for()
        ok(p.locator(f".trk-cond {k}").count() == 1, f"{w}: в трекере одна кнопка на все ауры паладина")
        size(p, k, t); show(p.locator(k).first); shot(p, f"tracker-{w}"); fits(p, f"трекер {w}")
        near(p, E_, "Торин", True)
        ok("если вы не дальше" not in p.locator(".trk-cond .mark-list:visible").first.inner_text(), f"{w}: сказали «рядом» — оговорка ушла")
        show(p.locator(k).first); shot(p, f"tracker-near-{w}")
        near(p, E_, "Торин", False)
        p.context.close()
    for w, h in ((1180, 820), (820, 1180), (1440, 900)):
        p = enter(b, "gm", w, h, w < 1400)
        p.goto(BASE + f"/campaign/{cid}/party")
        k = f".cb-status [data-aura-near][data-who='{R_}']:visible"
        p.locator(k).first.wait_for(); show(p.locator(k).first); shot(p, f"combat-{w}"); fits(p, f"бой {w}")
        near(p, R_, "Торин", True); show(p.locator(k).first); shot(p, f"combat-near-{w}")
        near(p, R_, "Торин", False)
        p.context.close()
    # НПС отряда, ворон и Элара — под аурой; спасбросок по области
    for key in (H_, R_):
        post(f"/campaign/{cid}/aura/near", who=key, owner=str(ids["Торин"]), on="1")
    post(f"/campaign/{cid}/action", actor=f"en:{goblin}", type="spell", desc="Ужас", econ="free", effect="damage", amount="10", dtype="психическая энергия", gs_on="1", gs_ab="wis",
         gs_dc="13", gs_half="1", cond="frightened", target=[E_, H_, R_])
    p = enter(b, "pl2", 1180, 820)
    p.goto(BASE + f"/campaign/{cid}/party")
    win = p.locator(".gs-prompt:visible").first
    win.wait_for()
    text = win.inner_text()
    ok("Аура храбрости (Торин): состояние не действует, если вы не дальше 10 фт." in text and text.count("Аура защиты") == 1 and "Аура защиты (Торин), в 10 фт.: +3" in text,
       f"окно игрока: прибавка — одной кнопкой, про испуг — строкой: {text[:300]}")
    shot(p, "gsave-player"); p.context.close()
    for w, h in ((1180, 820), (820, 1180), (375, 780)):
        p = enter(b, "gm", w, h)
        p.goto(BASE + f"/campaign/{cid}/party")
        row = p.locator(".gs-table tr", has_text="Рагнар").first
        row.wait_for(state="attached")
        p.add_style_tag(content=".check-modal { display: none !important }")
        show(row); shot(p, f"gsave-{w}"); fits(p, f"спасброски {w}")
        ok("? +3" in row.inner_text() and "Аура защиты (Торин) +3" in row.inner_text(), f"{w}: у НПС — «? +3» и откуда")
        p.context.close()
    # форма: новые поля части «Аура»
    kind = {**F.new_class(), "name": "Знаменосец", "main": ["cha"], "hit_die": 10, "saves": ["con", "cha"], "skill_count": 0, "feats": [
        {"lvl": 1, "name": "Боевой клич", "desc": "Рядом с вами легче всем.", "blocks": [{"t": "aura", "id": "b1", "who": "ally", "ft": 10, "conds": ["frightened"], "resist": ["spell"], "speed": 5}]}]}
    with A.app.app_context():
        rid = F.save(A.get_db(), "class", F.clean("class", kind)[0], "ready")
    for w, h in ((1180, 820), (375, 780)):
        p = enter(b, "gm", w, h)
        p.goto(BASE + f"/ref/forge/{rid}"); p.wait_for_selector(".hb-adds")
        p.locator(".forge-ft > summary", has_text="Боевой клич").first.click(); p.wait_for_timeout(300)
        box = p.locator(".forge-ft[open] .forge-block").first
        ok(all(s in box.inner_text() for s in ("Иммунитет к состояниям", "К скорости")) and "урон заклинаний" in box.inner_html(), f"форма {w}: новые поля на месте")
        show(box); shot(p, f"forge-{w}"); fits(p, f"форма {w}")
        p.context.close()
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
