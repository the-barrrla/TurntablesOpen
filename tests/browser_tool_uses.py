"""Инструменты в настоящем браузере: лист на планшете, окно инструмента и бросок, карандаш Мастера, просьба о броске,
еда повара в «Привале», ремесло после долгого отдыха, справочник и ширма. Ровность рядов, чистая консоль, тайная Сл не приходит.
Запускается отдельно: python tests/browser_tool_uses.py [папка для снимков]. TLU_PART=1 (лист и Мастер) и TLU_PART=2 (отдых)
с разными TLU_PORT — две половины разом."""
import json
import logging
import os
import sys
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PART, PORT = os.environ.get("TLU_PART", ""), int(os.environ.get("TLU_PORT", 5281))
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, OUT = f"http://127.0.0.1:{PORT}", sys.argv[1] if len(sys.argv) > 1 else ""
gm, cid = client("gm", admin=True, create=False), seed.cid
hero = {n: q("SELECT id FROM characters WHERE name = ?", (n,))[0]["id"] for n in ("Торин", "Элара")}
AB = {"str": 14, "dex": 16, "con": 14, "int": 14, "wis": 14, "cha": 8}
errors, heard, uneven = [], [], []
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET players_act = 1, rulings_mode = '' WHERE id = ?", (cid,))


def sheet(name, cls, tools, **kw):
    d = A.clean_character_data({"race": "human", "class": cls, "level": 5, "abilities_base": AB, "abilities_extra": {}, "proficiency_version": 1,
                                "proficiency_ids": ["tool:" + t for t in tools], **kw})
    x("UPDATE characters SET data = ? WHERE id = ?", (json.dumps(d, ensure_ascii=False), hero[name]))
    with A.app.test_request_context():
        ch, st = A.get_character(hero[name]), A.load_char_state(hero[name])
        st["hp"], st["coins"] = A.char_ctx(ch).hp_max - 25, {"gp": 60}
        A.save_char_state(hero[name], st)
        A.get_db().commit()


def stuff(name, what, n):
    """Вещь справочника в сумку, как от Мастера."""
    with A.app.test_request_context():
        nm, k, _, w, d = A.inventory.clean_item(A.MultiDict(A.inventory.catalog_form(what)))
    x("INSERT INTO items (owner_kind, owner_id, name, kind, qty, weight, data, sort, created_at) VALUES ('pc', ?, ?, ?, ?, ?, ?, 99, '')", (hero[name], nm, k, n, w, json.dumps(d, ensure_ascii=False)))
    with A.app.test_request_context():
        A.bump(cid)
        A.get_db().commit()


sheet("Торин", "rogue", ["thieves-tools", "cooks-utensils", "masons-tools", "disguise-kit", "lute"], skills=["investigation", "perception", "deception", "stealth"], expertise=["tool:thieves-tools", "investigation"])
sheet("Элара", "wizard", ["alchemists-supplies", "woodcarvers-tools", "calligraphers-supplies"], skills=["arcana", "investigation"])
ROWS = """s => { const out = [], box = document.querySelector(s);
  for (const f of box.querySelectorAll('.ctl-row, .tlw-line, .tlu-abs, .tlw-tiles, .tlw-opts, .rq-ask-tabs')) { if (!f.offsetParent) continue;
    const c = [...f.querySelectorAll('input:not([type=checkbox]):not([type=hidden]):not([type=radio]), .ps-btn, button:not(.ps-btn), .rq-ask-tabs label')].filter(e => e.offsetParent && e.getBoundingClientRect().height > 4)
      .map(e => { const r = e.getBoundingClientRect(); return {n: (e.name || e.textContent.trim()).slice(0, 24), t: r.top, h: r.height}; });
    const g = []; for (const e of c) { const k = g.find(k => Math.abs(k[0].t + k[0].h / 2 - e.t - e.h / 2) < Math.max(k[0].h, e.h) / 2); if (k) k.push(e); else g.push([e]); }
    for (const k of g) { const h = k.map(e => e.h), t = k.map(e => e.t); if (Math.max(...h) - Math.min(...h) > 1 || Math.max(...t) - Math.min(...t) > 1) out.push(f.className + ': ' + k.map(e => e.n + ' ' + e.t.toFixed(1) + '+' + e.h.toFixed(1)).join(' | ')); } }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push('прокрутка вбок ' + (document.documentElement.scrollWidth - innerWidth));
  if (box.scrollWidth > box.clientWidth + 1) out.push('окно шире себя ' + (box.scrollWidth - box.clientWidth));
  for (const b of box.querySelectorAll('[class^=tl]')) if (b.offsetParent && b.scrollWidth > b.clientWidth + 1 && !/inline$/.test(getComputedStyle(b).display)) out.push('не влезло: ' + b.className + ' ' + b.textContent.trim().slice(0, 40));
  return out; }"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")

    def tab(user, w, h):
        p = b.new_context(viewport={"width": w, "height": h}, has_touch=user != "gm", reduced_motion="reduce", service_workers="block").new_page()
        p.set_default_timeout(15000)
        p.on("pageerror", lambda e: errors.append(f"{user}: {e}"))
        p.on("console", lambda m: errors.append(f"{user}: {m.text}") if m.type == "error" else None)
        if user != "gm":
            def spy(r):
                if "/tools/" in r.url or r.url.endswith("/live") or "/character/" in r.url:
                    try:
                        t = r.text()
                    except Exception:  # noqa: BLE001
                        return
                    if "json" in r.headers.get("content-type", ""):
                        t = json.dumps(json.loads(t), ensure_ascii=False)
                    heard.extend((user, r.url) for w_ in ('"dc": 37', "<b>37</b>", "Сл 37") if w_ in t)
            p.on("response", spy)
        p.goto(BASE + "/login")
        p.fill("input[name=username]", user)
        p.fill("input[name=password]", "secret12")
        p.press("input[name=password]", "Enter")
        p.wait_for_load_state("load")
        p.wait_for_timeout(600)
        p.evaluate("document.querySelectorAll('dialog[open]').forEach(d => d.close())")          # приветствие новичка
        return p

    def shot(p, name, el=None):
        if OUT:
            p.wait_for_timeout(250)
            p.evaluate("document.querySelectorAll('#toasts > *').forEach(e => e.remove())")
            tag = p.add_style_tag(content=".topbar { position: static !important; } .fab, [class*=fab] { visibility: hidden; }") if el else None
            (p.locator(el).first if el else p).screenshot(path=os.path.join(OUT, name + ".png"))
            if tag:
                tag.evaluate("e => e.remove()")

    def even(p, sel, where):
        uneven.extend(f"{where}: {x_}" for x_ in p.evaluate(ROWS, sel))

    def pick(p, sel, v):
        p.locator(sel).evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})); }", v)

    m = tab("gm", 1440, 900)
    if PART != "2":
        p1 = tab("pl", 1180, 820)
        p1.goto(f"{BASE}/character/{hero['Торин']}")
        card = p1.locator(".card", has=p1.locator(".tlu-chips"))
        ok(card.locator(".tlu-chip").count() == 5 and card.locator("dt", has_text="Ремесленные").count() == 0, "пять инструментов кнопками, второй раз не повторяются")
        card.scroll_into_view_if_needed()
        shot(p1, "sheet", ".card:has(.tlu-chips)")
        p1.click("[data-tool=thieves-tools]")
        p1.wait_for_selector(".tlu-dlg[open]")
        even(p1, ".tlu-dlg", "окно, планшет лёжа")
        shot(p1, "card-thieves")
        p1.click("[data-tlu-close]")
        p1.click("[data-tool=masons-tools]")
        p1.wait_for_selector(".tlu-dlg[open] h2:has-text('каменщика')")
        ok(p1.locator(".tlu-ab small").all_inner_texts() == ["СИЛ", "ЛОВ", "ТЕЛ", "ИНТ", "МДР", "ХАР"], "у плиток «Другое дело» подписаны характеристики")
        shot(p1, "card-mason")
        p1.locator(".tlu-deed", has=p1.locator(".tlu-adv")).first.click()
        p1.wait_for_selector("#roll-modal .rq-verdict, #roll-modal .tlu-rdc")
        ok(p1.locator("#roll-modal input[value=adv]").is_checked(), "навык и инструмент: сразу стоит преимущество")
        p1.fill("#roll-modal input[name=d1]", "9")
        p1.fill("#roll-modal input[name=d2]", "12")
        ok("получилось" not in p1.inner_text("#roll-modal .rq-sum") and "не вышло" not in p1.inner_text("#roll-modal .rq-sum") and "обычно" in p1.inner_text("#roll-modal .tlu-rdc").lower(), "Сл обычная, исход сайт не объявляет")
        shot(p1, "roll")
        p1.click("#roll-modal .check-btns .btn >> nth=0")
        p1.wait_for_selector("#roll-modal .roll-msg.ok")
        p1.wait_for_selector("#roll-modal", state="hidden")
        p1.locator("[data-key='sk:investigation']").first.click()
        p1.wait_for_selector("#roll-modal .tlu-aid button")
        p1.click("#roll-modal .tlu-aid button >> nth=0")
        ok(p1.locator("#roll-modal input[value=adv]").is_checked() and p1.input_value("#roll-modal input[name=note]"), "в окне навыка инструмент включает преимущество и пишется в заметку")
        shot(p1, "skill")
        p1.keyboard.press("Escape")
        for w, h, n in ((820, 1180, "stand"), (375, 812, "phone")):
            p1.set_viewport_size({"width": w, "height": h})
            p1.click("[data-tool=disguise-kit]")
            p1.wait_for_selector(".tlu-dlg[open] h2:has-text('грим')")
            even(p1, ".tlu-dlg", f"окно {w}")
            shot(p1, "card-" + n)
            p1.click("[data-tlu-close]")
        p1.set_viewport_size({"width": 1180, "height": 820})

        # ---- карандаш Мастера и тайная Сл
        m.goto(f"{BASE}/character/{hero['Торин']}")
        m.click("[data-tool=cooks-utensils]")
        m.click("[data-tlu-pen='d:taint']")
        f = m.locator("[data-tlu-form='d:taint']")
        f.locator("[name=dc]").fill("37")
        f.locator("label.check", has_text="Сл вижу только я").click()
        even(m, ".tlu-dlg", "карандаш")
        shot(m, "gm-pen")
        f.locator(".btn >> nth=0").click()
        m.wait_for_selector(".tlu-dlg .brf-pen.is-changed")
        m.click("[data-tlu-pen=own]")
        f = m.locator("[data-tlu-form=own]")
        f.locator("[name=name]").fill("Сварить похлёбку для тролля")
        f.locator("[name=dc]").fill("18")
        f.locator(".btn >> nth=0").click()
        m.wait_for_selector(".tlu-deed:has-text('тролля')")
        shot(m, "gm-card")
        m.click("[data-tlu-close]")
        p1.click("[data-tool=cooks-utensils]")
        p1.wait_for_selector(".tlu-deed:has-text('тролля')")
        ok("Сл знает Мастер" in p1.inner_text(".tlu-dlg"), "игрок видит дело без Сл")
        shot(p1, "card-cook")
        p1.click("[data-tlu-close]")

        # ---- просьба
        m.goto(f"{BASE}/campaign/{cid}/rolls")
        m.click(".rq-ask-tabs label:has-text('Инструмент')")
        m.fill("[data-tla-q]", "замок")
        m.wait_for_selector(".tla-hit")
        shot(m, "ask-find")
        m.click(".tla-hit >> nth=0")
        hard = m.locator("[data-tla-hard]")
        ok([t.split()[-1] for t in hard.all_inner_texts()] == ["10", "15", "20"] and m.input_value(".tla [name=dc]") == "15" and hard.nth(1).get_attribute("aria-pressed") == "true", "стоит обычная Сл замка")
        hard.nth(2).click()
        ok(m.input_value(".tla [name=dc]") == "20" and hard.nth(2).get_attribute("aria-pressed") == "true", "«Труднее» — на 5 больше")
        shot(m, "ask-hard", ".rq-panel")
        m.fill(".tla [name=dc]", "16")
        ok(m.locator("[data-tla-hard][aria-pressed=true]").count() == 0, "своё число: ни одна кнопка не отмечена")
        first = m.locator(".tla .fear-hero").first
        ok("Торин" in first.inner_text() and first.locator("input").is_checked() and not m.locator(".tla .fear-hero >> nth=1").locator("input").is_checked(), "владеющий первым и отмечен")
        even(m, ".rq-panel", "просьба")
        shot(m, "ask", ".rq-panel")
        m.click(".tla .rq-ask-btn")
        m.wait_for_load_state("load")
        p1.wait_for_selector("#roll-request:not([hidden]), .rq-card:has-text('Мастер просит бросок')", timeout=20000)
        ok("вскрыть замок" in p1.inner_text(".rq-card:has-text('Мастер просит бросок')"), "у игрока окно с делом")
        shot(p1, "ask-player")
        p1.fill("input[name=die1]", "11")
        with p1.expect_response(lambda r: r.request.method == "POST"):
            p1.click(".rq-send")
        m.goto(f"{BASE}/campaign/{cid}/rolls")
        ok(m.locator("#live-root").get_by_text("20", exact=True).count() >= 1, "Мастер видит итог: 11 + 9")
        m.locator("#live-root, #roll-results").first.scroll_into_view_if_needed()
        m.evaluate("document.querySelector('#live-root').scrollIntoView()")
        shot(m, "ask-result")

        # ---- справочник, ширма, печать
        m.goto(f"{BASE}/ref/tools/thieves-tools")
        m.wait_for_selector(".tlu-card")
        shot(m, "ref")
        m.goto(f"{BASE}/ref/rules/tools")
        shot(m, "screen")
        even(m, "body", "ширма")
        p1.goto(f"{BASE}/character/{hero['Торин']}/print")
        p1.wait_for_timeout(1200)
        t = p1.locator(".sl-h", has_text="Инструменты").first
        ok(t.count() == 1, "в печати есть блок инструментов")
        t.scroll_into_view_if_needed()
        shot(p1, "print")

    if PART != "1":
        p1, p2 = tab("pl", 1180, 820), tab("pl2", 820, 1180)
        x("DELETE FROM items WHERE name LIKE 'Рацион%'")
        x("DELETE FROM loot")
        gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "short", "pc": [str(v) for v in hero.values()]})
        rid = q("SELECT MAX(id) i FROM rests")[0]["i"]
        p1.wait_for_selector(".nxw-form .tlw-tile", timeout=20000)
        p1.wait_for_timeout(4200)
        shot(p1, "rest-short")
        p2.wait_for_selector(".nxw-form .tlw-tile", timeout=20000)
        p2.fill("#nxw-d", "4")
        p2.click(".nxc-go")
        p2.wait_for_selector(".nxw-die")
        p1.click(".tlw-tile:has-text('Горячая еда')")
        ok(p1.locator("[data-tlw-go]").is_disabled() and "еды не хватает" in p1.inner_text(".tlw-need"), "без припасов готовить не из чего")
        shot(p1, "rest-nofood")
        stuff("Элара", "Рационы (1 день)", 3)
        p1.wait_for_selector(".tlw-need:has-text('Рационы')", timeout=20000)
        ok(p1.locator("[data-tlw-go]").is_enabled(), "еда появилась — кнопка ожила сама")
        shot(p1, "rest-food")
        even(p1, ".nxw-form", "привал")
        p1.click("[data-tlw-go]")
        p1.wait_for_selector(".tlw-done")
        p2.wait_for_selector(".tlw-meal", timeout=20000)
        shot(p2, "rest-meal")
        p2.click(".tlw-tile >> nth=0")
        even(p2, ".nxw-form", "привал стоя")
        p1.fill("#nxw-d", "5")
        p1.click(".nxc-go")
        p1.wait_for_function("document.querySelectorAll('.nxw-die').length === 2")
        shot(p1, "rest-cooked")
        p1.goto(f"{BASE}/rest/{rid}/{hero['Торин']}")
        ok("Горячая еда" in p1.inner_text("main"), "обычное окно отдыха знает о еде")
        shot(p1, "rest-page")
        p2.goto(f"{BASE}/rest/{rid}/{hero['Элара']}")
        p2.wait_for_selector("[data-tool-work] .tlw")
        even(p2, "main", "окно отдыха")
        shot(p2, "rest-page-work")
        gm.post(f"/rest/{rid}/close", data={"csrf_token": gm.t})
        gm.post(f"/campaign/{cid}/rest", data={"csrf_token": gm.t, "kind": "long", "pc": [str(v) for v in hero.values()], "night": "calm"})
        for p in (p1, p2):
            p.goto(f"{BASE}/campaign/{cid}/party")
        row = p2.locator(".rsm-todo[data-row=toolwork]")
        row.wait_for(timeout=40000)
        row.locator("[data-fold]").click()
        row.locator(".tlw-tile:has-text('Алхимия')").click()
        ok(row.locator("[data-tlw-go]").is_disabled() and row.locator(".tlw-opt:disabled").count() == 6, "без сырья варить не из чего")
        row.scroll_into_view_if_needed()
        even(p2, ".rsm", "утро без сырья")
        shot(p2, "day-none")
        stuff("Элара", "Алхимическое сырьё", 30)
        stuff("Элара", "Древесина для стрел", 12)
        row.locator(".tlw-need:has-text('на 30 зм')").wait_for(timeout=20000)
        row.locator(".tlw-opt:has-text('огонь')").click()
        row.scroll_into_view_if_needed()
        even(p2, ".rsm", "утро стоя")
        shot(p2, "day")
        row.locator("[data-tlw-go]").click()
        p2.wait_for_function("document.querySelector('.rsm-todo[data-row=toolwork]').innerText.includes('сырья на 25 зм')")
        shot(p2, "day-done")
        ok(q("SELECT 1 FROM items WHERE owner_id = ? AND name = 'Алхимический огонь'", (hero["Элара"],)), "огонь в сумке")
        ok(q("SELECT qty FROM items WHERE owner_id = ? AND name = 'Алхимическое сырьё'", (hero["Элара"],))[0]["qty"] == 5, "ушло сырья на 25 зм")
        p2.get_by_role("button", name="В путь").click()
        p2.wait_for_timeout(1200)
        p2.goto(f"{BASE}/character/{hero['Элара']}")
        it = p2.get_by_text("Алхимическое сырьё").first
        it.scroll_into_view_if_needed()
        shot(p2, "bag")
    b.close()

print("\n".join(uneven))
ok(not uneven, "ряды ровные, ничего не вылезает")
ok(not heard, f"тайная Сл игроку не приходит: {heard[:3]}")
ok(not errors, f"консоль чистая: {errors[:5]}")
print("OK")
