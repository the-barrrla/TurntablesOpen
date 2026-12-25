"""Последние книжные умения подклассов в окнах, как их видят за столом: «Хранитель душ» и безделушка души, когда рядом погиб враг,
кость Вдохновения с частицей, облако спор и тотем в окне «Действие», элементали в «Диком облике», «Контратака убийцы».
Запускается отдельно: python tests/browser_subclass_last.py [папка для снимков]
"""
import logging
import sys
import threading

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
with open(__file__.replace("browser_", "test_"), encoding="utf-8") as f_:          # помощники и бой — те же, что у проверки без браузера
    exec(compile(f_.read().split("# ------------------------------------------------------------------ варвар")[0], "test_subclass_last.py", "exec"))

from playwright.sync_api import sync_playwright  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, errors = f"http://127.0.0.1:{srv.server_port}", []
flat = lambda loc: [" ".join(t.split()) for t in loc.all_inner_texts()]      # noqa: E731


def kill(key):
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": HE, "type": "custom", "desc": "Удар", "econ": "free", "effect": "damage", "amount": "200",
                                             "dtype": "дробящий", "target": [key]})


def wipe():
    for t in ("reaction_asks", "group_saves"):
        x(f"UPDATE {t} SET status='applied' WHERE status IN ('open', 'wait')")
    x("UPDATE combatants SET state='{}', hp=hp_max, defeated='', econ='{}' WHERE kind='enemy'")
    fresh()


with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")

    def enter(user, w, h, touch=True):
        c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.5, reduced_motion="reduce", has_touch=touch, service_workers="block")
        p = c.new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
        p.goto(BASE + "/login"); p.fill("[name=username]", user); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter"); p.wait_for_load_state("load")
        return p

    def shot(p, name, sel=None):
        if OUT:
            p.evaluate("document.querySelectorAll('.flash, .toast').forEach(e => e.remove())"); p.wait_for_timeout(350)
            (p.locator(sel).first if sel else p).screenshot(path=f"{OUT}/{name}.png")

    def fits(p):
        return p.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def quiet(p):          # окно «Ваш ход!» — не про это
        p.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '#check-modal { display: none !important; }'; document.head.append(s); })")

    def feature(p, who, name):
        p.goto(f"{BASE}/campaign/{cid}/action?actor={who}"); p.wait_for_function("document.querySelector('.aw.is-ready')")
        p.click(".aw-tabs label:has(input[value=feature])")
        p.click(f'[data-sel="src-feature"][data-v="{name}"]')

    tab, tall, phone = enter("pl", 1180, 820), enter("pl", 820, 1180), enter("pl", 375, 780)
    two = enter("pl2", 1180, 820)

    # ---------------- «Хранитель душ»: рядом погиб враг
    become(torin, "cleric", "grave", 17); become(elara, "fighter", "champion", 5)
    set_st(torin, hp=60); set_st(elara, hp=5); turn_of(HE)
    x("UPDATE combats SET auto_defeat=1")
    tab.goto(f"{BASE}/character/{torin}")
    kill(O1)
    for p, name in ((tab, "1-souls-tablet"), (phone, "1-souls-phone")):
        p.goto(f"{BASE}/character/{torin}"); p.wait_for_selector("#check-modal .react-card")
        ok("Хранитель душ" in p.inner_text(".react-card h2") and "умение" in p.inner_text(".react-card .rq-eyebrow").lower() and "враг погиб" in p.inner_text(".react-card"), " ".join(p.inner_text(".react-card").split())[:220])
        ok(fits(p), "окно по ширине помещается"); shot(p, name)
    tab.click(".react-card button:has-text('Элара')"); tab.wait_for_timeout(900)
    ok(st(elara)["hp"] == 12, f"нажали на союзника — хиты 5 → {st(elara)['hp']}")

    # ---------------- «Частица души усопшего»
    wipe(); become(torin, "rogue", "phantom", 17)
    kill(O2)
    tab.goto(f"{BASE}/character/{torin}"); tab.wait_for_selector("#check-modal .react-card")
    ok("Использовать реакцию?" in tab.inner_text(".react-card h2") and "Частица души" in tab.inner_text(".react-card"), " ".join(tab.inner_text(".react-card").split())[:220])
    shot(tab, "2-trinket-tablet")

    # ---------------- «Контратака убийцы»: спасбросок заставила сделать добыча
    wipe(); become(torin, "ranger", "monster_slayer", 15); turn_of(HT)
    act(pl, HT, "slayers_prey", target=[O2]); fresh()
    gm.post(f"/campaign/{cid}/action", data={"csrf_token": gm.t, "actor": O2, "type": "custom", "desc": "Рёв", "econ": "free", "effect": "none", "target": [HT], "gs_on": "1", "gs_ab": "wis", "gs_dc": "14", "cond": "frightened"})
    tall.goto(f"{BASE}/character/{torin}"); tall.wait_for_selector("#check-modal .rq-form")
    ok("Контратака убийцы" in tall.inner_text("#check-modal"), " ".join(tall.inner_text("#check-modal").split())[:260])
    shot(tall, "3-counter-tablet")

    # ---------------- «Проклятие ведьмовского клинка» и окно атаки
    wipe(); become(torin, "warlock", "hexblade", 5); turn_of(HT)
    quiet(tab); quiet(two)
    act(pl, HT, "hexblade_curse", target=[O1]); fresh()
    tab.goto(f"{BASE}/campaign/{cid}/action?actor={HT}&type=attack"); tab.wait_for_function("document.querySelector('.aw.is-ready')")
    tab.click(f'[data-sel="src-weapon"][data-v="{sword}"]'); tab.click(f'.aw-t[data-k="{O1}"]'); tab.wait_for_selector("#atk-go:visible")
    tab.fill("#atk-d1", "19"); tab.click("#atk-go"); tab.wait_for_selector(".atk-verdict")
    ok("Проклятие" in tab.inner_text("#action-form") and "рит" in tab.inner_text(".atk-verdict"), "по проклятому 19 — крит, прибавка к урону в списке: " + " ".join(tab.inner_text(".atk-verdict").split())[:120])
    tab.locator("#atk-box").scroll_into_view_if_needed(); shot(tab, "4-curse-tablet")

    # ---------------- частица потенциала у кости Вдохновения
    wipe(); become(torin, "bard", "creation", 5); turn_of(HT)
    pl.post(f"/campaign/{cid}/action", data={"csrf_token": pl.t, "actor": HT, "type": "feature", "src_sel": "src-feature=Вдохновение барда", "desc": "Вдохновение барда", "econ": "bonus", "effect": "none", "target": [HE]})
    turn_of(HE)
    item(elara, "Рапира", srd="rapier", damage="1к8", dtype="колющий", props=["finesse"])
    two.goto(f"{BASE}/campaign/{cid}/action?actor={HE}&type=attack"); two.wait_for_function("document.querySelector('.aw.is-ready')")
    two.locator('[data-sel="src-weapon"]:visible').first.click(); two.click(f'.aw-t[data-k="{O2}"]'); two.wait_for_selector(".atk-extras .rx-die")
    two.click(".atk-extras .rx-die"); two.wait_for_selector(".atk-extras .rx-tip")
    ok("спасаются от урона звуком" in two.inner_text(".atk-extras .rx-tip"), two.inner_text(".atk-extras .rx-tip"))
    two.fill(".atk-extras .rx-input input", "6")
    box = lambda s: two.locator(s).bounding_box()      # noqa: E731
    lab, fld, btn = box(".atk-extras .rx-input label"), box(".atk-extras .rx-input input"), box(".atk-extras .rx-ok")
    ok(fld["y"] > lab["y"] + 12 and abs(fld["height"] - btn["height"]) < 1 and abs(fld["y"] - btn["y"]) < 1, f"подпись над полем, поле и кнопка вровень: {fld['height']} и {btn['height']}")
    two.locator("#atk-box").scroll_into_view_if_needed(); shot(two, "5-mote-tablet")
    two.click(".atk-extras .rx-ok"); two.wait_for_selector(".atk-extras .rx-applied li")
    ok(last_gs()["label"] == "Частица потенциала" and last_gs()["rows"][0]["key"] == O2, "просьба о спасброске ушла Мастеру: цель — та, что выбрана в окне")

    # ---------------- друид: споры, тотем, элементали
    wipe(); become(torin, "druid", "spores", 10); turn_of(HT)
    act(pl, HT, "symbiotic"); fresh()
    feature(tab, HT, "Распространение спор"); tab.wait_for_timeout(500)
    ok("Урон облака" in tab.inner_text("#action-form") and "Выпустить споры" in tab.inner_text("#action-form"), "Распространение спор: два варианта — выпустить и урон")
    shot(tab, "6-spores-tablet")
    become(torin, "druid", "shepherd", 10)
    feature(tab, HT, "Тотем духов"); tab.wait_for_selector("#mech-opt label")
    ok(len(tab.locator("#mech-opt label").all()) == 3, f"Тотем духов: {flat(tab.locator('#mech-opt label'))}")
    shot(tab, "7-totem-tablet"); ok(fits(tab), "по ширине помещается")
    quiet(phone); feature(phone, HT, "Тотем духов"); phone.wait_for_timeout(500); shot(phone, "7-totem-phone"); ok(fits(phone), "и на телефоне")
    become(torin, "druid", "moon", 10)
    tab.goto(f"{BASE}/character/{torin}/shape?mode=wild"); tab.wait_for_load_state("load")
    txt = tab.inner_text("main")
    ok(txt.index("Огненный элементаль") < txt.index("Волк") if "Волк" in txt else "Огненный элементаль" in txt, "Дикий облик: элементали в списке")
    shot(tab, "8-elementals-tablet")

    # ---------------- пушка изобретателя
    become(torin, "artificer", "artillerist", 15)
    pl.post(f"/campaign/{cid}/companion/deploy", data={"csrf_token": pl.t, "ch": torin, "key": "eldritch-cannon", "many": "2"})
    feature(tab, HT, "Взрывоопасная пушка"); tab.wait_for_timeout(500); shot(tab, "9-cannon-tablet")
    ok("3к8" in tab.inner_text("#action-form"), "Взорвать пушку: 3к8 подставлено")
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
