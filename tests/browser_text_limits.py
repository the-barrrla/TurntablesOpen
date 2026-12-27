"""Предупреждение о пределе длины в настоящем браузере (static/limits.js). Запускается отдельно: python tests/browser_text_limits.py.
Порт — LIM_PORT (5262). Со снимками: LIM_SHOTS=<папка>. Вставка — событием страницы: буфер обмена компьютера не трогаем."""
import json
import logging
import os
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from common import *
import seed

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
PORT, SHOTS = int(os.environ.get("LIM_PORT", 5262)), os.environ.get("LIM_SHOTS")
threading.Thread(target=make_server("127.0.0.1", PORT, A.app, threaded=True).serve_forever, daemon=True).start()
BASE, cid, gm, errors = f"http://127.0.0.1:{PORT}", seed.cid, seed.gm, []
nid = q("SELECT id FROM npcs WHERE name = 'Старый мудрец'")[0]["id"]
hero = q("SELECT id FROM characters WHERE name = 'Торин'")[0]["id"]
data = lambda: json.loads(q("SELECT data FROM npcs WHERE id = ?", (nid,))[0]["data"])
SAY = "Говорят, старик помнит город до пожара и знает, кто открыл ворота. "
story = lambda n: (SAY * (n // len(SAY) + 1))[:n]
PASTE = """(el, text) => { el.focus(); const d = new DataTransfer(); d.setData('text/plain', text);
  if (el.dispatchEvent(new ClipboardEvent('paste', {clipboardData: d, bubbles: true, cancelable: true}))) document.execCommand('insertText', false, text); }"""

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1180, "height": 820}, service_workers="block", reduced_motion="reduce", device_scale_factor=2 if SHOTS else 1).new_page()
    p.set_default_timeout(5000)
    p.on("pageerror", lambda e: errors.append(str(e)))
    tip = p.locator(".lim-tip:visible")

    def says(text, msg):
        try:
            p.wait_for_function("t => { const e = document.querySelector('.lim-tip:not([hidden])'); return t ? e && e.textContent.replaceAll('\\u00a0', ' ').includes(t) : !e; }", arg=text, timeout=3000)
        except Exception:
            ok(False, f"{msg}: ждали «{text}», видно «{tip.first.text_content() if tip.count() else ''}»")
        ok(True, msg)

    def shot(name):
        if SHOTS:
            p.screenshot(path=os.path.join(SHOTS, name + ".png"))

    def seen(msg):
        """Подсказку видно целиком: она в окне и её ничего не закрывает."""
        r = p.evaluate("""() => { const e = document.querySelector('.lim-tip:not([hidden])'), r = e.getBoundingClientRect(); e.style.pointerEvents = 'auto';
          const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === e; e.style.pointerEvents = '';
          const btn = [...document.querySelectorAll('.charwin-actions .btn, .charwin-actions button')].some(b => { const k = b.getBoundingClientRect(); return k.width && k.left < r.right && k.right > r.left && k.top < r.bottom && k.bottom > r.top; });
          return {free: !btn, top, in: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, wide: document.documentElement.scrollWidth <= innerWidth}; }""")
        ok(all(r.values()), f"{msg}: подсказка видна целиком, кнопок панели не закрывает, страница вбок не едет {r if not all(r.values()) else ''}")

    p.goto(BASE + "/login")
    p.fill("[name=username]", "gm")
    p.fill("[name=password]", "secret12")
    p.press("[name=password]", "Enter")
    p.wait_for_url(lambda u: "/login" not in u)

    # правка НПС
    p.goto(f"{BASE}/npc/{nid}/edit")
    d = p.locator("textarea[name=description]")
    d.evaluate(PASTE, story(14000))
    says("", "до девяти десятых предела сайт молчит")
    d.evaluate(PASTE, story(14700))
    says("Осталось знаков: 1 300", "ближе к пределу — сколько осталось")
    seen("остаток"); shot("npc-left")
    d.evaluate(PASTE, story(1850))
    says("Не поместилось знаков: 550. Предел — 30 000", "вставили больше, чем входит, — сказано, сколько не вошло")
    ok(len(d.input_value()) == 30000, "в поле ровно предел")
    seen("не поместилось"); shot("npc-lost")
    p.keyboard.press("Backspace")
    says("Осталось знаков: 1", "сократили — предупреждение сменилось остатком")
    p.keyboard.type("аб")
    says("Предел — 30 000", "дописывают сверх предела — сказано про предел")
    # длинный текст поставил сам сайт — форма не уходит
    d.evaluate("(el, t) => { el.value = t; el.dispatchEvent(new Event('input', {bubbles: true})); }", story(30035))
    p.get_by_role("button", name="Сохранить НПС").click()
    says("Лишних знаков: 35. Предел — 30 000", "лишнее не отправляется: форма осталась на месте")
    ok(p.url.endswith("/edit") and not data().get("description"), "на сервере ничего не изменилось")
    d.evaluate("(el, t) => { el.value = t; el.dispatchEvent(new Event('input', {bubbles: true})); }", (story(299) + "\n") * 100)
    p.get_by_role("button", name="Сохранить НПС").click()
    p.wait_for_url(f"**/npc/{nid}")
    ok(len(data()["description"]) == 30000, "ровно предел с сотней строк сохранился целиком")

    # короткая строка
    p.goto(f"{BASE}/npc/{nid}/edit")
    n = p.locator("input[name=name]")
    n.evaluate("(el) => el.select()")
    n.evaluate(PASTE, story(115))
    says("Не поместилось знаков: 15. Предел — 100", "имя: сколько не вошло")
    seen("имя")

    # телефон: от правки вырастает панель «Не сохранено» — подсказка уходит с неё
    p.set_viewport_size({"width": 375, "height": 812})
    p.goto(BASE + "/npc/new")
    p.evaluate("document.querySelector('input[name=name]').scrollIntoView({block: 'end'}); scrollBy(0, 200)")
    p.locator("input[name=name]").fill(story(100))
    p.wait_for_timeout(500)
    seen("новый НПС, телефон")
    ok(p.evaluate("""() => { const t = document.querySelector('.lim-tip').getBoundingClientRect(), k = document.querySelector('.charwin-actions').getBoundingClientRect();
      return t.bottom <= k.top || t.top >= k.bottom; }"""), "и панель целиком свободна")

    # быстрая правка в окне «Отряда»: подсказка поверх окна
    for w, h, name in ((1180, 820, "tablet"), (390, 844, "phone")):
        p.set_viewport_size({"width": w, "height": h})
        p.goto(f"{BASE}/campaign/{cid}/party")
        p.evaluate(f"document.getElementById('npc-dlg-{nid}').showModal()")
        dlg = p.locator(f"#npc-dlg-{nid}")
        dlg.locator(".npc-quick summary").click()
        dlg.locator("textarea[name=personality]").evaluate(PASTE, story(30400))
        says("Не поместилось знаков: 400", f"быстрая правка, {name}")
        dlg.locator("textarea[name=personality]").scroll_into_view_if_needed()
        p.wait_for_timeout(150)
        seen(f"быстрая правка, {name}"); shot("quick-" + name)
        dlg.locator("textarea[name=personality]").evaluate("el => { el.value = ''; el.dispatchEvent(new Event('input', {bubbles: true})); }")
        says("", "очистили — подсказка ушла")

    # список по строкам
    p.set_viewport_size({"width": 1180, "height": 820})
    p.goto(f"{BASE}/bestiary/new")
    p.fill("form.charwin input[name=name], main form input[name=name]", "Страж")
    acts = p.locator("textarea[name=actions]")
    acts.fill("\n".join(f"Удар {i}: +5, 1к6" for i in range(43)))
    says("Лишних строк: 3. Предел — 40", "действия врага: лишние строки")
    acts.evaluate("el => el.form.requestSubmit()")
    p.wait_for_timeout(400)
    ok("/new" in p.url and not q("SELECT 1 FROM monsters WHERE name = 'Страж'"), "с лишними строками форма не ушла")
    shot("beast-rows")

    # лист героя
    p.goto(f"{BASE}/character/{hero}/edit")
    t = p.locator('[data-bind="personality.traits"]')
    p.locator("#sec-personality .acc-head").first.click()
    t.scroll_into_view_if_needed()
    t.evaluate(PASTE, story(2500))
    says("Не поместилось знаков: 100. Предел — 2 400", "лист героя: черты характера")
    seen("лист героя"); shot("hero")

    # длинное поле уходит под панель с кнопками: подсказка встаёт над ней
    p.goto(f"{BASE}/npc/{nid}/edit")
    d.scroll_into_view_if_needed()
    d.evaluate(PASTE, "ещё")
    says("Не поместилось знаков: 3", "полное поле: вставка не вошла")
    seen("полное поле")
    b.close()

ok(not errors, "ошибок скриптов нет " + "; ".join(errors[:3]))
print("ALL OK")
