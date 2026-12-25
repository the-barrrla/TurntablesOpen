"""«Аура ненависти» в браузере: кнопка «Торин рядом» у врага-скелета (только у Мастера) и добавка к урону в окне «Действие».
Участники — как в browser_auras.py, но Торин — клятвопреступник, а врагов двое: гоблин и скелет.
Запускается отдельно: python tests/browser_aura_hate.py [папка для снимков]"""
import os

_code = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_auras.py"), encoding="utf-8").read().split("\nwith sync_playwright()")[0]
for _a, _b in (("PORT = 5074", "PORT = 5079"), ('"subclass": "devotion"', '"subclass": "oathbreaker"'),
               ('{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}', '{"enemy_pick": "Гоблин", "enemy_count": "1", "hp_mode": "std"}, {"enemy_pick": "Скелет", "enemy_count": "1", "hp_mode": "std"}')):
    assert _code.count(_a) == 1, _a
    _code = _code.replace(_a, _b)
exec(compile(_code, "browser_auras.py", "exec"))
S_ = f"en:{q('SELECT id FROM combatants WHERE name LIKE ?', ('Скелет%',))[0]['id']}"


def swing(p, w):
    """Скелет бьёт Элару мечом: строка ауры после попадания."""
    p.goto(BASE + f"/campaign/{cid}/action?actor={S_}")
    p.wait_for_function("document.querySelector('.aw.is-ready')"); p.wait_for_timeout(400)
    p.add_style_tag(content=".check-modal { display: none !important }")
    p.click('[data-sel="src-monster"][data-v="1"]'); p.wait_for_timeout(200)
    p.click(f'.aw-t[data-k="{E_}"]'); p.wait_for_timeout(400)
    p.fill("#atk-d1", "19"); p.click("#atk-go"); p.wait_for_selector(".atk-verdict"); p.wait_for_timeout(400)
    row = p.locator(".atk-ad:visible", has_text="Аура ненависти").first
    row.wait_for(); show(row)
    return row


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = enter(b, "pl2", 1180, 820)
    p.goto(BASE + f"/campaign/{cid}/party"); p.wait_for_timeout(500)
    ok("Аура ненависти" not in p.content(), "игрок ауру на скелете не видит")
    p.context.close()
    for w, h, t in ((1180, 820, True), (820, 1180, True), (375, 780, True), (1440, 900, False)):
        p = enter(b, "gm", w, h, t)
        row = swing(p, w)
        ok(not row.locator(".atk-addon").is_checked() and "если не дальше 10 фт." in row.inner_text(), f"{w}: рядом ли Торин, неизвестно — строка не отмечена")
        fits(p, f"окно «Действие» {w}")
        p.goto(BASE + f"/campaign/{cid}/party")
        k = f"[data-aura-near][data-who='{S_}']:visible"
        p.locator(k).first.wait_for(); size(p, k, t)
        near(p, S_, "Торин", True); show(p.locator(k).first); shot(p, f"foe-{w}"); fits(p, f"бой {w}")
        row = swing(p, w)
        ok(row.locator(".atk-addon").is_checked() and row.locator(".atk-ad-n").input_value() == "3" and "(Торин) +3" in row.inner_text(), f"{w}: Торин рядом — строка отмечена, 3 вписано")
        shot(p, f"swing-{w}"); fits(p, f"удар {w}")
        if w == 1440:
            p.fill("#aw-n", "4"); p.wait_for_timeout(200); p.click("#action-submit"); p.wait_for_load_state("load"); p.wait_for_timeout(600)
            said = [dict(r) for r in q("SELECT text, gm_only FROM log_entries ORDER BY id DESC LIMIT 6")]
            ok(any("9 урона" in r["text"] for r in said) and any("Аура ненависти" in r["text"] and r["gm_only"] for r in said), f"записано 4 + 2 + 3 = 9: {[r['text'] for r in said]}")
        near_off = post(f"/campaign/{cid}/aura/near", who=S_, owner=str(ids["Торин"]), on="0").status_code
        ok(near_off == 200, f"{w}: снова далеко")
        p.context.close()
    b.close()
ok(not errors, f"ошибок на страницах нет: {errors[:3]}")
print("ALL OK")
