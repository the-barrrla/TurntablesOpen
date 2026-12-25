"""Переключатель «Обычный / Преимущество / Помеха» в окне проверки: выбор с первого же кадра — рамка ползунка, без вспышки сплошной
заливки, и при мгновенном нажатии подсвечена одна кнопка, а не две (static/motion.js, radioThumbs).
Запускается отдельно: python tests/browser_roll_modes.py
"""
import logging
import threading

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from vtt_util import *
import seed  # noqa: F401

logging.getLogger("werkzeug").setLevel(logging.ERROR)
A.app.config["SESSION_COOKIE_SECURE"] = False
srv = make_server("127.0.0.1", 0, A.app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}"
client("gm", admin=True, create=False), client("pl2", create=False)
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
# по кадрам: стоит ли ползунок и сколько кнопок залито своим цветом; на 30-й миллисекунде нажимаем «Помеха»
FRAMES = """() => new Promise(done => {
  document.querySelector("[data-chk][data-key='sk:arcana']").click();
  const out = [], t0 = performance.now(); let picked = false;
  requestAnimationFrame(function f() {
    const seg = document.querySelector('.chk-card .chk-mode'), t = performance.now() - t0;
    if (seg) {
      if (!picked && t > 30) { picked = true; seg.querySelector('input[value=dis]').click(); }
      out.push([seg.classList.contains('has-thumb'), [...seg.querySelectorAll('label > span')].filter(s => getComputedStyle(s).backgroundColor !== 'rgba(0, 0, 0, 0)').length]);
    }
    if (t < 450) requestAnimationFrame(f); else done(out);
  });
})"""

with sync_playwright() as pw:
    try:
        b = pw.chromium.launch()
    except Exception:
        b = pw.chromium.launch(channel="msedge")
    p = b.new_context(viewport={"width": 1180, "height": 820}, service_workers="block").new_page()
    p.goto(BASE + "/login"); p.fill("[name=username]", "pl2"); p.fill("[name=password]", "secret12"); p.press("[name=password]", "Enter"); p.wait_for_load_state("load")
    p.goto(f"{BASE}/character/{elara}")
    rows = p.evaluate(FRAMES)
    ok(len(rows) > 5 and all(r[0] for r in rows), "Ползунок стоит с первого кадра")
    ok(not any(r[1] for r in rows), "Сплошной заливки нет ни на одном кадре")
    ok(p.locator(".chk-card input[value=dis]").is_checked() and p.locator(".chk-card .chk-mode .seg-thumb").count() == 1, "Выбрана «Помеха», ползунок один")
    b.close()
print("OK")
