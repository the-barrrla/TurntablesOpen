"""«Знамение» прорицателя в окнах бросков, как его видят за столом (turntables/portents.py, static/roll-extras.js): проверка с листа, атака
с помехой, враг у Мастера, таблица спасбросков, спасброски рядом с полем, число на союзника — и кнопка сама появляется в его открытом окне.
Запускается отдельно: python tests/browser_portent.py [папка для снимков]
"""
import json
import logging
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401
from turntables import tracker as T

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{srv.server_port}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, pl, pl2 = client("gm", admin=True, create=False), client("pl", create=False), client("pl2", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin, elara = [q("SELECT id FROM characters WHERE name=?", (n,))[0]["id"] for n in ("Торин", "Элара")]
d = json.loads(q("SELECT data FROM characters WHERE id=?", (elara,))[0]["data"])
d.update({"class": "wizard", "subclass": "divination", "level": 14, "choices": {}})
x("UPDATE characters SET data=? WHERE id=?", (json.dumps(d, ensure_ascii=False), elara))
HE, HT = f"pc:{elara}", f"pc:{torin}"
state_ = lambda ch: T.normalize(json.loads(q("SELECT data FROM character_state WHERE character_id=?", (ch,))[0]["data"]))      # noqa: E731
cnt = lambda: len([1 for _, used in state_(elara)["daily"]["portent"] if not used])      # noqa: E731


def numbers(*vals, cond=""):
    with A.app.test_request_context():
        st = A.load_char_state(elara)
        T.daily_set(st, "portent", list(vals))
        st["resources"] = [r for r in st["resources"] if r.get("key") != "portent"] + [{"key": "portent", "name": "Знамение (к20)", "cur": len(vals), "max": 3, "reset": "long"}]
        st["conditions"] = []
        if cond:
            T.add_condition(st, A.char_ctx(A.get_character(elara)), cond, None, None, [], None)
        A.save_char_state(elara, st)
        A.get_db().commit()


numbers(18, 3, 7)
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
gm.post(f"/campaign/{cid}/players-act", data={"csrf_token": gm.t})
sword = x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, 'Боевой посох', 'weapon', 1, 4, ?, 0, '')",
          (elara, json.dumps({"equipped": True, "srd": "quarterstaff", "damage": "1к6", "dtype": "дробящий", "props": ["versatile"], "versatile": "1к8"}, ensure_ascii=False)))
errors = []
flat = lambda loc: [" ".join(t.split()) for t in loc.all_inner_texts()]      # noqa: E731

with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")

    def enter(user, w, h, touch=True):
        c = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.5, reduced_motion="reduce", has_touch=touch, service_workers="block")
        p = c.new_page()
        p.set_default_timeout(5000)
        p.on("pageerror", lambda e: errors.append(str(e)) if "ViewTransition" not in str(e) else None)
        p.goto(BASE + "/login"); p.fill("[name=username]", user); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter"); p.wait_for_load_state("load")
        return p

    def shot(p, name, sel=None):
        if OUT:
            p.evaluate("document.querySelectorAll('.flash, .toast').forEach(e => e.remove())")
            (p.locator(sel).first if sel else p).screenshot(path=f"{OUT}/{name}.png")

    two, one, boss = enter("pl2", 1180, 820), enter("pl", 820, 1180), enter("gm", 1440, 900, False)

    # ---------------- проверка с листа героя
    two.goto(f"{BASE}/character/{elara}")
    two.evaluate("k => document.querySelector(`[data-chk][data-key='${k}']`).click()", "sk:arcana")
    two.wait_for_selector(".chk-card .rx-omen")
    ok(flat(two.locator(".chk-card .rx-omen")) == ["18", "3", "7"] and "Знамение, вместо броска" in two.inner_text(".chk-card .rx-omens"), "В окне проверки — все три числа")
    two.click(".chk-card .chk-mode label:has(input[value=dis])")
    two.wait_for_timeout(350); shot(two, "1-check-tablet")
    two.click(".rx-omen[data-v='18']"); two.wait_for_selector(".rx-applied li")
    ok(two.input_value(".chk-card [name=d1]") == "18" and two.locator(".chk-card [name=d1]").get_attribute("readonly") is not None, "18 встало в к20, поле заперто")
    ok(not two.locator(".chk-card .chk-mode").is_visible() and not two.locator(".chk-card [name=d2]").is_visible() and not two.locator(".rx-omen").count(), "Помеха и вторая кость ушли, второе число не предлагается")
    shot(two, "2-check-taken")
    ok("18" in two.inner_text(".chk-card .rq-sum") and cnt() == 2, two.inner_text(".chk-card .rq-sum"))
    two.click(".chk-card button:has-text('Записать')"); two.wait_for_selector(".roll-msg.ok")
    ok("к20: 18" in two.inner_text(".roll-msg"), two.inner_text(".roll-msg"))

    # ---------------- бой: атака прорицателя с помехой
    gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara], "enemies": json.dumps([{"enemy_pick": "Гоблин", "enemy_count": "3", "hp_mode": "std"}])})
    g1, g2, g3 = [r["id"] for r in q("SELECT id FROM combatants WHERE kind='enemy' ORDER BY id")]
    x("UPDATE combatants SET initiative=20 WHERE kind='pc' AND ref_id=?", (elara,)); x("UPDATE combatants SET initiative=15 WHERE kind='pc' AND ref_id=?", (torin,))
    x("UPDATE combatants SET initiative=5 WHERE kind='enemy'"); x("UPDATE combats SET turn=0, round=1, started_at='2020-01-01 00:00:00'")
    numbers(18, 3, 7, cond="poisoned")
    for page in (two, boss):          # окна «Ваш ход!» — не про это
        page.add_init_script("addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '#check-modal { display: none !important; }'; document.head.append(s); })")
    two.goto(f"{BASE}/campaign/{cid}/action?actor={HE}&type=attack"); two.wait_for_function("document.querySelector('.aw.is-ready')")
    two.click(f'[data-sel="src-weapon"][data-v="{sword}"]')
    two.click(f'.aw-t[data-k="en:{g1}"]'); two.wait_for_selector(".atk-extras .rx-omen")
    ok(two.locator("#atk-d2").is_visible(), "Отравление: помеха, две кости")
    two.click(".atk-extras .rx-omen[data-v='18']"); two.wait_for_selector(".atk-extras .rx-applied li")
    ok(not two.locator("#atk-d2").is_visible() and two.inner_text(".atk-body").count("Знамение: 18") == 1 and "Нажмите «Бросить»" in two.inner_text("#action-form"), "18 встало: сказано один раз, справа — «Нажмите «Бросить»»")
    two.locator("#atk-box").scroll_into_view_if_needed(); shot(two, "3-attack-tablet")
    two.locator('[data-a="pick"][data-v="t"]:visible').first.click(); two.click(f'.aw-t[data-k="en:{g2}"]'); two.wait_for_timeout(700)
    ok(two.input_value("#atk-d1") == "18" and not two.locator("#atk-d2").is_visible() and two.inner_text(".atk-body").count("Знамение: 18") == 1 and cnt() == 2, "Сменили цель — подставленное число осталось")
    two.click("#atk-go"); two.wait_for_selector(".atk-verdict")
    ok("Попадание" in two.inner_text(".atk-verdict"), two.inner_text(".atk-verdict"))

    # ---------------- враг у Мастера
    x("UPDATE combats SET turn=2, round=1")
    boss.goto(f"{BASE}/campaign/{cid}/action?actor=en:{g1}&type=attack"); boss.wait_for_function("document.querySelector('.aw.is-ready')")
    boss.locator('[data-sel="src-monster"]:visible').first.click()
    boss.click(f'.aw-t[data-k="{HT}"]'); boss.wait_for_selector(".atk-extras .rx-omen")
    ok(flat(boss.locator(".atk-extras .rx-omen")) == ["3", "7"] and "Знамение, Элара" in boss.inner_text(".rx-omens"), "Мастеру видно, чьи числа")
    shot(boss, "4-enemy-attack")
    boss.click(".atk-extras .rx-omen[data-v='3']"); boss.wait_for_selector(".atk-extras .rx-applied li"); boss.click("#atk-go"); boss.wait_for_selector(".atk-verdict")
    ok("Промах" in boss.inner_text(".atk-verdict") and "Знамение" in boss.inner_text(".atk-result"), boss.inner_text(".atk-result").replace("\n", " "))

    # ---------------- «Мастер просит бросок» у союзника, прорицатель отдаёт число
    numbers(18, 3, 7)
    x("UPDATE combats SET turn=0, round=2")
    gm.post(f"/campaign/{cid}/rolls", data={"csrf_token": gm.t, "hero": [torin], "check": "skill:athletics", "dc:skill:athletics": "15"})
    one.goto(f"{BASE}/character/{torin}"); one.wait_for_selector("#check-modal .rq-form [name=die1]")
    ok(not one.locator(".rx-omen").count(), "У союзника чужих чисел нет")
    two.goto(f"{BASE}/campaign/{cid}/action?actor={HE}"); two.wait_for_function("document.querySelector('.aw.is-ready')")
    two.click(".aw-tabs label:has(input[value=feature])")
    two.click('[data-sel="src-feature"][data-v="Знамение"]'); two.wait_for_selector("#mech-opt label")
    ok(flat(two.locator("#mech-opt label")) == ["18", "3", "7"], "Варианты умения — числа")
    if not two.locator(f'.aw-t[data-k="{HT}"]:visible').count():
        two.click("[data-a=allies]:visible")
    two.click(f'.aw-t[data-k="{HT}"]'); two.wait_for_timeout(300)
    shot(two, "5-give-tablet")
    two.click("#action-submit"); two.wait_for_timeout(300); two.wait_for_load_state("load")
    one.wait_for_selector("#check-modal .rx-omen", timeout=15000)
    ok(flat(one.locator("#check-modal .rx-omen")) == ["18"] and "Элара" in one.inner_text("#check-modal .rx-omens"), "Кнопка сама появилась в открытом окне союзника")
    shot(one, "6-ally-window")
    one.click("#check-modal .rx-omen"); one.wait_for_selector("#check-modal .rx-applied li"); one.click(".rq-send"); one.wait_for_selector(".roll-done")
    ok(q("SELECT die1, mode FROM roll_request_to ORDER BY request_id DESC LIMIT 1")[0]["die1"] == 18, "Мастеру ушло 18")

    # ---------------- спасброски по области: таблица Мастера и список рядом с полем
    x("UPDATE combats SET turn=1, round=2")
    mid = new_field(gm, cid, publish=True)
    gm.post(f"/map/{mid}/edit", data={"csrf_token": gm.t, "action": "combat", "on": "1"}, headers=FETCH)
    P(pl2, f"/campaign/{cid}/action", actor=HE, type="feature", src_sel="src-feature=Импровизация", desc="Огненный шар", econ="action", effect="damage", amount="28", dtype="огонь",
      target=[f"en:{g1}", f"en:{g2}", f"en:{g3}", HT], gs_on="1", gs_ab="dex", gs_dc="15", gs_half="1")
    boss.goto(f"{BASE}/campaign/{cid}/party"); boss.wait_for_selector(".gs-omen")
    boss.locator(".gs-card").scroll_into_view_if_needed(); shot(boss, "7-saves-table", ".gs-card")
    n = boss.locator(".gs-omen").count()
    ok(n == 8, f"У каждой цели — два оставшихся числа: {n}")
    boss.click(".gs-omen >> nth=0"); boss.wait_for_function("n => document.querySelectorAll('.gs-omen').length < n", arg=n)
    ok("Знамение" in boss.inner_text(".gs-table"), "Число записано в строке")
    boss.goto(f"{BASE}/campaign/{cid}/map?f={mid}"); boss.wait_for_selector(".vg-omens")
    shot(boss, "8-saves-field")
    x("UPDATE combats SET turn=2, round=2")
    left_ = cnt(); boss.click(".vg-omens button >> nth=0"); boss.wait_for_timeout(900)
    ok(cnt() == left_ - 1, "Рядом с полем число тоже подставляется")
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
